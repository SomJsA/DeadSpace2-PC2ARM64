from pathlib import Path
import json, hashlib,subprocess as sp, time, os, tempfile, re
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parent
root=here.parents[1]
jdk=Path(os.environ['JAVA_HOME'])/'bin'
src=root/'work/build/r41/final/src'
repo=root/'work/android/java/io/github/ds2port'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def change(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
pre=(here/'progress.js').read_text('utf-8')
def build(d,patched):
    for f in ['DataImport.java','WifiImportServer.java']:assert digest(src/f)==digest(repo/f)
    assert (src/'ContentPacks.java').read_text('utf8').split('String describe()')[0]==(repo/'ContentPacks.java').read_text('utf8').split('String describe()')[0]
    s=(src/'WifiImportServer.java').read_text('utf-8')
    s=change(s,'serverSocket.bind(new InetSocketAddress(port))','serverSocket.bind(new InetSocketAddress("127.0.0.1",port))')
    s=change(s,'+ localIpv4() +','+ "127.0.0.1" +')
    s=change(s,'new BufferedInputStream(socket.getInputStream(),','new BufferedInputStream(new Probe.Throttle(socket.getInputStream()),')
    s=change(s,'boundPort = port;', 'boundPort = serverSocket.getLocalPort();')
    if patched:
        i=s.index('                + "async function req(')
        j=s.index('                + "</script>";',i)
        s=s[:i]+'                + '+json.dumps(pre,ensure_ascii=False)+'\n'+s[j:]
    (d/'WifiImportServer.java').write_text(s,encoding='utf-8')
    (d/'Log.java').write_text('package android.util; public class Log {public static void i(String t,String s){} public static void w(String t,String s,Throwable e){}}','utf-8')
    sp.run([jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-d',d,d/'Log.java',src/'ContentPacks.java',src/'DataImport.java',d/'WifiImportServer.java',here/'Probe.java'],check=True)
def probe(browser,d,patched):
    build(d,patched)
    app=sp.Popen([jdk/'java.exe','-cp',d,'io.github.ds2port.Probe',d],stdin=sp.PIPE,stdout=sp.PIPE)
    page=browser.new_page()
    try:
        url=app.stdout.readline().decode('ascii').strip()
        assert urlparse(url).hostname=='127.0.0.1'
        page.on('pageerror',lambda error: print('page error:',str(error)[:140],flush=True))
        page.goto(url,wait_until='domcontentloaded',timeout=9000)
        # Create only synthetic test data. Force the same file order and lengths for both runs.
        page.evaluate("""()=>{const dt=new DataTransfer();
        function add(key,n){const file=new File([new Uint8Array(n)],key.split('/').pop());Object.defineProperty(file,'webkitRelativePath',{value:'game/'+key});dt.items.add(file)}
        for(const i of [0,1,2,3,6,7,8,9]) add('DS2DAT'+i+'.DAT',i===0?32*1048576:2048);
        for(let i=0;i<63;i++)add(i?'movies/en/test'+i+'.vp6':'movies/en/vt_01_01.vp6',256);
        Object.defineProperty(document.getElementById('f'),'files',{value:Array.from(dt.files).map((file,i)=>{
          const path=i<8?'DS2DAT'+[0,1,2,3,6,7,8,9][i]+'.DAT':i===8?'movies/en/vt_01_01.vp6':'movies/en/test'+(i-8)+'.vp6';
          if(!file.webkitRelativePath)Object.defineProperty(file,'webkitRelativePath',{value:'game/'+path});return file;})});
        }""")
        status=page.locator('#l')
        page.locator('#b').click()
        t0=time.monotonic()
        rows=[]
        while time.monotonic()-t0<19:
            line=page.evaluate("document.getElementById('l').textContent")
            files=list(d.glob('.ds2-import-*/DS2DAT0.DAT'))
            try:n=files[0].stat().st_size if files else 0
            except FileNotFoundError:n=0
            if len(rows)%10==0: print('tick',n,line[:45],flush=True)
            rows.append({'t':round(time.monotonic()-t0,3),'written':n,'ui':line})
            if '导入中断' in line and page.locator('#b').is_enabled():break
            page.wait_for_timeout(350)
        assert '导入中断' in rows[-1]['ui'] and not (d/'DS2').exists(),rows[-1]
        subset=[r for r in rows if 0<r['written']<32*1048576 and '1/71' in r['ui']]
        assert len(subset)>=7,(len(subset),rows[2])
        n=len(set(r['ui'] for r in subset))
        assert (n>=6 if patched else n==1)
        r={'samples':len(subset),'different_progress_states':n,'disk_range_mib':[round(subset[i]['written']/1048576,2) for i in (0,-1)],'end':rows[-1]['ui'],'rows':rows}
        print('PROTOTYPE' if patched else 'STOCK',str({k:v for k,v in r.items() if k!='rows'}),flush=True)
        return r
    finally:
        app.stdin.close();app.wait(timeout=5);page.close()
with tempfile.TemporaryDirectory(dir=here) as folder, sync_playwright() as pw:
    br=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking','--no-first-run'])
    try:
        data={'limit_mib_s':4,'first_bytes':33554432,'env':'JDK21 + Windows Edge, only loopback. 71 synthetic placeholders, expected rejection before publish.','source_sha256':digest(src/'WifiImportServer.java')}
        for k in ('stock','prototype'):
            d=Path(folder)/k;d.mkdir()
            data[k]=probe(br,d,k=='prototype')
        (here/'trace.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
    finally:br.close()
