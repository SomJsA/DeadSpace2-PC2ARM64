"""R38 payload parity, migration and performance verification. Reads files only except evidence/r38 outputs."""
import csv,zipfile,sys,re,struct,json,hashlib
from pathlib import Path
from statistics import mean
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
B=ROOT/'work/build/r38'
E=ROOT/'evidence/r38'
D=E/'device'
sys.path.insert(0,str(HERE.parent/'r37'))
from audit import rd,stamp,sf_data,split_hz,digest,require,PREF,ENV,SAVE,GL,AA,RT
def j(p):return json.loads(rd(p))
def write(name,values):
    with (E/name).open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(values[0]))
        w.writeheader();w.writerows(values)
def package(tag,trial=True):
    m=j(B/tag/'package.json')
    old=j(E.parent/'r36/android.json')
    p=(B/tag if trial else ROOT/'deliverables')/m['apk']
    require(digest(p)==m['sha256'] and m['signer']==old['signer'] and p.stat().st_size==m['bytes'],'signature manifest')
    require((m['version'],m['code'])==(('0.2.15-internal',17) if trial else ('0.2.16-internal',18)),'version')
    if not trial:
        earlier=next(p for p in [j(B/'t1/package.json'),j(B/'t2/package.json')] if p['sha256']==m['test_sha256'])
        require(m['test_sha256']==earlier['sha256'] and m==j(E/'android.json'),'test apk')
        require({k for k,v in earlier['entries'].items() if m['entries'][k]!=v}=={'AndroidManifest.xml'},'trial parity')
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'APK CRC')
        payload={k:hashlib.sha256(z.read(k)).hexdigest() for k in z.namelist() if not k.startswith('META-INF/')}
        require(payload==m['entries'] and payload.keys()==old['entries'].keys(),'payload')
        diff=[k for k,v in payload.items() if old['entries'][k]!=v]
        require(set(diff)<={'AndroidManifest.xml','classes.dex','lib/arm64-v8a/libds2.so','assets/ds2-settings.json'},diff)
        for k in payload:
            require(not k.lower().endswith(('.exe','.dat','.vp6','.ini','.p12','.key','.deadspace2saved')),k)
        cfg=json.loads(z.read('assets/ds2-settings.json'))
        old_cfg=j(HERE.parent/'r36/assets/ds2-settings.json')
        by={a['id']:a for a in cfg['items']}
        require(len(by)==len(cfg['items'])==33 and cfg['version']==38,'schema')
        for item in old_cfg['items']:
            new=by[item['id']]
            require(item['default']==new['default'] and set(item['values'])<=set(new['values']),'preference compatibility')
            if item['id']!='fps': require(item==new,item['id'])
        require(by['fps']['values']==[30,45,60,90,120] and by['fps']['quick'],'fps')
        require(all(by[k]['default']==1 and by[k]['marker'] for k in ('autoRefresh','vsync')),'switch names')
        require('VSyncRefreshRateFix' in cfg['patch'] and 'SMAA 1x' in z.read('assets/Notices.txt').decode(),'notes')
        dex=z.read('classes.dex')
        for s in (b'preferredDisplayModeId',b'RefreshMatch;',b'RefreshPlan;',b'setFrameRate',b'ds2.launcher.34',b'autoRefresh',b'vsync'):
            require(s in dex,s)
        lib=z.read('lib/arm64-v8a/libds2.so')
        require(lib[:5]==b'\x7fELF\x02' and int.from_bytes(lib[18:20],'little')==183,'abi')
        for s in (b'[r38] adapter=',b'[r38] EGL requested=',b'[r38] game limiter',b'[r36] pipeline ready='):
            require(s in lib,s)
    print('Verified',m['version'],m['sha256'],len(payload),'files')
    return m
