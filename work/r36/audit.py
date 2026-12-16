"""Compare untouched phone frames in the R35 and R36 folders. No phone access."""
from pathlib import Path
import numpy as np,cv2,hashlib,re,json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EV=ROOT/'evidence/r36'
PRIOR=ROOT/'evidence/r35-clarity'
sys.path.insert(0,str(HERE.parent/'r35'))
from measure import areas,metrics,region
LABELS={
    'a':('FXAA',100,1,0),'b':('关抗锯齿',100,0,0),
    'smaa':('SMAA 1×',100,2,0),'sharp':('FXAA ＋ 中锐化',100,1,50),
    's125':('超采样 1.25×',125,0,0),'s150':('超采样 1.5×',150,0,0),'s200':('超采样 2×',200,0,0),
    'mix':('1.5× ＋ SMAA ＋ 轻锐化',150,2,25)}
def folder(key):
    return (PRIOR if key in ('a','b') else EV)/'device'/key
def source(k,n=1):
    return folder(k)/('frame%d.png'%n)
def frame(k,n=1):
    p=source(k,n)
    assert p.is_file() and p.stat().st_size>0,p
    im=cv2.imread(str(p))
    assert im.shape==(1080,2376,3)
    return im
def graydiff(im,name):
    rc={'arm':(672,398,218,156),'wall':(1530,405,250,191),'terminal':(1000,371,436,346),'spine':(478,355,209,326)}[name]
    a=region(im,rc).astype('float64')
    return float((np.abs(np.diff(a,axis=1)).mean()+np.abs(np.diff(a,axis=0)).mean())*.5)
def check(k):
    home=folder(k)
    title,mul,mode,sharp=LABELS[k]
    log=(home/'ds2.log').read_text('utf8',errors='replace')
    launch=(home/'launch.txt').read_text('utf8',errors='replace')
    timeline=(home/'timeline.txt').read_text('utf8',errors='replace')
    cfg=json.loads((home/'configuration.json').read_bytes())['settings']
    baseline=json.loads((folder('a')/'configuration.json').read_bytes())['settings']
    baseline.update({'fxaa':mode})
    if k not in ('a','b'):baseline.update(supersample=mul,sharpen=sharp)
    assert cfg==baseline,(k,cfg)
    wh=[2376*mul//100,1080*mul//100]
    sz='%dx%d'%tuple(wh)
    assert 'backbuffer='+sz in log and 'egl=2376x1080' in log
    assert f'surface=2376x1080 render={sz} fps=30 fxaa={int(mode==1)}' in launch
    assert 'ddc26ab5e17fdcfc0e07deb1e380ba946ec304ebaaec4642d2cb2e1c7042545c' in (home/'case.json').read_text('utf8')
    if k not in ('a','b'):
        assert f'base=2376x1080 request={mul} scale={mul} render={sz} aa={mode} sharpen={sharp}' in launch+log
        assert f'pipeline ready=1 input={sz} resolve=2376x1080 output=2376x1080 smaa={int(mode==2)} sharp={sharp}' in launch+log
        assert '[r36] fallback' not in log+launch and '[gl] error' not in log
        calls=re.findall(r'\[r36\] frames=(\d+) resolve=(\d) smaa=(\d) sharp=(\d+)',log+launch)
        assert calls and max(int(c[0]) for c in calls)>=600
        for _,r,m,v in calls:
            assert (int(r),int(m),int(v))==(int(mul>100),int(mode==2),sharp)
    aa=re.findall(r'\[aa\] frame=(\d+) frames=(\d+) fxaa=(\d+)',log)
    fps=dict(re.findall(r'\[gl\] frame (\d+): ([\d.]+) fps',log))
    samples=[[int(f),float(fps[f]),int(count),int(aa_on)] for f,count,aa_on in aa if f in fps][-2:]
    assert len(samples)==2 and all(q[3]==(q[2] if mode==1 else 0) for q in samples)
    pics=[]
    for n in [1,2]:
        sha=hashlib.sha256(source(k,n).read_bytes()).hexdigest()
        assert sha in timeline
        im=frame(k,n)
        png_gray=cv2.imread(str(source(k,n)),cv2.IMREAD_GRAYSCALE)
        pics.append(dict(sha256=sha,detail=metrics(im),graydiff={m:graydiff(png_gray,m) for m in ['arm','spine','terminal','wall']}))
    mem=(home/'memory.txt').read_text('utf8') if (home/'memory.txt').is_file() else ''
    pss=re.search(r'TOTAL PSS:\s*(\d+)',mem)
    assert 'fully returned' in timeline
    return dict(label=title,long=title,render=wh,samples=samples,captures=pics,pss=round(int(pss[1])/1024) if pss else None)
def verify(keys):
    states={}
    for k in keys:
        row=check(k)
        vals=[np.mean([img['graydiff'][zone] for img in row['captures']]) for zone in ('arm','spine','terminal','wall')]
        print(k,row['render'],[a[1] for a in row['samples']],*[round(v,3) for v in vals])
        states[k]=row
    return states
if __name__=='__main__':
    verify(sys.argv[1:] or list(LABELS))
