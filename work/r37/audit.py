"""Rebuild R37 from the Android coordinator's read-only evidence. No ADB, no external dependencies."""
from pathlib import Path
import csv, json, re, math, struct, hashlib, sys
from datetime import datetime
from statistics import mean
E=Path(__file__).resolve().parents[2]/'evidence'/'r37-perf'
DEVICE=E/'device'
APK='e029ce868d20d10da378ffbcb730203b8e1702daaeb32132cf4a224d1e9c0271'
ENV='593bb27052ba5228c433310c70f8dfeaab61b8979a519a9374be8b94a6ef0dfb'
PREF='90e2a6a67101914311db2c73c62e2b458b159faa4a2fe804f4341b506108c5ee'
SAVE='ddc26ab5e17fdcfc0e07deb1e380ba946ec304ebaaec4642d2cb2e1c7042545c'
SCALES=(100,125,150,200)
CAPS=(30,45,60)
CASES=[f's{s}f{f}' for s in SCALES for f in CAPS]+['s200f60b']
if (DEVICE/'s200f45b'/'timeline.txt').is_file() and 'fully returned' in (DEVICE/'s200f45b'/'timeline.txt').read_text(encoding='utf-8',errors='replace'): CASES.append('s200f45b')
LINK='https://android.googlesource.com/platform/frameworks/native/%2B/master/services/surfaceflinger/FrameTracker.cpp#169'
def rd(p):
    return p.read_text(encoding='utf-8-sig',errors='replace')
def require(test,msg):
    if not test: raise ValueError(msg)
