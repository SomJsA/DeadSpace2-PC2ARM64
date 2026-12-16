"""Run the already-verified import path entirely on this PC. Loopback bind, no physical device.
Read only whitelisted names from isolated test inputs. Output lives in a fresh temporary directory."""
from test_local import *
import test_local as h
import shutil,re
assert shutil.disk_usage(P).free>20*1024**3
mac=R/'work/build/ios-r1/mac-data'
expected=json.loads((mac/'lengths.json').read_text('utf8'))
digests={i[2].lower():i[0] for i in (r.split(maxsplit=2) for r in (mac/'mac-verify.log').read_text('utf8').splitlines()) if len(i)==3 and re.fullmatch('[0-9a-f]{64}',i[0])}
assert len(expected)==72 and sum(expected.values())==13192015351
assert set(k.lower() for k in expected)==set(digests)
assert (P/'wifi.html').read_bytes()==(R/'work/build/r43'/sys.argv[1]/'assets/ds2-wifi.html').read_bytes()
for line in (P/'wifi.html').read_text('utf8').splitlines():
    assert 'http://' not in line and 'https://' not in line
def digest(p):
    sh=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):sh.update(block)
    return sh.hexdigest()
with tempfile.TemporaryDirectory(dir=P) as folder:
    d=Path(folder);h.d=d;compile(d);app=d/'local'
    summary=dict(harness='Windows Edge to localhost JVM / in-app HTML',files=72,size=sum(expected.values()),verified=False)
    with serve(app) as (_,url),sync_playwright() as pw:
        br=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-background-networking','--no-first-run'])
        try:
            pg=br.new_page(viewport={'width':1140,'height':820})
            pg.goto(url,wait_until='domcontentloaded')
            pg.evaluate("""()=>{for (let i of ['base','optional']){const x=document.createElement('input');x.id=i;x.type='file';x.webkitdirectory=true;document.body.append(x)}}""")
            pg.locator('#base').set_input_files(str(R/'inputs/game'))
            pg.locator('#optional').set_input_files(str(R/'work/build/DS2-phone/Addons'))
            vals=pg.evaluate("""()=>{const q=new Map;for(let x of ['base','optional'])for(let it of document.getElementById(x).files){
                 const name=canonical(it.webkitRelativePath.split('/').slice(1).join('/')); if(name)q.set(name,it)
                 }
                 Object.defineProperty(f,'files',{value:Array.from(q.values())}); f.dispatchEvent(new Event('change'));
                 document.getElementById('optional').remove();document.getElementById('base').remove();
                 return [files.length,total,b.disabled]
            }""")
            assert vals==[72,13192015351,False],vals
            start=time.monotonic()
            pg.locator('#b').click()
            seen=set()
            while time.monotonic()-start<460:
                state=pg.evaluate("()=>[l.textContent,l.className,Math.floor(confirmed/1e9)]")
                if state[1]=='error':raise RuntimeError(state[0])
                if state[0]=='导入完成':break
                if state[2] not in seen:
                    seen.add(state[2])
                    (ev/'local-current.txt').write_text(str(state[2])+' GB / 13.19 GB  '+str(round(time.monotonic()-start,1))+'s')
                pg.wait_for_timeout(400)
            summary['seconds']=round(time.monotonic()-start,2)
            summary['message']=pg.locator('#guide').inner_text()
            assert state[0]=='导入完成' and 'Severed' in summary['message'] and '3 号包' in summary['message']
        finally:br.close()
    final=app/'DS2'
    assert len([p for p in final.rglob('*') if p.is_file()])==72
    for i,(n,length) in enumerate(expected.items()):
        p=final/n
        assert p.stat().st_size==length and digest(p)==digests[n.lower()],n
        if i%10==0:(ev/'local-current.txt').write_text('SHA-256 '+str(i+1)+'/72')
    summary['verified']=True
    assert not (app/'.ds2-wifi-base-v1').exists()
    print(summary)
(ev/('local72-'+sys.argv[1]+'.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf-8')
(ev/'local-current.txt').write_text('PASS 72/72')
