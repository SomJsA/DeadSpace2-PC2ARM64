"""Build the local diagnostic report, capture HTML charts, check every tile against the phone PNGs."""
from measure import *
import base64
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
LABELS={'p540':('540p',{'resolution':540}), 'p720':('720p',{'resolution':720}), 'p900':('900p',{'resolution':900}), 'a':('1080p · 原设置',{}),'d':('1080p · 关两项模糊',{'Blur':0,'ActorMotionBlur':0}),'b':('1080p · 关 FXAA',{'fxaa':0}),'e':('1080p · 关景深',{'DoF':0})}
def verify():
    models={}
    summary(list(LABELS))
    data=json.loads((EV/'measures/metrics.json').read_bytes())
    for row in data['cases']:
        key=row['label']
        title,expected=LABELS[key]
        folder=EV/'device'/key
        assert row['diff']==expected,(key,row['diff'])
        h=expected.get('resolution',1080)
        assert row['render']==[h*11//5,h],row['render']
        launch=(folder/'launch.txt').read_text('utf8')
        assert f"render={h*11//5}x{h} fps=30 fxaa={expected.get('fxaa',1)}" in launch
        meta=json.loads((folder/'case.json').read_bytes())
        assert meta['sha256']=='ddc26ab5e17fdcfc0e07deb1e380ba946ec304ebaaec4642d2cb2e1c7042545c'
        timeline=(folder/'timeline.txt').read_text('utf8')
        assert 'fully returned' in timeline and all(q['sha256'] in timeline for q in row['frames'])
        assert len(row['samples'])==2
        for f,fps,count,fx in row['samples']:
            assert count>0 and fx==(count if key!='b' else 0)
        models[key]=dict(label=title,long=title,render=row['render'],samples=row['samples'])
    template=(HERE/'compare.html').read_text('utf8')
    (EV/'index.html').write_text(template.replace('__MODELS__',json.dumps(models,ensure_ascii=False)),encoding='utf8')
    return models
def capture():
    with sync_playwright() as p:
        app=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,args=['--force-color-profile=srgb','--disable-background-networking','--no-first-run'])
        tab=app.new_page(viewport={'width':1320,'height':1040},device_scale_factor=1,offline=True)
        errors=[]
        tab.on('pageerror',lambda error:errors.append(str(error)))
        tab.goto((EV/'index.html').as_uri())
        tab.wait_for_function("document.body.dataset.loaded !== undefined",timeout=6000)
        raw={key:frame(key) for key in LABELS}
        report={}
        for k in LABELS:
            tab.evaluate("""async ([k,png])=>{ window.sheetImages??={};const img=new Image();
                img.src='data:image/png;base64,'+png;await img.decode();window.sheetImages[k]=img }""",
                [k,base64.b64encode(source(k).read_bytes()).decode('ascii')])
        for group,keys in [('effects',['a','d','b','e']),('resolution',['p540','p720','p900','a'])]:
            for mini in (True,False):
                obj=tab.evaluate((HERE/'sheet.js').read_text('utf8'),dict(group=group,keys=keys,mini=mini))
                path=EV/(group+('-strip' if mini else '')+'.png')
                path.write_bytes(base64.b64decode(obj['png']))
                sheet=cv2.imread(str(path),cv2.IMREAD_COLOR)
                for key,sx,sy,w,h,x,y in obj['coords']:
                    tile=sheet[y:y+h,x:x+w]
                    img=raw[key][sy:sy+h,sx:sx+w]
                    assert np.array_equal(tile,img),(path.name,key,int(np.abs(tile.astype(int)-img).max()))
                report[path.name]=dict(verified_tiles=len(obj['coords']),width=sheet.shape[1],height=sheet.shape[0],sha256=hashlib.sha256(path.read_bytes()).hexdigest(),bytes=path.stat().st_size)
                print(path.name,path.stat().st_size,'tiles',len(obj['coords']))
        tab.reload()
        tab.wait_for_function("document.body.dataset.loaded !== undefined",timeout=6000)
        for i in range(6):
            tab.locator('#pairs button').nth(i).click()
            tab.wait_for_function("Number(document.body.dataset.loaded)===gen",timeout=5000)
            assert tab.evaluate('document.querySelectorAll("#pairs [aria-pressed=true]").length')==1
        tab.locator('#moments button').nth(1).click()
        tab.locator('#swap').click()
        tab.wait_for_function("Number(document.body.dataset.loaded)===gen",timeout=5000)
        assert tab.locator('#raw1').get_attribute('href')=='device/a/frame2.png'
        tab.locator('#moments button').nth(0).click()
        tab.locator('#pairs button').nth(0).click()
        tab.wait_for_function('Number(document.body.dataset.loaded)===gen')
        tab.locator('#slider').focus()
        tab.keyboard.press('End')
        assert tab.locator('#divider').evaluate("e=>e.style.display")=='none'
        tab.locator('#pairs button').nth(0).click()
        tab.evaluate('window.scrollTo(0,0)')
        for w,h in [(1260,950),(390,860)]:
            tab.set_viewport_size({'width':w,'height':h})
            tab.wait_for_function("document.querySelector('#one').width===document.querySelector('#viewer').clientWidth")
            assert tab.evaluate('document.documentElement.scrollWidth<=innerWidth')
            tab.screenshot(path=str(EV/'measures'/('layout-%d.jpg'%w)),type='jpeg',quality=78)
        assert tab.locator('tbody tr').count()==7 and not errors,errors
        for href in tab.locator("a").evaluate_all("els=>els.map(x=>x.getAttribute('href'))"):
            assert (EV/href).is_file(),href
        report['ui']='6 presets, swap, second capture, slider, 7 rows, desktop and mobile passed'
        (EV/'measures/verified.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        app.close()
if __name__=='__main__':
    verify()
    capture()
