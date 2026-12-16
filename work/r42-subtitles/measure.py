"""Quantify visible glyphs on original device screenshots. Read only, no text sampling on the device."""
from pathlib import Path
import json,sys,re,hashlib,struct
import numpy as np
import cv2
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/'evidence/r42-subtitles'
DEVICE=OUT/'device'
SCALES=(0,100,110,125,150,175)
SIZE=2376,1080
def screen(scale,sec):
    return DEVICE/f'f{scale}'/f'q{sec:03}.png'
def readimg(path):
    im=cv2.imdecode(np.fromfile(path,dtype=np.uint8),cv2.IMREAD_COLOR)
    assert im is not None and im.shape[:2]==SIZE[::-1],path
    return im
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def txt(path):
    return path.read_text(encoding='utf-8-sig',errors='replace')
def mask(im,thr=151,sat=27):
    v=cv2.min(cv2.min(im[:,:,1],im[:,:,0]),im[:,:,2])
    b=cv2.max(cv2.max(im[:,:,1],im[:,:,0]),im[:,:,2])
    return ((v>=thr)&(b-v<=sat))
def runs(a, gap=1):
    idx=np.flatnonzero(a)
    if idx.size==0:return []
    return [(seg[0].item(),seg[-1].item()+1) for seg in np.split(idx,np.flatnonzero(np.diff(idx)>gap+1)+1)]
def group(im,rect=(220,630,2156,1070),thr=151,sat=27,count=15,gap=2):
    x0,y0,x1,y1=rect
    ink=mask(im[y0:y1,x0:x1],thr,sat)
    lines=[]
    for a,b in runs(ink.sum(1)>=count,gap):
        if b-a<5: continue
        h=ink[a:b]
        xs=np.flatnonzero(h.sum(0)>=2)
        if not len(xs):continue
        lines.append((x0+int(xs[0]),y0+a,x0+int(xs[-1])+1,y0+b,int(h.sum())))
    return lines
def diagnostic(k,sec=None):
    for path in sorted((DEVICE/f'f{k}').glob('q*.png')):
        if sec and int(path.stem[1:]) not in sec:continue
        im=readimg(path)
        ans=[]
        for l,t,r,b,size in group(im):
            ans.append('%d-%d:%dx%d@%d'%(t,b-1,r-l,b-t,l))
        print(path.parent.name,path.stem,' '.join(ans))
if __name__=='__main__':
    diagnostic(int(sys.argv[1]),list(map(int,sys.argv[2:])))

def outline(im,t=169,sat=27,r=4):
    # Require a neutral light pixel and nearby dark ink outline. Most skin,
    # light table areas and steel textures fail one of these checks.
    light=mask(im,t,sat)
    v=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    lo=cv2.erode(v,np.ones((2*r+1,2*r+1),'uint8'))
    return light & (v.astype('int16') - lo > 107)
def text_runs(binary,x0,x1,y0,y1,limit,space=2):
    part=binary[y0:y1,x0:x1]
    rows=[]
    for a,b in runs(part.sum(1)>=limit,space):
        if b-a<6:continue
        q=part[a:b]
        spans=[]
        for l,h in runs(q.sum(axis=0)>0,16):
            if q[:,l:h].sum()>46:
                spans.append((int(x0+l),int(x0+h-1)))
        if spans:rows.append((y0+a,y0+b-1,spans))
    return rows
def sample(k,sec):
    img=readimg(screen(k,sec))
    bits=outline(img)
    if sec==100:return text_runs(bits,1005,1370,833,1039,3)
    return text_runs(bits,110,2240,720,1075,48)
