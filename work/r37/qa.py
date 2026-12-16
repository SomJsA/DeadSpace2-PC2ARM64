"""Validate the local, offline performance report without opening a visible browser."""
from report import *
from playwright.sync_api import sync_playwright

def preview():
    # Never invent observations for missing cells when testing the layout.
    data=dict(rows=[],traces={},windows={},rates=[])
    for k in CASES:
        d=DEVICE/k
        if (d/'timeline.txt').exists() and 'fully returned' in rd(d/'timeline.txt'):
            r,w,i,s,c=check_case(d)
            data['rows'].append(r)
            data['traces'][k]=[a['dt_ms'] for a in i]
            data['windows'][k]=[a['reported_fps'] for a in w]
    return web(data).replace("      let b=el('button','cell'", "      if(!v){host.append(el('div','caption','—'));continue}let b=el('button','cell'")
def check_ui(partial):
    if not partial:
        src=rd(E/'index.html')
        require('__AOSP__' not in src and '__DATA__' not in src,'substitutions')
        links=set(re.findall(r'href="([^"]+)"',src)+re.findall(r'\]\(([^)]+)\)',rd(E/'RESULT.md')))
        missing=[s for s in links if not s.startswith('https:') and not (E/s).is_file()]
        require(not missing,missing)
    errors=[]
    with sync_playwright() as p:
        app=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,args=['--force-color-profile=srgb','--disable-background-networking','--disable-extensions'])
        tab=app.new_page(viewport={'width':1280,'height':984},offline=True,device_scale_factor=1)
        tab.set_default_timeout(3500)
        tab.on('pageerror',lambda e:errors.append(str(e)))
        if partial: tab.set_content(preview())
        else: tab.goto((E/'index.html').as_uri())
        require(not errors,errors)
        picks=tab.locator('[data-case]').count()
        require(picks>=9 if partial else picks==12,picks)
        require(tab.locator('#stats strong').count()==8,'details')
        require(tab.locator('#rawTable tbody tr').count()>=picks+1,'run count')
        if not partial:
            tab.screenshot(path=str(HERE/'report-desktop.jpg'),quality=78)
        for metric in ['gl_fps','p95_ms','pss_mib','sf_fps']:
            tab.locator('[data-metric="'+metric+'"]').click()
            require(tab.locator('.cell[aria-pressed=true]').count()==1,metric)
        for key in tab.locator('[data-case]').evaluate_all('(btn)=>btn.map(v=>v.dataset.case)'):
            tab.locator('[data-case="'+key+'"]').click()
            require(tab.locator('#chart .timing').count()>=4,key)
            require(tab.locator('#chart svg rect').count()>80,key)
            for path in tab.locator('#links a').evaluate_all('(a)=>a.map(x=>x.getAttribute("href"))'):
                require((E/path).is_file(),path)
        tab.locator('#first').click()
        require('首轮' in tab.inner_text('#picked') and '55.37' in tab.inner_text('#stats'),'first sample')
        tab.locator('#repeat').click()
        require('复测' in tab.inner_text('#picked') and '53.84' in tab.inner_text('#stats'),'long sample')
        if 's200f45b' in CASES:
            tab.locator('[data-case="s200f45"]').click()
            tab.locator('#repeat').click()
            require('复测' in tab.inner_text('#picked') and '45 帧' in tab.inner_text('#picked'),'45hz detail')
            tab.locator('#first').click()
        tab.locator('#show60').click()
        require('3 – 5' in tab.inner_text('#posLabel'),'60hz')
        tab.locator('#show90').click()
        require('14 – 16' in tab.inner_text('#posLabel'),'90hz')
        require(tab.locator('#chart .timing').first.locator('rect[fill="var(--violet)"]').count()>70,'90hz marks')
        if not partial:
            tab.locator('#view summary').click()
            tab.wait_for_function("document.getElementById('still').naturalWidth===2376")
            tab.locator('#view summary').click()
        tab.locator('[data-case="s200f60b"]').click()
        tab.locator('#raw summary').click()
        for width in (1280,768,420,360,320):
            tab.set_viewport_size(dict(width=width,height=914))
            tab.evaluate('scrollTo(0,0)')
            check=tab.evaluate("""()=>[document.documentElement.scrollWidth,innerWidth,[...document.querySelectorAll('.cell,.caption,.metrics button')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.textContent)]""")
            require(check[0]<=check[1] and not check[2],check)
            if not partial and width==420:tab.screenshot(path=str(HERE/'report-phone.jpg'),quality=78)
        app.close()
    require(not errors,errors)
    print('Offline UI OK',picks,'cells, 4 metrics, 5 widths, first/retest, refresh controls')
if __name__=='__main__': check_ui('--preview' in sys.argv)
