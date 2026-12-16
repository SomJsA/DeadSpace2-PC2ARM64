"""Check the offline R39 touch guide at phone, tablet, and desktop sizes."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
html=root/'evidence/r39/index.html'
with sync_playwright() as engine:
    b=engine.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
    try:
        for w,h in [(390,844),(855,395),(1366,768)]:
            page=b.new_page(viewport={'width':w,'height':h},offline=True)
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(html.as_uri())
            n=page.locator('nav button').count()
            assert n>=10
            for i in range(n):
                page.locator('nav button').nth(i).click()
                page.eval_on_selector('#screen','img=>img.decode()')
                assert page.locator('[aria-current=true]').count()==1
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert page.eval_on_selector('#screen','img=>img.naturalWidth>600 && img.src===document.querySelector("#open").href')
                assert page.evaluate('''()=>{const r=document.getElementById('screen').getBoundingClientRect();
                return [...document.querySelectorAll('.pin')].every(el=>{const b=el.getBoundingClientRect();
                return b.x>=r.x&&b.y>=r.y&&b.right<=r.right&&b.bottom<=r.bottom})}''')
            page.locator('#next').click()
            page.keyboard.press('ArrowRight')
            assert page.locator('#name').inner_text().startswith('换槽')
            page.locator('#show').uncheck()
            assert page.locator('#pins').is_hidden()
            page.locator('#prev').click()
            assert '半透明' in page.locator('#name').inner_text() and not errors,errors
            page.close()
            print('PASS',w,h,n,'slides, switch, anchors, keyboard, labels')
    finally:
        b.close()
