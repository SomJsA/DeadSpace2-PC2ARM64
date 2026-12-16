from test_local import *
import test_local as h
def digest(p):
    dt=hashlib.sha256()
    with p.open('rb') as stream:
        for s in iter(lambda:stream.read(1048576),b''):dt.update(s)
    return dt.hexdigest()
def go(d):
    h.d=d
    compile(d)
    app=d/'stage';home=d/'origin';input_data(home)
    target='DS2DAT0.DAT'
    size=2200768512
    # Artificial archive with a single inert payload, not user or game data.
    with (home/target).open('wb') as out:
        out.write(b'BIGH'+struct.pack('<I',size)+struct.pack('>IIIII',1,36,36,size-36,99)+b'\0'*8)
        out.truncate(size)
        for off in range(B,size-8,B):
            out.seek(off);out.write(struct.pack('<Q',off))
        out.seek(size-8);out.write(b'R43-END!')
    result=dict(case='synthetic Windows Edge loopback',size=size,files=71)
    with sync_playwright() as pw:
        br=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-background-networking','--no-first-run'])
        try:
            with serve(app) as (_,addr):
                pg=br.new_page(viewport={'width':1200,'height':780})
                pg.goto(addr,wait_until='domcontentloaded')
                pg.locator('#f').set_input_files(str(home))
                t=time.monotonic()
                pg.locator('#b').click()
                count=0;seen=set();drop=False
                while time.monotonic()-t<180:
                    st=pg.evaluate("()=>[document.getElementById('bar').value,document.getElementById('l').textContent,document.getElementById('l').className]")
                    if st[2]=='error':raise Exception(st[1])
                    if st[0]>0:seen.add(st[0])
                    if not drop and .11<st[0]<.45:
                        # Force one lost acknowledgement after successful PUT then check auto-retry offset.
                        pg.evaluate("""()=>{const real=XMLHttpRequest.prototype.send;XMLHttpRequest.prototype.send=function(data){XMLHttpRequest.prototype.send=real;this.onload=()=>{this.onerror()};return real.call(this,data)}}""")
                        drop=True
                    if '重连' in st[1]:result['retried']=True
                    if st[0]>.55 and not count:
                        pg.screenshot(path=str(ev/'large-progress.jpg'),type='jpeg',quality=72);count+=1
                    if '导入完成' in st[1]:break
                    pg.wait_for_timeout(80)
                assert st[1]=='导入完成',st[1]
                result.update(seconds=round(time.monotonic()-t,3),positions=len(seen),speed_mib_s=round(size/(time.monotonic()-t)/1048576,2))
                assert result.get('retried') and len(seen)>3
                pg.close()
        finally:br.close()
    files=[p for p in (app/'DS2').rglob('*') if p.is_file()]
    assert len(files)==71
    for file in files:
        source=home/file.relative_to(app/'DS2')
        assert source.stat().st_size==file.stat().st_size and digest(source)==digest(file)
    result['sha256']=digest(app/'DS2'/target)
    result['all_match']=True
    print(result)
    (ev/('large-'+sys.argv[1]+'.json')).write_text(json.dumps(result,indent=2))
with tempfile.TemporaryDirectory(dir=P) as td:go(Path(td))
