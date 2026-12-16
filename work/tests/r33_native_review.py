"""Reproduce the R33 Android native resolution and same-draw checks on the local evidence."""
from pathlib import Path
import csv,json,hashlib,re,struct,zipfile,sys,zlib
import numpy as np
R=Path(__file__).resolve().parents[2]
A=R/'evidence/r33-native'
D=A/'device'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(f):return f.read_text(encoding='utf8',errors='replace') if f.is_file() else ''
def dump(name,d):
    (A/name).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def check():
    orig=R/'deliverables/DS2Game-arm64-0.2.12-internal.apk'
    c=json.loads(read(A/'candidate.json'))
    out=R/'deliverables'/c['apk']
    trial=R/'work/build/r33/smart-final/native/DS2-R32-native.apk'
    assert sha(out.read_bytes())==c['sha256'] and sha(trial.read_bytes())==c['same_code_as']
    def entries(f):
        with zipfile.ZipFile(f)as z:
            assert z.testzip() is None
            return {n:sha(z.read(n)) for n in z.namelist() if not n.startswith('META-INF/')}
    released,verified,base=map(entries,[out,trial,orig])
    assert released==c['entries'] and released.keys()==base.keys()==verified.keys()
    assert [k for k in verified if verified[k]!=released[k]]==['AndroidManifest.xml']
    assert [k for k in verified if verified[k]!=base[k]]==['lib/arm64-v8a/libds2.so']
    rows=[]
    for name,q in [('smart',R/'evidence/r32-near/device/clean-30'),('native',D/'main-02')]:
        log=read(q/'ds2.log')
        w=read(q/'window.log')
        a=re.search(r'CreateDevice .*?backbuffer=(\d+)x(\d+) .*?ms=(\d+) .*?refresh=(\d+)',log)
        assert a
        x,y,ms,hz=map(int,a.groups())
        boot=re.search(r'\[gl\] frame limit (\d+)',log)
        assert ms==0 and hz==60 and 'NOOVERWRITE invalidate-range=0' in log
        assert 'ds_slot_02.deadspace2saved) -> ' in log and 'Addons' in log
        if name=='native':
            assert (x,y)==(2376,1080)
            assert '[display] blit src=2376x1080 egl=2376x1080 dst=2376x1080 offset=0,0 exact=1' in log
            assert not re.search(r'\[display\] blit.*exact=0',log)
            assert struct.unpack('>II',(q/'tail.png').read_bytes()[16:24])==(x,y)
            assert len(re.findall('CreateTexture 2376x1080 levels 1 usage 1',log))>=2
            assert c['same_code_as'] in read(D/'install-log/timeline.txt') or c['same_code_as'] in read(q/'checks.txt')
        assert not re.search(r'\[hitch\]|GL error |Fatal signal|FATAL EXCEPTION',w)
        frames=[(t,int(n),float(fps),float(draws)) for t,n,fps,draws in re.findall(r'(\d\d:\d\d:\d\d\.\d+).*?\[gl\] frame (\d+): ([.\d]+) fps.*? ([\d.]+) draws',w)]
        rt=[tuple(map(float,m))for m in re.findall(r'\[rt\] frame (\d+): render thread [\d.]+ ms busy, ([\d.]+) ms cpu per frame; game waits per frame ([\d.]+) ms',w)]
        sec=lambda s:sum(float(v)*n for n,v in zip((3600,60,1),s.split(':')))
        assert len(rt)==len(frames)>=3 and [r[0]for r in rt]==[f[1]for f in frames]
        delta=frames[-1][1]-frames[0][1]
        elapsed=sec(frames[-1][0])-sec(frames[0][0])
        avg=lambda v:round(sum((rt[i][0]-rt[i-1][0])*z for i,z in enumerate(v) if i)/delta,3)
        rows.append(dict(name=name,backbuffer=f'{x}x{y}',surface='2376x1080',pixels=x*y,msaa=ms,
             host_fps_limit=int(boot[1]),sec=round(elapsed,3),intervals=delta,fps=round(delta/elapsed,3),
             render_cpu_ms=avg([t[1]for t in rt]),wait_ms=avg([t[2]for t in rt]),draws=avg([f[3] for f in frames])))
    dump('native.json',rows)
    print(rows)
    return rows

