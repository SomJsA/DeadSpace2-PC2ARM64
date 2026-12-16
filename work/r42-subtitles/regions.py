"""Position of the cutscene control from the packaged TouchPad source at 2376 x 1080."""
from measure import *
W,H=SIZE
U=min(H/8.2,W/15)
CX,CY=W-2.15*U,H-(2.15-1.09)*U
x0,x1=int(CX-U/2),int(CX+U/2)
y0,y1=int(CY-.485*U),int(CY+.485*U)
def mask_button(im):
    x=np.arange(x0,x1+1)+.5
    y=np.arange(y0,y1+1)[:,None]+.5
    r=.32*U
    dx=np.maximum(abs(x-CX)-U/2+r,0)
    dy=np.maximum(abs(y-CY)-.485*U+r,0)
    inside=dx*dx+dy*dy<(r-3)**2
    return inside & outline(im[y0:y1+1,x0:x1+1],139,34,5)
def measure_short(img):
    # The two characters and punctuation sit over an unlit region. Detect only
    # high-contrast, light neutral ink. Do not include the shadow or the desk.
    a,b,c,d=1015,885,1355,1003
    def measure_at(thr):
        bit=outline(img[b:d,a:c],thr,27,5)
        lines=text_runs(bit,0,c-a,0,d-b,2)
        assert len(lines)==1 and len(lines[0][2]) in (1,2,3),lines
        t,u,s=lines[0]
        return dict(top=b+t,bottom=b+u,left=a+s[0][0],right=a+s[-1][1],height=u-t+1,width=s[-1][1]-s[0][0]+1)
    box=measure_at(169)
    assert abs((box['top']+box['bottom'])/2-CY)<8,box
    box['height_crosscheck']=[measure_at(t)['height'] for t in [155,188]]
    return box
def audit(k):
    f=DEVICE/f'f{k}'
    im=readimg(f/'q100.png')
    info=measure_short(im)
    ref=cv2.dilate(mask_button(im).astype('uint8'),np.ones((3,3),'uint8'))!=0
    hits={}
    for path in sorted(f.glob('q*.png')):
        im=readimg(path)
        hits[path.stem]=int((mask_button(im)&~ref).sum())
    return dict(folder=f.name,short=info,a_button_extra_pixels=hits)
if __name__=='__main__':
    observations=[]
    for s in list(SCALES)+['175seq']:
        if not (DEVICE/f'f{s}/q100.png').exists():continue
        r=audit(s)
        observations.append(r)
        print(s,'ink',r['short']['height'],r['short']['width'],'other',r['short']['height_crosscheck'],r['a_button_extra_pixels'])
    if '--write' in sys.argv:
        touch=txt(ROOT/'work/build/r41/final/src/TouchPad.java')
        for needle in ('unit = Math.min(h/8.2f, w/15.0f)','float x=right-2.15f, y=bottom-2.15f','key(x,y+1.09f,1','0.97f*unit','.32f*unit'):
            assert needle in touch
        obj=dict(button_bounds=[CX-U/2,CY-.485*U,CX+U/2,CY+.485*U],radius=.32*U,tests=observations)
        (OUT/'ink.json').write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
