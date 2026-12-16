"""Exercise gallery controls against local, already validated screenshots."""
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[2]
report=root/'evidence/r41/index.html'
with sync_playwright() as pw:
    b=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-background-networking'])
    try:
        for w,h in [(390,844),(855,395),(1366,768)]:
            p=b.new_page(viewport={'width':w,'height':h},offline=True)
            errors=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.goto(report.as_uri())
            tabs=p.locator('nav button')
            count=tabs.count()
            assert count>=4
            for k in range(count):
                tabs.nth(k).click()
                for i,key in enumerate(['ArrowLeft','ArrowRight']):
                    p.keyboard.press(key)
                    p.eval_on_selector('#shot','img=>img.decode()')
                    assert p.eval_on_selector('#shot','img=>img.naturalWidth>500')
                    assert p.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
                    assert p.locator('#'+('a','b')[i]).get_attribute('aria-pressed')=='true'
                    link=p.locator('#file').get_attribute('href')
                    assert (report.parent/link).is_file(),link
                if p.locator('#hint').is_visible():
                    assert p.locator('#dot').is_visible()
                    p.locator('#markers').uncheck()
                    assert not p.locator('#dot').is_visible()
                    p.locator('#markers').check()
            assert not errors,errors
            print('PASS',w,h,count,'pairs, original links, markers, keyboard')
            p.close()
    finally:
        b.close()