def png(rgb):
    h,w,d=rgb.shape
    assert d==3 and rgb.dtype==np.uint8
    def chunk(k,b):return struct.pack('>I',len(b))+k+b+struct.pack('>I',zlib.crc32(k+b))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(b'\0'+r.tobytes() for r in rgb),6))+chunk(b'IEND',b'')
def aa():
    q=D/'aa'
    log=read(q/'ds2.log') or read(q/'logcat.txt')
    f=R/'work/build/r33/verify/aa1/phone/r33aa.rgb'
    data=f.read_bytes()
    assert len(data)==640*360*3*5
    assert sha(data)=='21e2e2723a361906d53f239003487c4210d78c3a177c812439832c9456a01200'
    tag=re.search(r'\[aa33\] frame=(\d+) input=(\d+x\d+) fmt=(\d+) out=(\d+x\d+) fmt=(\d+) forced=(\d+)',log)
    assert tag and tag[2]==tag[4]=='2376x1080',tag
    mask=int(re.search(r'wrote=3456000 mask=([0-9A-F]+)',log)[1],16)
    assert mask==31 and '[aa33] armed native-bit=0' in log and int(tag[6])==1
    pix=np.frombuffer(data,dtype=np.uint8).reshape(5,360,640,3)
    names=['color','stock','copy','fxaa','repeat']
    results=dict(frame=int(tag[1]),native_bit_before_test=int(tag[6])==0,format_in=tag[3],format_out=tag[5],
        mask=mask,sha256=sha(data),size=[640,360],pixels=640*360,checksums={},comparisons={})
    for n,img in zip(names,pix):
        results['checksums'][n]=sha(img.tobytes())
        if n in ('color','copy','stock','fxaa'):(A/(n+'.png')).write_bytes(png(img))
    p=pix.astype(np.int16)
    # A single texld through the game quad is not a perfect one-to-one control.
    # Compare to the directly read input and estimate the underlying sampling offset.
    r=p[0].astype('float32')
    box=(r[1:,1:]+r[:-1,1:]+r[1:,:-1]+r[:-1,:-1])/4
    error=np.abs(p[2,1:,1:]-box)
    results['copy_vs_input_2x2']={'pixels':int(error.shape[0]*error.shape[1]),
        'mae':round(float(error.mean()),6),'max':float(error.max())}
    results['edge_reference']='color'
    gray=p[0].astype('float32') @ np.array([.299,.587,.114],dtype='float32')
    hi=lo=gray
    for off in [-1,1]:
        for axis in [0,1]:
            moved=np.roll(gray,off,axis)
            hi=np.maximum(hi,moved);lo=np.minimum(lo,moved)
    valid=np.ones(gray.shape,bool)
    valid[[0,-1],:]=False;valid[:,[0,-1]]=False
    edge=(hi-lo>=24)&valid;flat=(hi-lo<=3)&valid
    results.update(edge_count=int(edge.sum()),flat_count=int(flat.sum()))
    for i,j in [(1,4),(2,0),(2,1),(2,3),(1,3),(0,1),(0,3)]:
        if j==0 and not (mask&1):continue
        d=np.abs(p[i]-p[j]);v=d.max(-1)
        res=dict(changed=int((v>0).sum()),delta_ge_3=int((v>=3).sum()),delta_ge_8=int((v>=8).sum()),
            mean_abs=round(float(d.mean()),5),maximum=int(v.max()),
            edge_mae=round(float(d[edge].mean()),5),flat_mae=round(float(d[flat].mean()),5),
            edge_ge_3_pct=round(float((v[edge]>=3).mean()*100),3),flat_ge_3_pct=round(float((v[flat]>=3).mean()*100),3))
        name=names[i]+'_'+names[j];results['comparisons'][name]=res
        print(name,res['changed'],res['delta_ge_3'],res['edge_mae'],res['flat_mae'])
    assert results['comparisons']['stock_repeat']['changed']==0
    assert results['comparisons']['copy_stock']['changed']==0 and error.max()<=1
    assert results['comparisons']['color_fxaa']['edge_ge_3_pct']>results['comparisons']['color_fxaa']['flat_ge_3_pct']
    dump('same-frame.json',results)
    return results
if __name__=='__main__':
    if len(sys.argv)==1 or 'check' in sys.argv:check()
    if len(sys.argv)==1 or 'aa' in sys.argv:aa()
