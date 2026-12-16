"""Freeze the R32 lift without sending raw game files to the build machine."""
from pathlib import Path
import hashlib, json, os, shutil, tarfile, re
ROOT=Path(__file__).resolve().parents[2]
DEST=ROOT/'work/build/ios-r1'
GEN=ROOT/'generated'
SRC=ROOT/'ext/android-win32-d3d9-host'
IOS=ROOT/'work/ios'
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
def write(f,s):
    f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(s.encode('utf-8'))
def replace(s,a,b,n=1):
    assert s.count(a)==n,(a,s.count(a),n)
    return s.replace(a,b)
def archive(path,out):
    with tarfile.open(out,'w:gz',compresslevel=3) as t:
        for f in sorted(path.rglob('*')):
            if f.is_file():
                assert f.suffix.lower() not in ('.exe','.dll','.dat','.vp6','.asi','.p12','.mobileprovision','.key')
                t.add(f,arcname=f.relative_to(path).as_posix(),recursive=False)
    print(out.name,out.stat().st_size,sha(out),flush=True)
def main():
    report=json.loads((GEN/'deadspace2/report.json').read_text(encoding='utf-8'))
    assert report['status']=='GENERATED' and len(report['sources'])==805
    assert report['original_sha256']=='75e7ee56e867463126a2433e0386926a921dba96498fd439db989b8b8edc4721'
    assert sha(GEN/'input/deadspace2.exe')==report['image_sha256']
    p=DEST/'aot-src'
    h=(SRC/'runtime/recomp_types.h').read_text(encoding='utf-8')
    h=replace(h,'#define VOID_GUEST_BASE 0x2000000000ull','#define VOID_GUEST_BASE ((uintptr_t)g_mem_base)')
    a=h.index('VOID_HIDDEN recomp_cpu_t *recomp_cpu_create(void);')
    b=h.index('#define g_eax',a)
    h=h[:a]+'''/* Mach-O thread-local storage, initialized by the loader for each thread. */
extern VOID_HIDDEN __thread recomp_cpu_t ds2_cpu;
static inline __attribute__((always_inline)) recomp_cpu_t *recomp_cpu(void) { return &ds2_cpu; }
'''+h[b:]
    h=replace(h,'__asm__ volatile("mrs %0, cntvct_el0" : "=r"(ticks));','ticks = mach_absolute_time();')
    h=replace(h,'#include <stdint.h>','#include <stdint.h>\n#include <mach/mach_time.h>')
    write(p/'runtime/recomp_types.h',h)
    shutil.copyfile(SRC/'runtime/mojoshader_version.h',p/'runtime/mojoshader_version.h')
    for path in ['modules.inc','dispatch.c','deadspace2/functions.h','deadspace2/extra_functions.h']:
        write(p/'generated'/path,(GEN/path).read_text(encoding='utf-8'))
    src=(ROOT/'ext/android-port-build/tools/build_android.py').read_text(encoding='utf-8')
    # Share the existing splitter, but keep all code bodies. No new trap replacements.
    os.environ['PORT_NO_JUNK_STUBS']='1'
    helpers={'os':os,'re':re}
    exec(src[src.index('FUNCTION_START ='):src.index('# Paths below')],helpers)
    sources=['dispatch.c']
    for name in report['sources']:
        assert Path(name).name==name and name.endswith('.c')
        f=GEN/'deadspace2'/name
        text=f.read_text(encoding='utf-8')
        if f.stat().st_size>1<<20:
            text,count,stubs=helpers['optnone_giants'](text,12000)
            assert stubs==0
            if count:
                text,giants=helpers['split_giants'](text)
                special='deadspace2/'+f.stem+'_giants.c'
                sources.append(special)
                write(p/'generated'/special,giants)
        write(p/'generated/deadspace2'/name,text)
        sources.append('deadspace2/'+name)
    write(p/'sources.json',json.dumps(sources))
    shutil.copyfile(IOS/'compile_aot.py',p/'compile_aot.py')
    print('AOT units',len(sources))
    archive(p,DEST/'aot.tar.gz')
if __name__=='__main__': main()
