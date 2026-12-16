"""Real DS2 page probe. Only a synthetic empty-header fixture. Never sends a commit."""
import tempfile,os,re,time,sys,json,ipaddress
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
mode=sys.argv[1]
saved=int(os.environ.get('DS2_TEST_SAVED','4'))
assert 1<=saved<=20
assert mode in ('old','cut','resume','speed')
url=os.environ['DS2_TEST_URL'].strip()
u=urlsplit(url)
assert u.scheme=='http' and 8088<=u.port<65536 and re.fullmatch(r'/[0-9a-f]{12,64}/',u.path)
assert ipaddress.ip_address(u.hostname).is_private and not u.username and not u.password and not u.query and not u.fragment
work=root/'work/build/r43/transfer'
work.mkdir(parents=True,exist_ok=True)
size=192*1048576
with tempfile.TemporaryDirectory(dir=work) as folder, sync_playwright() as pw:
    fs=Path(folder)
    for k in ['DS2DAT0.DAT','DS2DAT1.DAT','DS2DAT6.DAT','DS2DAT7.DAT','DS2DAT8.DAT','DS2DAT9.DAT','movies/en/vt_01_01.vp6']:
        f=fs/k;f.parent.mkdir(exist_ok=True,parents=True)
        with f.open('xb') as h:
            h.write(b'DS2 R43 NOT A GAME ARCHIVE '+b'0'*50)
            if k=='DS2DAT0.DAT':h.truncate(size)
        os.utime(f,(1750000000,1750000000))
    b=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking','--no-first-run'])
    try:
        p=b.new_page(viewport={'width':1200,'height':850})
        p.set_default_timeout(12000)
        p.goto(url,wait_until='domcontentloaded',timeout=35000)
        assert p.locator('#b').count()==1
        # Guard runs before any click. All preflight, chunking and progress are real page code.
        p.evaluate(r"""(opts)=>{
          const fetch0=window.fetch.bind(window),send=XMLHttpRequest.prototype.send,open=XMLHttpRequest.prototype.open;
          const stamp=()=>performance.now();const z=window.probe={done:false,sent:0,pieces:[],at:0,begin:0,closed:false,http:[]};
          const permitted=(s)=>{const u=new URL(s,location.href),a=u.pathname.split('/').pop();
            if(u.origin!==location.origin||!['upload','begin','plan','chunk','status','abort'].includes(a)||z.closed){
              z.closed=true;z.done=true;return false;
            }return true};
          window.fetch=async(s,req)=>{
            if(!permitted(s))return new Promise(()=>{});
            const old=String(s).includes('DS2DAT0.DAT');
            if(old)z.begin=stamp();
            const r=await fetch0(s,req);
            z.http.push(r.status);
            if(old&&r.ok){z.sent=opts.size;z.at=stamp()}
            return r;
          };
          XMLHttpRequest.prototype.open=function(m,s,...rest){this.ds2path=s;return open.call(this,m,s,...rest)};
          XMLHttpRequest.prototype.send=function(buf){
            if(!permitted(this.ds2path))return;
            const k=+(new URL(this.ds2path,location.href).searchParams.get('i')||0);
            const n=buf?(buf.byteLength||buf.size||0):0;
            if(opts.cut&&n>=1048576&&k>=4){z.closed=true;z.done=true;return}
            if(n>=1048576&&!z.begin)z.begin=stamp();
            this.addEventListener('load',()=>{
              z.http.push(this.status);
              if(this.status===200&&n>=1048576){
                z.sent+=n;z.at=stamp();for(let j=0;j<n/8388608;j++)z.pieces.push(k+j);
                if(opts.cut&&z.sent>=4*8388608){z.closed=true;z.done=true}
              }
            });
            return send.call(this,buf)
          };
        }""",dict(cut=mode=='cut',size=size))
        p.locator('#f').set_input_files(str(fs))
        p.locator('#b').click()
        start=time.monotonic();progress=set()
        while time.monotonic()-start<100:
            p.wait_for_timeout(250)
            val=p.evaluate("()=>({z:probe,line:document.getElementById('l').textContent.slice(0,150)})")
            z=val['z'];progress.add(val['line'])
            if z['done'] or (mode=='old' and z['sent']==size):break
            if z['http'] and z['http'][-1]>=400:break
        assert z['begin'] and z['at'] and z['sent'] and all(c==200 for c in z['http']), (z,val['line'])
        if mode=='old':assert z['sent']==size
        elif mode=='cut':
            # W3 adapts batch size. The last completed request may end past block 4.
            n=len(z['pieces'])
            assert 4<=n<=11 and z['pieces']==list(range(n)) and z['sent']==n*8388608,z
        elif mode=='resume':assert z['pieces']==list(range(saved,size//8388608)),z
        else:assert z['pieces']==list(range(size//8388608)),z
        span=(z['at']-z['begin'])/1000
        print(json.dumps(dict(mode=mode,saved=len(z['pieces']),seconds=round(span,3),payload=z['sent'],MiBps=round(z['sent']/1048576/span,2),updates=len(progress),pieces=z['pieces'],http=z['http'],commit=False)))
    finally:b.close()