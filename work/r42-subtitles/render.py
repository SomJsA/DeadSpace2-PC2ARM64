"""Render and test the local comparison page at the real captured pixel scale."""
from measure import HERE,OUT,SIZE,load,txt,digest
import json,struct,sys
from playwright.sync_api import sync_playwright
p=OUT/'index.html'
data=load(OUT/'observations.json')
template=txt(HERE/'gallery.html')
assert template.count('__DATA__')==1
p.write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')),'utf8')
def ready(page,selector='img'):
    page.locator(selector).evaluate_all("async els=>Promise.all(els.map(e=>e.decode()))")
    page.evaluate('document.fonts.ready')
def shots(browser):
    for i,g in enumerate(data['groups']):
        assert len(g['rows'])==6 or g.get('timeline')
        url=p.as_uri()+'?export=yes&take='+str(i)
        options=dict(viewport=dict(width=2472,height=1200),offline=True)
        pg=browser.new_page(**options)
        pg.goto(url)
        ready(pg,'.shot img')
        assert pg.locator('.row').count()==len(g['rows'])
        boxes=pg.locator('.shot img').evaluate_all('els=>els.map(x=>[x.naturalWidth,x.naturalHeight,x.clientWidth,x.clientHeight,x.parentElement.clientHeight])')
        assert all(b==[2376,1080,2376,1080,g['height']] for b in boxes),boxes
        assert pg.evaluate("document.documentElement.scrollWidth")==2472
        points=pg.locator('.shot').evaluate_all('els=>els.map(a=>[Math.round(a.getBoundingClientRect().left),Math.round(a.getBoundingClientRect().top)])')
        out=OUT/(g['key']+'.png')
        pg.screenshot(path=str(out),full_page=True)
        w,h=struct.unpack('>II',out.read_bytes()[16:24])
        assert w==2472
        # A CSS sheet is only useful if every pixel in each screenshot band
        # survived the export, including all the way to the screen edges.
        from measure import readimg,cv2,np
        contact=cv2.imdecode(np.fromfile(out,dtype=np.uint8),cv2.IMREAD_COLOR)
        for idx,(x,y) in enumerate(points):
            original=readimg(OUT/g['rows'][idx]['path'])[-g['height']:]
            assert x==48
            assert any(np.array_equal(contact[j:j+g['height'],x:x+2376],original) for j in (y,y+1,y-1)),(g['key'],idx,x,y)
        pg.close()
        dest=OUT/(g['key']+'-preview.jpg')
        opts=[]
        for scale in [min(1510/max(w,h),.62),min(1280/max(w,h),.5),min(1040/max(w,h),.43)]:
            pg=browser.new_page(**options,device_scale_factor=scale)
            pg.goto(url);ready(pg,'.shot img')
            pg.screenshot(path=str(dest),full_page=True,type='jpeg',quality=90)
            pg.close()
            if dest.stat().st_size<=368000:break
        print(g['key'],w,h,out.stat().st_size,'preview',dest.stat().st_size)
def check(browser):
    for w,h in [(390,844),(844,390),(1400,920)]:
        pg=browser.new_page(viewport={'width':w,'height':h},offline=True)
        errors=[]
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.goto(p.as_uri())
        for i,g in enumerate(data['groups']):
            pg.locator('#tabs button').nth(i).click()
            pg.locator('#many').click()
            ready(pg,'.shot img')
            assert pg.locator('.row').count()==len(g['rows'])
            assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth')
            pg.locator('#keys').check()
            assert pg.locator('.shot .guide:visible').count()==len(g['rows'])
            pg.locator('#keys').uncheck()
            assert pg.locator('.shot .guide:visible').count()==0
            assert pg.locator('#tabs [aria-pressed=true]').inner_text()==g['title']
            assert pg.locator('.shot').evaluate_all('els=>els.map(a=>a.getAttribute("href"))')==[r['path'] for r in g['rows']]
            pg.locator('#one').click()
            pg.locator('#sizes button').first.click()
            for j,r in enumerate(g['rows']):
                if j:pg.keyboard.press('ArrowRight')
                ready(pg,'#full img')
                assert pg.locator('#full').get_attribute('href')==r['path']
                assert pg.locator('#sizes [aria-pressed=true]').inner_text()==r['label']
                assert pg.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert (OUT/r['path']).is_file()
        assert not errors,errors
        print('PASS gallery',w,h,len(data['groups']))
        pg.close()
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-background-networking'])
    try:
        if '--check-only' not in sys.argv:shots(b)
        if '--export-only' not in sys.argv:check(b)
    finally:b.close()
