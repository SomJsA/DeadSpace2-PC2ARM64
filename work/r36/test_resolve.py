"""Check the footprint of the Android 4-tap resolve against exact box integrals."""
import numpy as np
def axis(src,dst):
    k=np.arange(dst,dtype='f8')
    step=src/dst
    left=k*step
    # The shader uses highp float and normalized texture coordinates.
    ratio=np.float32(src/dst)
    span=ratio*np.float32(.5)
    approx=np.zeros((dst,5))
    exact=np.zeros_like(approx)
    origin=np.floor(left).astype(int)-1
    rows=np.arange(dst)
    for start in (k.astype('f')*ratio,k.astype('f')*ratio+span):
        pos=np.floor(start)+np.float32(.5)+np.clip((start-np.floor(start)+span-1)/span,0,1)
        pos=(pos/np.float32(src))*np.float32(src)-.5
        tap=np.floor(pos).astype(int)
        frac=pos-tap
        for at,wt in ((tap,1-frac),(tap+1,frac)):
            approx[rows,np.clip(at,0,src-1)-origin]+=.5*wt
    for i in range(5):
        exact[:,i]=np.clip(np.minimum(origin+i+1,left+step)-np.maximum(left,origin+i),0,1)/step
    assert np.allclose(approx.sum(1),1)
    error=abs(exact-approx).sum(1).max()
    assert error<0.002,(src,dst,error)
    return error
if __name__=='__main__':
    for factor in (1.25,1.5,2):
        e=max(axis(round(d*factor/2)*2,d) for d in (2376,1080,720,1584,1440,900,1920,2560,1335,751,1980,1188))
        print('PASS scale',factor,'max absolute weight error sum per axis',round(e,7))