CASES={'f120b':(120,1,1,120,1),'f90':(90,1,3,90,1),'f120':(120,1,1,120,1),'f45':(45,2,3,90,1),'f60off':(60,1,0,None,0)}
def check(k,apk):
    fps,scale,mode,hz,switches=CASES[k]
    d=D/k
    cfg=j(d/'configuration.json')
    params=cfg['settings']
    require(cfg['original']==PREF and params['resolution']==1080 and params['sharpen']==params['fxaa']==0,'configuration')
    require(params['autoRefresh']==params['vsync']==switches and params['fps']==fps and params['supersample']==scale*100,k)
    require(j(d/'case.json')['sha256']==j(d/'slot.json')[-1]==SAVE,'isolated save')
    timeline=rd(d/'timeline.txt')
    for term in ('Continue confirmed; no more inputs','removed verified temporary copy; empty','fully returned','restored and verified preferences '+PREF,apk['sha256'],ENV):
        require(term in timeline,term)
    require('menu ENTER' not in timeline.split('Continue confirmed; no more inputs')[-1],k)
    ret=rd(d/'return.txt')
    for term in ('BlackActivity','isKeyguardShowing=false','mWakefulness=Awake','no-game-pid'):require(term in ret,term)
    ds=rd(d/'ds2.log')
    log=rd(d/'logcat.txt')
    require(len(re.findall(r'\[void\] CreateFile\([^\n]*ds_slot_02\.deadspace2saved\)[^\n]* handle ',ds,re.I))>=2,'save opened')
    plan=re.search(r'\[r38\] requested=(\d+) cap=(\d+) auto=(\d) vsync=(\d) adapter=(\d+) mode=(\d+) targetHz=([\d.]+) physical=(\d+x\d+)',log)
    require(plan and list(map(int,plan.groups()[:4]))==[fps,fps,switches,switches],k)
    adapter=int(plan[5])
    require(int(plan[6])==mode and plan[8]=='1264x2780','physical mode')
    if switches:
        vote='preferredRefreshRate=120.0 modeId=0' if k=='f120b' else f'preferredModeId={mode}'
        require(adapter==round(float(plan[7]))==hz and vote in log and f'surface fps hint={fps}.0' in log,k)
    else:
        require('window preferredModeId=' not in log and 'surface fps hint=' not in log and float(plan[7])==0,k)
    target=f'{2376*scale}x{1080*scale}'
    req=f'[r38] adapter={adapter} cap={fps} vsync={switches} match={switches}'
    require(req in log and f'[launch34] surface=2376x1080 render={target} fps={fps} fxaa=0' in log,'native snapshot')
    dev=re.search(r'CreateDevice [^\n]*backbuffer=(\d+x\d+)[^\n]*refresh=(\d+) interval=([0-9A-Fa-f]{8})',ds)
    require(dev and dev[1]==target and int(dev[2]) in (0,adapter),'virtual D3D')
    require(f'blit src={target} egl=2376x1080 dst=2376x1080' in ds,'output')
    if scale>1:require(f'pipeline ready=1 input={target} resolve=2376x1080 output=2376x1080' in ds,'SSAA')
    require(f'EGL requested={switches} allowed=0..1 known=1 applied={switches} accepted=1' in ds and f'frame limit {fps}, EGL swap interval {switches}' in ds,'swap')
    game=re.search(r'\[r38\] game limiter count=2 base=([\d.]+) target=([\d.]+) ms',ds)
    require(dev[3].upper()==('00000001' if switches else '80000000'),'vertical sync')
    if switches:require(game and abs(float(game[2])-1000/fps)<.001,'engine interval')
    require(not re.search(r'\[gl\] error |GL error 0[5-9]|framebuffer incomplete|\[r36\][^\n]*(?:ready=0|fallback|failed)|FATAL EXCEPTION|Fatal signal \d+',log+ds,re.I),'GL errors')
    start,end=map(stamp,rd(d/'window.txt').splitlines())
    g=[]
    for line in log.splitlines():
        m=GL.search(line)
        if not m:continue
        date=stamp(str(start.year)+'-'+line[:18])
        if start<=date<=end:g.append((date,int(m[1]),float(m[2]),float(m[4]),int(m[6])))
    windows=[]
    for (a,x,*_),(z,y,reported,cpu,draws) in zip(g,g[1:]):
        dt=(z-a).total_seconds()
        require(4.75<dt<5.25 and abs((y-x)/dt-reported)<.28 and draws>1000,(k,y-x,dt,reported))
        require(f'[aa] frame={y} frames={y-x} fxaa=0' in log,'AA')
        windows.append(dict(case=k,start=str(a),end=str(z),frames=y-x,seconds=dt,gl=reported,cpu=cpu,draws=draws))
    require(len(windows)>=2 and (end-start).total_seconds()>=17,'window length')
    sf,intervals,snapshots=sf_data(d,start,end)
    q=j(d/'verified.json')
    require(q['tail_sha']==digest(d/'tail.png') and q['terminal']>.6 and q['wall']>.75,'scene')
    gl=mean(v['gl'] for v in windows)
    require(abs(sf['sf_fps']-q['sf'])<.01 and abs(gl-q['gl'])<.06,'counter crosscheck')
    require(abs(sf['sf_fps']-gl)<3,'GL vs actual, inspect')
    r=dict(case=k,test='t2' if k=='f120b' else 't1',cap=fps,render=target,mode=mode,match=switches,vsync=switches,adapter_hz=adapter,game_interval=dev[3],limiter_ms=float(game[2]) if game else None,
           gl_mean=round(gl,3),gl_min=min(v['gl'] for v in windows),gl_max=max(v['gl'] for v in windows),gl_draws=round(mean(v['draws'] for v in windows)),
           sf_hz=sf['refresh_hz'],sf_fps=sf['sf_fps'],seconds=sf['sf_seconds'],count=sf['intervals'],p50=sf['p50_ms'],p95=sf['p95_ms'],longest=sf['max_ms'],over25=sf['over25'],
           near22=sum(21<=t['dt_ms']<=23 for t in intervals),
           temp_c=int(re.search(r'temperature:\s+(\d+)',ret)[1])/10)
    print(k,round(gl,2),'FPS game',sf['sf_fps'],'FPS displayed',sf['refresh_hz'],'Hz',sf['p95_ms'],'ms p95',dev[3],r['limiter_ms'])
    return r,windows,intervals,split_hz(k,intervals,snapshots)
def run():
    trial=package('t1')
    alt=package('t2')
    require({s for s,h in trial['entries'].items() if alt['entries'][s]!=h}=={'classes.dex'},'alternative scope')
    results=[];wins=[];all_dt=[];rates=[]
    for k in CASES:
        if '--partial' in sys.argv and not (D/k/'verified.json').exists():continue
        r,w,i,s=check(k,alt if k=='f120b' else trial)
        results.append(r);wins+=w;all_dt+=i;rates+=s
    if '--partial' in sys.argv:return
    require(len(results)==5,'pending')
    write('cases.csv',results);write('windows.csv',wins);write('intervals.csv',all_dt);write('refresh.csv',rates)
    (E/'measurements.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    if '--final' in sys.argv:package('final',False)
if __name__=='__main__':run()
