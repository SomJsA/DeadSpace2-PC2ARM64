"""Local contact proof of timing; all strips reference the native device PNGs."""
from measure import *
from playwright.sync_api import sync_playwright
k=sys.argv[1]
assert re.fullmatch(r'f\d+(seq)?',k)
base=DEVICE/k
files=sorted(base.glob('q*.png'))
assert files
parts=[]
for x in files:
    if int(x.stem[1:])<80:continue
    parts.append(f'<article><strong>{x.stem[1:]} s</strong><div><img src="{x.as_uri()}"></div></article>')
ht=305
width=2516
h=(ht+6)*len(parts)
scale=min(0.61,1540/max(width,h))
proof=HERE/('inspection-'+k+'.html')
proof.write_text(f'''<!doctype html><meta charset="utf-8">
<style>body{{margin:0;background:#19202a;font:32px Consolas;color:#8de8eb;width:{width}px}}article{{display:flex;align-items:center;border-bottom:6px solid #475361}}strong{{flex:none;display:block;width:140px;text-align:center}}div{{overflow:hidden;position:relative;width:2376px;height:{ht}px}}img{{position:absolute;bottom:0;display:block;width:2376px;height:1080px;}}</style>'''+''.join(parts),'utf8')
dest=HERE/(k+'.jpg')
with sync_playwright() as pw:
    b=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
    try:
        pg=b.new_page(viewport=dict(width=width,height=h),device_scale_factor=scale,offline=True)
        pg.goto(proof.as_uri())
        pg.locator('img').evaluate_all('async els=>Promise.all(els.map(e=>e.decode()))')
        for quality in [87,77,65]:
            pg.screenshot(path=str(dest),quality=quality,type='jpeg')
            if dest.stat().st_size<=375000:break
    finally:b.close()
print(k,dest.stat().st_size,round(width*scale),round(h*scale))
