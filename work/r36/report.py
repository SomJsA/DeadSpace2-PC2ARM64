"""Generate offline R36 report and compare every tile to the original PNG pixels."""
from audit import *
import base64
from playwright.sync_api import sync_playwright
def generate():
    states=verify(list(LABELS))
    (EV/'measures').mkdir(parents=True,exist_ok=True)
    (EV/'measures/metrics.json').write_text(json.dumps(states,ensure_ascii=False,indent=2),encoding='utf8')
    models={k:{t:v for t,v in row.items() if t!='captures'} for k,row in states.items()}
    template=(HERE/'compare.html').read_text('utf8')
    (EV/'index.html').write_text(template.replace('__MODELS__',json.dumps(models,ensure_ascii=False)),encoding='utf8')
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
        for group,keys in [('effects',['b','a','smaa','sharp']),('resolution',['b','s125','s150','s200']),('options',['a','smaa','mix','s200'])]:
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
        for i in range(9):
            tab.locator('#pairs button').nth(i).click()
            tab.wait_for_function("Number(document.body.dataset.loaded)===gen",timeout=5000)
            assert tab.evaluate('document.querySelectorAll("#pairs [aria-pressed=true]").length')==1
        tab.locator('#moments button').nth(1).click()
        tab.locator('#swap').click()
        tab.wait_for_function("Number(document.body.dataset.loaded)===gen",timeout=5000)
        assert tab.locator('#raw1').get_attribute('href')=='device/s200/frame2.png'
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
        assert tab.locator('tbody tr').count()==8 and not errors,errors
        for href in tab.locator("a").evaluate_all("els=>els.map(x=>x.getAttribute('href'))"):
            assert (EV/href).is_file(),href
        report['ui']='9 presets, swap, second capture, slider, 8 rows, desktop and mobile passed'
        (EV/'measures/verified.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        app.close()
if __name__=='__main__':
    generate()
    capture()
