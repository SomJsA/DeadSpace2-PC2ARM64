"""Private, local browser + real Java handler. No application data used."""
import tempfile,subprocess as sp,os,sys,zlib,struct,hashlib,time,socket,http.client,random,json
from contextlib import contextmanager
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright
P=Path(__file__).resolve().parent
R=P.parents[1]
jdk=Path(os.environ['JAVA_HOME'])/'bin'
B=8*1024*1024
ev=R/'evidence/r43/host';ev.mkdir(parents=True,exist_ok=True)
def compile(d):
    src=R/'work/build/r43'/sys.argv[1]/'src'
    s=(src/'WifiImportServer.java').read_text('utf8')
    assert s.count('new InetSocketAddress(port+i)')==1
    s=s.replace('new InetSocketAddress(port+i)','new InetSocketAddress("127.0.0.1",port+i)').replace('+localIpv4()+','+"127.0.0.1"+')
    s=s.replace('new BufferedInputStream(socket.getInputStream(),','new BufferedInputStream(new Local.Rate(socket.getInputStream()),')
    (d/'WifiImportServer.java').write_text(s,'utf8')
    (d/'Log.java').write_text('package android.util; public class Log {public static void w(String a,String b,Throwable c){System.err.println(b);}}','utf8')
    sp.run([jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-d',d,d/'Log.java',P/'Local.java',d/'WifiImportServer.java',src/'ResumeImport.java',src/'ContentPacks.java',src/'DataImport.java'],check=True)
@contextmanager
def serve(root,rate=0,mode='full'):
    root.mkdir(exist_ok=True)
    app=sp.Popen([jdk/'java.exe','-cp',d,'io.github.ds2port.Local',root,str(rate),mode],stdin=sp.PIPE,stdout=sp.PIPE)
    try:
        url=app.stdout.readline().decode('ascii').strip()
        assert urlsplit(url).hostname=='127.0.0.1'
        yield app,url
    finally:
        if app.poll() is None:app.stdin.close()
        app.wait(6)
def make(size):
    return b'BIGH'+struct.pack('<I',size)+struct.pack('>IIIII',1,36,36,size-36,99)+b'\x00'*8+b'k'*(size-36)
def input_data(full):
    v={f'DS2DAT{i}.DAT':make(128) for i in [0,1,3,6,7,8,9]}
    v['DS2DAT0.DAT']=make(B*3+158)
    v.update({f'movies/en/vt_01_{i:02d}.vp6':b'DS2_FAKE_DATA' for i in range(1,64)})
    v['MarkerPatch.ini']=b'[Fixes]\nFixInputHistory=1\n'
    assert len(v)==71
    for k,p in v.items():
        f=full/k;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(p)
    (full/'skipped.exe').write_bytes(b'ignored')
    return v
def req(url,path,body=None,code=200):
    u=urlsplit(url);c=http.client.HTTPConnection('127.0.0.1',u.port,timeout=12)
    try:
        c.request('GET' if body is None else ('PUT' if path.startswith('chunk') else 'POST'),u.path+path,body)
        res=c.getresponse();text=res.read().decode('utf-8')
        assert res.status==code,(res.status,code,text[:80])
        return text
    finally:c.close()
def chunk(url,sid,k,raw,code=200,false=False):
    crc=zlib.crc32(raw)^int(false)
    return req(url,f'chunk?sid={sid}&i={k}&crc={crc}',raw,code)
def tests(staging,src,files,browser):
    raw=files['DS2DAT0.DAT']
    plan='\n'.join('%s\t%d\t1\t0'%(k,len(v)) for k,v in files.items()).encode()
    (staging/'DS2').mkdir(parents=True)
    (staging/'DS2/prior').write_text('KEEP')
    dest=staging/'.ds2-wifi-base-v1'
    with serve(staging) as (a,u):
        # A browser idle preconnection must not block another page or keep it waiting.
        idle=socket.create_connection(('127.0.0.1',urlsplit(u).port))
        start=time.monotonic();assert '上传 / 续传' in req(u,'')
        dt=time.monotonic()-start;assert dt<2;idle.close()
        print('PASS idle preconnection GET %.3fs'%dt)
        for bad in [b'',b'other\t2\t0\t0',b'DS2DAT0.DAT\t4\t0\t0',b'DS2DAT1.DAT\t4294967296\t1\t1',plan+b'\nDS2DAT0.DAT\t2\t0\t0']:
            req(u,'plan',bad,400)
        sid=req(u,'plan',plan).strip();assert len(sid)==64
        req(u,'commit?sid='+sid,b'',400)
        chunk(u,sid,0,raw[:B],503,True)
        assert req(u,'plan',plan).strip()==sid
        assert chunk(u,sid,0,raw[:B])=='1'
        req(u,'plan',plan.replace(b'\t1\t',b'\t2\t'),409)
        # Close mid-block. No checksum may be committed for this suffix.
        split=urlsplit(u);s=socket.create_connection(('127.0.0.1',split.port))
        s.sendall(('PUT '+split.path+'chunk?sid='+sid+'&i=1&crc=0 HTTP/1.1\r\nContent-Length: '+str(B)+'\r\n\r\n').encode()+b'a'*800000)
        s.close();time.sleep(.22)
        assert len(req(u,'plan',plan).splitlines())==2
        assert (staging/'DS2/prior').read_text()=='KEEP'
        assert (dest/'payload/DS2DAT0.DAT').stat().st_size>=B
        a.kill();a.wait()
    with serve(staging) as (a,u):
        ans=req(u,'plan',plan).splitlines()
        assert ans==[sid,str(zlib.crc32(raw[:B]))] and (dest/'payload/DS2DAT0.DAT').stat().st_size==B
        assert chunk(u,sid,1,raw[B:2*B])=='2'
    with (dest/'payload/DS2DAT0.DAT').open('r+b') as f:f.seek(B+25);f.write(b'c')
    with serve(staging) as (a,u):
        assert len(req(u,'plan',plan).splitlines())==2
        assert (dest/'payload/DS2DAT0.DAT').stat().st_size==B
        a.stdin.write(b'clear\n');a.stdin.flush();assert a.stdout.readline().strip()==b'cleared'
        assert not dest.exists() and (staging/'DS2/prior').is_file()
    print('PASS CRC rejection / no incomplete commit / conflict / truncated upload / process kill / disk corruption rollback / explicit local clear')
    browser_probe(browser,src,staging,files)
def check(page,test):
    deadline=time.monotonic()+20
    while time.monotonic()<deadline:
        if page.evaluate(test):return
        if page.locator('#l').get_attribute('class')=='error':break
        page.wait_for_timeout(100)
    raise AssertionError(page.locator('#l').inner_text()+' '+page.locator('#guide').inner_text())
def browser_probe(browser,src,root,files):
    dest=root/'.ds2-wifi-base-v1'
    def load(addr):
        p=browser.new_page(viewport={'width':1260,'height':860})
        p.set_default_timeout(16000)
        p.on("pageerror",lambda e:print("js",str(e)[:100]))
        p.goto(addr,wait_until='domcontentloaded')
        p.locator('#f').set_input_files(str(src))
        assert p.locator('#b').is_enabled(),p.locator('#l').inner_text()
        return p
    with serve(root,8) as (_,url):
        page=load(url)
        page.locator('#b').click()
        check(page,"document.querySelector('#bar').value>0")
        page.screenshot(path=str(ev/'transfer.jpg'),type='jpeg',quality=78)
        page.locator('#pause').click()
        check(page,"document.querySelector('#l').textContent.includes('暂停')")
        time.sleep(.4)
        checkpoint=(dest/'checks').stat().st_size//4
        assert 0<checkpoint<4
        assert (root/'DS2/prior').read_text()=='KEEP'
        page.close()
    with serve(root,0) as (_,url):
        page=load(url)
        pieces=[]
        page.on('request',lambda r:pieces.append(int(r.url.split('&i=')[1].split('&')[0])) if r.method=='PUT' else None)
        page.set_viewport_size({'width':390,'height':840})
        page.locator('#b').click()
        check(page,"document.getElementById('l').textContent=='导入完成'||document.getElementById('l').className=='error'")
        msg=page.locator('#l').inner_text()
        assert msg=='导入完成',msg
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert pieces==list(range(checkpoint,74)),(checkpoint,pieces)
        page.screenshot(path=str(ev/'phone.jpg'),type='jpeg',quality=77,full_page=True)
        page.close()
        assert not dest.exists()
        assert any((p/'prior').is_file() for p in root.glob('DS2.previous-*'))
        assert not (root/'DS2/skipped.exe').exists()
        for k,v in files.items():assert (root/'DS2'/k).read_bytes()==v,k
        print('PASS Edge 71 files, resume',checkpoint,'of 74, verified entire installed copy, previous backup')
    with serve(root,0,'patch') as (_,url):
        page=load(url)
        assert '3 个文件' in page.locator('#chosen').inner_text()
        page.locator('#b').click()
        check(page,"document.getElementById('l').textContent=='导入完成'||document.getElementById('l').className=='error'")
        assert page.locator('#l').inner_text()=='导入完成',page.locator('#l').inner_text()
        page.close()
        assert {p.name for p in (root/'Addons').iterdir()}=={'MarkerPatch.ini','DS2DAT0.DAT','DS2DAT3.DAT'}
        print('PASS patch-only manifest, installed separate from DS2')
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=P) as td,sync_playwright() as pw:
        d=Path(td)
        compile(d)
        src=d/'source'
        files=input_data(src)
        br=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking','--no-first-run'])
        try:tests(d/'app',src,files,br)
        finally:br.close()
