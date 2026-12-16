"""Run in the extracted AOT directory using the owner's local Xcode."""
import concurrent.futures, hashlib, json, os, pathlib, subprocess, sys, time
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
def sdk(*args): return subprocess.check_output(['xcrun','--sdk','iphoneos',*args],text=True).strip()
clang=sdk('-f','clang')
base=[clang,'-target','arm64-apple-ios15.0','-isysroot',sdk('--show-sdk-path'),'-O1','-std=gnu11','-fno-strict-aliasing','-fwrapv','-fvisibility=hidden','-ffp-contract=off','-fno-math-errno','-g0','-DRECOMP_X87_WINDOW','-DRECOMP_PLAIN_STACK','-DRECOMP_THREADED','-Iruntime','-Igenerated']
if __name__=='__main__':
    (Path('obj')).mkdir(exist_ok=True)
    sources=json.loads(Path('sources.json').read_text())
    hdr=hashlib.sha256(repr(base).encode()+sdk('clang','--version').encode())
    for h in sorted(Path('.').glob('runtime/*.h'))+sorted(Path('generated').rglob('*.h')): hdr.update(h.read_bytes())
    def build(name):
        f=Path('generated')/name
        tag=hashlib.sha256(hdr.digest()+f.read_bytes()).hexdigest()[:20]
        o=Path('obj')/(f.stem+'-'+tag+'.o')
        if not o.is_file():
            flags=['-w','-DRECOMP_GENERATED_CODE']
            if '_giants' in name: flags+=['-Dalways_inline=noinline']
            with o.with_suffix('.log').open('w') as out:
                p=subprocess.run(base+flags+['-c',str(f),'-o',str(o)+'.tmp'],stdout=out,stderr=out)
            if p.returncode:
                print('FAIL',name, o.with_suffix('.log').read_text()[:1800],flush=True)
                raise SystemExit(p.returncode)
            os.replace(str(o)+'.tmp',o)
        return str(o)
    start=time.time()
    order=sorted(sources,key=lambda n:-(Path('generated')/n).stat().st_size)
    print('probe',build('deadspace2/functions_0000.c'),flush=True)
    with concurrent.futures.ThreadPoolExecutor(int(os.environ.get('JOBS','5'))) as pool:
        futures=[pool.submit(build,x) for x in order]
        objects=[]
        try:
            for k,task in enumerate(concurrent.futures.as_completed(futures),1):
                objects.append(task.result())
                if k%40==0: print('compiled %s/%s in %.1fs'%(k,len(order),time.time()-start),flush=True)
        except BaseException:
            for job in futures: job.cancel()
            raise
    Path('objects.txt').write_text('\n'.join(sorted(objects))+'\n')
    print('AOT_READY',len(objects),sum(Path(o).stat().st_size for o in objects),flush=True)