def rows_csv(name,rows):
    with (E/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
def stamp(s):
    return datetime.fromisoformat(s[:26])
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def pct(v,q):
    return sorted(v)[math.ceil(q*len(v))-1]
def sf_data(d,start,end):
    """Only overlapping ring snapshots strictly bracketed by the phone's wall time.
    Discard history up to the first snapshot's latest valid presentation."""
    layername='layer-parsed.txt' if d.name=='s200f60' else 'layer.txt'
    layer=rd(d/layername).strip()
    require(re.fullmatch(r'SurfaceView\[io.github.ds2port/io.github.ds2port.GameActivity\]\(BLAST\)#\d+',layer),layer)
    stamps=set()
    snapshots=[]
    overlap=[]
    excluded=[]
    periods=set()
    for p in sorted((d/'sf').glob('[0-9]*.txt')):
        raw=rd(p).splitlines()
        require(len(raw)>7 and 'OPlusFrameTracker' in raw,p)
        if not (start<=stamp(raw[0])<=stamp(raw[-3])<=end):
            excluded.append(p.name)
            continue
        periods.add(int(raw[3]))
        vals={int(b) for a,b,c in re.findall(r'^(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]*$', '\n'.join(raw[4:]), re.M) if 0<int(b)<9223372036854775807}
        require(vals and int(min(vals))>0,p)
        if snapshots:
            overlap.append(len(vals & prev))
            require(overlap[-1] and max(vals)>snapshots[-1]['latest'],f'{p} missing overlap or stalled')
        snapshots.append(dict(file=p.name,begin=raw[0],end=raw[-3],latest=max(vals),valid=len(vals),period_ns=int(raw[3]),hz=round(1e9/int(raw[3]))))
        stamps.update(vals)
        prev=vals
    require(len(snapshots)>=2 and periods,(d,len(snapshots),periods))
    t=sorted(i for i in stamps if snapshots[0]['latest']<=i<=snapshots[-1]['latest'])
    ms=[(b-a)/1e6 for a,b in zip(t,t[1:])]
    n=len(ms)
    changes=[a['hz'] for i,a in enumerate(snapshots) if not i or a['hz']!=snapshots[i-1]['hz']]
    bins=[sum(x<=14 for x in ms),sum(14<x<=19.5 for x in ms),sum(19.5<x<=25 for x in ms),sum(25<x<=40 for x in ms),sum(x>40 for x in ms)]
    require(sum(bins)==n and min(ms)>0,'frame time integrity')
    sec=(t[-1]-t[0])/1e9
    meta=dict(sf_fps=round(n/sec,4),sf_seconds=round(sec,5),intervals=n,refresh_hz='→'.join(map(str,changes)),periods_ns='/'.join(map(str,sorted(periods))),
              p50_ms=round(pct(ms,.50),4),p95_ms=round(pct(ms,.95),4),p99_ms=round(pct(ms,.99),4),
              max_ms=round(max(ms),4),le14=bins[0],ms14_19p5=bins[1],ms19p5_25=bins[2],ms25_40=bins[3],over25=bins[3]+bins[4],
              above25_pct=round(100*(bins[3]+bins[4])/n,3),above40=sum(v>40 for v in ms),
              polls=len(snapshots),min_overlap=min(overlap),excluded=','.join(excluded),layer=layer)
    intervals=[dict(case=d.name,number=i,begin_ns=a,end_ns=b,dt_ms=round((b-a)/1e6,6),end_s=round((b-t[0])/1e9,6)) for i,(a,b) in enumerate(zip(t,t[1:]),1)]
    return meta,intervals,snapshots

# Game log segments must have both ends fully inside the fixed-camera window.
GL=re.compile(r'\[gl\] frame (\d+): ([\d.]+) fps; per frame ([\d.]+) ms wall, ([\d.]+) ms cpu, ([\d.]+) ms machine wait, (\d+) draws, ([\d.]+) ms swap;')
RT=re.compile(r'\[rt\] frame (\d+): render thread ([\d.]+) ms busy, ([\d.]+) ms cpu per frame; game waits per frame ([\d.]+) ms for frames, ([\d.]+) ms for answers \([^)]+\), ([\d.]+) ms for ring')
AA=re.compile(r'\[aa\] frame=(\d+) frames=(\d+) fxaa=(\d+)')
def gl_data(d,log,start,end):
    g=[]
    rt={}
    aa={}
    for l in log.splitlines():
        if not ('[aa] frame=' in l or '[rt] frame ' in l or '[gl] frame ' in l): continue
        m=re.match(r'^(\d\d-\d\d \d\d:\d\d:\d\d\.\d+)\s+(\d+)\s+',l)
        if not m: continue
        ts=stamp(f'{start.year}-'+m[1])
        if not start<=ts<=end: continue
        if (a:=GL.search(l)): g.append((ts,int(a[1]),[float(z) for z in a.groups()[1:]],int(m[2])))
        if (r:=RT.search(l)): rt[int(r[1])]=list(map(float,r.groups()[1:]))
        if (b:=AA.search(l)): aa[int(b[1])]=(int(b[2]),int(b[3]))
    segments=[]
    require(len({z[3] for z in g})==1 and len(g)>=4,f'bad windows {d.name} {len(g)}')
    for (t0,f0,_,_),(t1,f1,v,pid) in zip(g,g[1:]):
        dt=(t1-t0).total_seconds()
        require(4.75<dt<5.25 and abs((f1-f0)/dt-v[0])<.25 and f1 in rt,(d.name,f1,dt,v))
        require(aa.get(f1)==(f1-f0,0),f'AA stats {f1} {aa.get(f1)}')
        fps,wall,cpu,wait,draws,swap=v
        busy,rtc,fw,ans,ring=rt[f1]
        segments.append(dict(case=d.name,pid=pid,start=t0.strftime('%H:%M:%S.%f')[:-3],end=t1.strftime('%H:%M:%S.%f')[:-3],
            first_counter=f0,last_counter=f1,frames=f1-f0,seconds=dt,reported_fps=fps,counter_fps=round((f1-f0)/dt,4),
            draws=draws,game_cpu_ms=cpu,render_cpu_ms=rtc,busy_ms=busy,swap_ms=swap,frame_wait_ms=fw,answer_ms=ans,ring_ms=ring,wall_ms=wall))
    n=sum(s['frames'] for s in segments)
    secs=sum(s['seconds'] for s in segments)
    agg=dict(gl_fps=round(n/secs,4),gl_reported_fps=round(mean(k['reported_fps'] for k in segments),3),
             gl_seconds=round(secs,4),gl_windows=len(segments),gl_frames=n,
             gl_low=min(k['reported_fps'] for k in segments),gl_high=max(k['reported_fps'] for k in segments))
    for k in ('draws','game_cpu_ms','render_cpu_ms','busy_ms','swap_ms','frame_wait_ms','answer_ms','ring_ms','wall_ms'):
        agg[k]=round(sum(s['frames']*s[k] for s in segments)/n,3)
    return agg,segments

def check_case(d):
    scale,cap=map(int,re.fullmatch(r's(\d+)f(\d+)b?',d.name).groups())
    w=2376*scale//100
    h=1080*scale//100
    target=f'{w}x{h}'
    cfg=json.loads(rd(d/'configuration.json'))
    slot=json.loads(rd(d/'slot.json'))
    case=json.loads(rd(d/'case.json'))
    settings=cfg['settings']
    require(cfg['original']==PREF and settings['resolution']==1080 and settings['supersample']==scale and settings['fps']==cap and settings['fxaa']==settings['sharpen']==settings['af']==0,'config')
    require(case['case']=='main-02' and slot[:2]==['420288','1771312752'] and slot[-1]==case['sha256']==SAVE,'wrong save')
    timeline=rd(d/'timeline.txt')
    for t in ('Continue confirmed; no more inputs','player and terminal','tail raw size (2376, 1080)','restored and verified preferences '+PREF,'removed verified temporary copy; empty',
              f'apk {APK} env {ENV} empty saves, no settings.txt, launcher hash {PREF}','fully returned'):
        require(t in timeline,t)
    ret=rd(d/'return.txt')
    for x in ('BlackActivity','isKeyguardShowing=false','mWakefulness=Awake','no-game-pid'): require(x in ret,x)
    log=rd(d/'logcat.txt')
    ds=rd(d/'ds2.log')
    require(f'[d3d9] CreateTexture {target} levels' in ds, 'texture target')
    require(len(re.findall(r'\[void\] CreateFile\([^\n]*ds_slot_02\.deadspace2saved\)[^\n]* handle ',ds,re.I))>=2,'save open')
    for x in (f'[r36] base=2376x1080 request={scale} scale={scale} render={target} aa=0 sharpen=0',
              f'[launch34] surface=2376x1080 render={target} fps={cap} fxaa=0 AF=0','mask=11101111111'):
        require(x in log,x)
    for x in (f'backbuffer={target} ',f'[gl] frame limit {cap}, EGL swap interval 1',
              f'[display] blit src={target} egl=2376x1080 dst=2376x1080 offset=0,0'):
        require(x in ds,x)
    if scale>100:
        require(f'[r36] pipeline ready=1 input={target} resolve=2376x1080 output=2376x1080 smaa=0 sharp=0' in ds, 'resolution')
        require('[r36] frames=1 resolve=1 smaa=0 sharp=0' in ds,'resolve')
    bad=re.search(r'\[gl\] error |GL error 0[5-9]|framebuffer incomplete|\[r36\][^\n]*(?:ready=0|fallback|failed)|FATAL EXCEPTION|Fatal signal \d+',log+ds,re.I)
    require(not bad,str(bad))
    with (d/'tail.png').open('rb') as f: head=f.read(24)
    require(head[:4]==b'\x89PNG' and struct.unpack('>II',head[16:24])==(2376,1080),'png size')
    start,end=map(stamp,rd(d/'window.txt').splitlines())
    temp=[int(re.search(r'temperature:\s+(\d+)',rd(d/(p+'.txt')))[1])/10 for p in ('before','after','return')]
    mem=rd(d/'memory.txt')
    pss,rss=[round(int(v)/1024,5) for v in re.search(r'TOTAL PSS:\s+(\d+)\s+TOTAL RSS:\s+(\d+)',mem).groups()]
    graphics=round(int(re.search(r'Graphics:\s+(\d+)',mem)[1])/1024,2)
    meta,intervals,snaps=sf_data(d,start,end)
    gl,windows=gl_data(d,log,start,end)
    data=dict(case=d.name,scale=scale,fps_limit=cap,input=target,mp=round(w*h/1e6,4),repeat=int(d.name.endswith('b')),
              window_start=start.isoformat(timespec='milliseconds'),window_s=round((end-start).total_seconds(),4),
              **gl,**meta,pss_mib=pss,rss_mib=rss,graphics_pss_mib=graphics,before_c=temp[0],after_c=temp[1],returned_c=temp[2])
    require(abs(meta['sf_fps']-gl['gl_fps'])<1.5,'SF vs GL discrepancy, inspect before accepting')
    require(gl['draws']>1000,'wrong scene draw call count')
    return data,windows,intervals,snaps,settings

def split_hz(case,iv,snaps):
    # Group consecutive, same-period observations. The transition poll pair is
    # left in the full trace but not attributed to a pure 60 or 90 Hz segment.
    blocks=[]
    for p in snaps:
        if not blocks or p['hz']!=blocks[-1][0]['hz']:blocks.append([])
        blocks[-1].append(p)
    rows=[]
    for chunk in blocks:
        if len(chunk)<2:continue
        start=chunk[0]['latest']
        end=chunk[-1]['latest']
        ms=[v['dt_ms'] for v in iv if v['begin_ns']>=start and v['end_ns']<=end]
        require(abs(sum(ms)-(end-start)/1e6)<.01,'split continuity')
        rows.append(dict(case=case,hz=chunk[0]['hz'],first=chunk[0]['file'],last=chunk[-1]['file'],
                         start_sec=round((start-snaps[0]['latest'])/1e9,4),seconds=round((end-start)/1e9,4),
                         intervals=len(ms),fps=round(1e9*len(ms)/(end-start),4),p50_ms=round(pct(ms,.5),4),
                         p95_ms=round(pct(ms,.95),4),ms_21_23=sum(21<=v<=23 for v in ms),
                         near_33=sum(31<=v<=35 for v in ms),above25=sum(v>25 for v in ms),above40=sum(v>40 for v in ms)))
    return rows
def main(partial=False):
    results=[]
    windows=[]
    intervals=[]
    snapshots={}
    rates=[]
    shared=None
    for case in CASES:
        d=DEVICE/case
        if partial and (not (d/'timeline.txt').exists() or 'fully returned' not in rd(d/'timeline.txt')): continue
        try:
            v,a,b,s,c=check_case(d)
        except Exception as e:
            print('CHECK',case,e)
            raise
        same={k:x for k,x in c.items() if k not in ('supersample','fps')}
        if shared is None: shared=same
        require(same==shared,'differing baseline')
        results.append(v)
        windows+=a
        intervals+=b
        snapshots[case]=s
        rates+=split_hz(case,b,s)
        print('{case:9s} GL {gl_fps:6.3f} ({gl_low:.1f}-{gl_high:.1f}) SF {sf_fps:6.3f}/{sf_seconds:5.2f}s p95 {p95_ms:5.2f} >25 {above25_pct:6.2f}% >40 {above40:2d} {before_c:.1f}-{after_c:.1f}C {pss_mib:.1f}MiB'.format(**v))
    if partial: return
    require(len(results)==len(CASES),'incomplete')
    rows_csv('matrix.csv',results)
    rows_csv('windows.csv',windows)
    rows_csv('refresh.csv',rates)
    rows_csv('frame-times.csv',intervals)
    proof=dict(apk=APK,env=ENV,prefs=PREF,save=SAVE,common=shared,results=results,windows=windows,snapshots=snapshots,rates=rates)
    (E/'verified.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    files=[]
    for case in CASES:
        d=DEVICE/case
        files+=[d/(n+'.txt') for n in ('timeline','layer','return','window','logcat','before','after','memory')]
        files+=[d/p for p in ('ds2.log','tail.png','configuration.json','case.json','slot.json')]
        if case=='s200f60': files.append(d/'layer-parsed.txt')
        files+=sorted((d/'sf').glob('[0-9]*.txt'))
    (E/'inputs.sha256').write_text(''.join(f'{digest(p)}  {p.relative_to(E).as_posix()}\n' for p in files),encoding='utf-8')
if __name__=='__main__':
    main('--partial' in sys.argv)
