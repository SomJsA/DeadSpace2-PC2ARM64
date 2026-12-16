"""Compare the fixed terminal, excluding the player's idle animation, changing prompt and touch buttons."""
from pathlib import Path
import numpy as np,cv2,csv
R=Path(__file__).resolve().parents[2]
D=R/'evidence/r32-near/device'
cv2.setRNGSeed(20261215)
def load(path):
    assert 0<path.stat().st_size<400000
    a=cv2.imread(str(path),cv2.IMREAD_GRAYSCALE)
    assert a is not None and a.shape[1]<=1568
    return a
def match(ref,other):
    a,b=load(ref),load(other)
    if a.shape!=b.shape:raise ValueError((a.shape,b.shape))
    act=cv2.SIFT_create(contrastThreshold=.012)
    mask=np.zeros_like(a)
    h,w=mask.shape
    def roi(x0,y0,x1,y1,value):
        mask[round(y0*h):round(y1*h),round(x0*w):round(x1*w)]=value
    roi(.408,.18,.710,.865,255)
    roi(.459,.353,.567,.609,0)
    ka,da=act.detectAndCompute(a,mask)
    kb,db=act.detectAndCompute(b,None)
    matches=[m for m,n in cv2.BFMatcher().knnMatch(da,db,k=2) if m.distance<.75*n.distance]
    p,q=[np.float32([k[getattr(m,i)].pt for m in matches])for k,i in [(ka,'queryIdx'),(kb,'trainIdx')]]
    if len(p)<8:return {'n':len(p)}
    M,inlier=cv2.estimateAffine2D(p,q,ransacReprojThreshold=2,maxIters=3000)
    ok=inlier.reshape(-1)>0
    sx,sy=np.linalg.norm(M[:,:2],axis=0)
    delta=np.linalg.norm(p[ok]-q[ok],axis=1)
    return dict(n=int(ok.sum()),sx=round(float(sx),4),sy=round(float(sy),4),median_px=round(float(np.median(delta)),3),w=w,h=h)
if __name__=='__main__':
    result=[]
    for d in ['p1-540','p1-1080','p1-stock','p1-fxaa','p2-smart','p2-tablet','clean-30']:
        f=D/d/'tail.jpg'
        if not f.exists():continue
        data=match(D/'p1-720/tail.jpg',f)
        result.append(dict(run=d,**data))
        print(d,*data.values())
    with (D.parent/'image-check.csv').open('w',encoding='utf-8-sig',newline='') as v:
        writer=csv.DictWriter(v,['run','n','sx','sy','median_px','w','h'])
        writer.writeheader();writer.writerows(result)
