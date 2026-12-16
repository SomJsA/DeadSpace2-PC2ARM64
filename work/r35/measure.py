from pathlib import Path
import sys,cv2,numpy as np
ROOT=Path(__file__).resolve().parents[2]
EV=ROOT/'evidence/r35-clarity'
def source(label,n=1):
    if label.startswith('r33-'):
        return ROOT/'evidence/r33-native/device/aa3'/label[4:]/'tail.png'
    return EV/'device'/label/('frame%d.png'%n)
def frame(label,n=1):
    p=source(label,n)
    assert p.is_file() and p.stat().st_size>0
    im=cv2.imread(str(p),cv2.IMREAD_COLOR)
    assert im is not None and im.shape==(1080,2376,3), (str(p),im.shape if im is not None else None)
    return im
def preview(label,n=1):
    im=frame(label,n)
    dst=EV/'measures'
    dst.mkdir(parents=True,exist_ok=True)
    file=dst/(label+str(n)+'.jpg')
    assert cv2.imwrite(str(file),cv2.resize(im,(1188,540),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,89])
    print(label,n,source(label,n).stat().st_size,file.name,file.stat().st_size)
def luma(im):
    return cv2.cvtColor(im.astype('float32'),cv2.COLOR_BGR2GRAY)
def region(a,box):
    x,y,w,h=box
    return a[y:y+h,x:x+w]
def stats(a):
    def grad(im):
        return np.hypot(*(cv2.Sobel(im,-1,dx,dy,ksize=3,scale=0.125) for dx,dy in ((1,0),(0,1))))
    smooth=cv2.GaussianBlur(a,(0,0),1.30)
    g=grad(a)
    s=grad(smooth)
    sharp=np.abs(cv2.Laplacian(a,-1))
    m=(s>=4) & (smooth>=14) & (smooth<235)
    m[:3]=0;m[-3:]=0;m[:,:3]=0;m[:,-3:]=0
    return [round(float(v),4) for v in (a.mean(),m.mean(),np.sum(g[m]*s[m])/np.sum(s[m]**2),np.mean(sharp[m])/np.mean(s[m]),np.percentile(g[m],90))]

import json,hashlib,re
areas={'suit':(544,352,418,365),'spine':(478,355,209,336),'arm':(693,390,272,300),'terminal':(1000,371,436,346),'wall':(1495,345,432,300),'floor':(123,789,351,267)}
def sobel(a):
    return np.hypot(cv2.Sobel(a,-1,1,0,ksize=3,scale=0.125),cv2.Sobel(a,-1,0,1,ksize=3,scale=0.125))
def metrics(im):
    gray=luma(im)
    result={}
    for key,rc in areas.items():
        a=region(gray,rc)
        g=sobel(a); sm=sobel(cv2.GaussianBlur(a,(0,0),1.5))
        lap=np.abs(cv2.Laplacian(a,-1))
        # Ratio of local contrast lost at radius 0.8 to contrast lost at 2.0.
        # Ignore border pixels and remove the DC light level from both terms.
        x=a-cv2.GaussianBlur(a,(0,0),.8)
        y=a-cv2.GaussianBlur(a,(0,0),2.)
        hf=lambda u:np.sqrt((u[6:-6,6:-6]**2).mean())
        result[key]={k:round(float(v),5) for k,v in [('high_ratio',hf(x)/hf(y)),('grad_rms',hf(g)),('contrast_ratio',hf(g)/hf(sm)),('lap_rms',hf(lap)),('luma',a.mean())]}
    return result
def run(label):
    folder=EV/'device'/label
    frames=[]
    reference=frame('a')
    for n in [1,2]:
        im=frame(label,n)
        fields=metrics(im)
        for key,rc in areas.items():
            x,y,w,h=rc
            r=region(reference,rc)
            other=im[y-8:y+h+8,x-8:x+w+8]
            _,score,_,(a,b)=cv2.minMaxLoc(cv2.matchTemplate(other,r,cv2.TM_CCOEFF_NORMED))
            fields[key]['match']=round(score,5); fields[key]['shift']=[a-8,b-8]
        frames.append(dict(sha256=hashlib.sha256(source(label,n).read_bytes()).hexdigest(),regions=fields))
    if not label.startswith("r33"):
        cfg=json.loads((folder/'configuration.json').read_bytes())['settings']
        src=json.loads((EV/'device/a/configuration.json').read_bytes())['settings']
        diff={x:y for x,y in cfg.items() if src[x]!=y}
        log=(folder/'ds2.log').read_text(errors='replace')
        size=re.search(r'CreateDevice [^\n]*backbuffer=(\d+)x(\d+)',log)
        assert size
        shape=[int(x) for x in size.groups()]
        aa=re.findall(r'\[aa\] frame=(\d+) frames=(\d+) fxaa=(\d+)',log)
        fps=dict(re.findall(r'\[gl\] frame (\d+): ([\d.]+) fps',log))
        samples=[[int(f),float(fps[f]),int(count),int(aa_on)] for f,count,aa_on in aa if f in fps][-2:]
        state={'diff':diff,'render':shape,'samples':samples}
    else:state={}
    return dict(label=label,**state,frames=frames)
def summary(labels):
    dst=EV/'measures'
    dst.mkdir(parents=True,exist_ok=True)
    data=[run(label) for label in labels]
    print('ROI',*areas)
    for d in data:
        avg=lambda key,m:np.mean([s['regions'][key][m] for s in d['frames']])
        print(d['label'],d.get('render'),d.get('diff'),d.get('samples',[])[-1:])
        print('ratio%, f1/f2', ' '.join('/'.join('%.1f'%(100*f['regions'][key]['high_ratio']) for f in d['frames']) for key in areas))
        print('match',*[round(avg(k,'match'),3) for k in areas])
        print('gradient',*[round(avg(k,'grad_rms'),2) for k in areas])
    (dst/'metrics.json').write_text(json.dumps(dict(boxes=areas,cases=data),indent=2),encoding='utf8')
if __name__=='__main__':
    labels=sys.argv[1:]
    for key in labels:
        if not (EV/'measures'/(key+'1.jpg')).exists():
            preview(key)
    summary(labels)
