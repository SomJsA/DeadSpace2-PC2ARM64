"""Smoke test for offline AA comparison page. Run after r33_aa_view.py."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
R=Path(__file__).resolve().parents[2]
A=R/'evidence/r33-native'
doc=A/'index.html'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe',headless=True)
    try:
        for width in (1280,390):
            ui=b.new_page(viewport={'width':width,'height':900})
            errors=[]
            ui.on("pageerror",lambda e:errors.append(str(e)))
            ui.goto(doc.as_uri())
            ui.wait_for_selector('#view[data-ready="1"]',timeout=10000)
            def select(key,percent,diff):
                ui.locator(f'button[data-key="{key}"]').click()
                ui.locator('#diff').set_checked(diff)
                ui.locator('#pct').fill(str(percent))
                return ui.locator('canvas').evaluate("""c=>{let bytes=c.getContext('2d').getImageData(0,0,640,360).data,count=0;for(let i=0;i<bytes.length;i+=4)if(Math.max(bytes[i],bytes[i+1],bytes[i+2])>=12)count++;return count}""")
            count=select('fxaa',0,True)
            assert count==33120,count
            assert select('stock',0,True)==select('copy',0,True)==103873
            assert select('fxaa',100,True)==select('copy',100,False)
            select('stock',50,False)
            ui.locator('#zoom').check()
            assert ui.locator('canvas').bounding_box()['width']==1280
            ui.locator('#zoom').uncheck()
            assert ui.evaluate('document.documentElement.scrollWidth')<=width
            assert not errors,errors
            links=ui.locator('a[href]').evaluate_all('a=>a.map(e=>e.getAttribute("href"))')
            for href in links:assert (A/href).is_file(),href
            print('width',width,'links',len(links),'FXAA pixels',count,'controls ok')
            ui.close()
    finally:b.close()