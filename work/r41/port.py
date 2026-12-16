"""Keep both original candidates and the Android object cache untouched."""
from settings import *
import sys,re,os,zipfile,plistlib,tarfile
sys.path.insert(0,str(ROOT/'work/tools'))
sys.path.insert(0,str(ROOT/'work/ios'))
import ds2_variant as v,build_r33,prepare_host,prepare_aot
G,H=v.G,v.H
def code():
    files,extra=build_r33.make('native-aa3')
    extra.update({'r34_profile.inc':(HERE/'profile.inc').read_bytes(),'r34_schema.h':header().encode()})
    f=H/'files.c'
    s=files[f]
    a='#include "host.h"'
    s=v.change(s,a,a+'\n#include "r34_profile.inc"')
    s=v.change(s,'    int listed = slash && cacheable(parent);','''    int prof=r34_is_profile(data_root,host);
    int listed = !prof && slash && cacheable(parent);''')
    a='    int existed = 0, created = 0, fd = -1;\n    if (oflags & O_CREAT) {'
    s=v.change(s,a,'''    int existed = 0, created = 0, fd = -1;
    if(prof) {
        fd=r34_profile_fd(data_root,(oflags&O_TRUNC)!=0);
        existed=1;
        flags&=~FILE_FLAG_DELETE_ON_CLOSE_;
    } else if (oflags & O_CREAT) {''')
    files[f]=s
    f=H/'d3d9_gl.c'
    s=files[f]
    s=v.change(s,'unsigned ds2_edge_mask(unsigned option,unsigned original) {','''extern unsigned r34_fxaa_enabled(void);
unsigned ds2_edge_mask(unsigned option,unsigned original) {
    option=r34_fxaa_enabled();''')
    files[f]=s
    f=H/'android_main.c'
    s=files[f]
    a=s.index('static ds2_display_plan ds2_selected;')
    b=s.index('\n}',s.index('unsigned ds2_game_dimension(',a))+2
    s=s[:a]+'''#include "r34_schema.h"
extern int r34_apply(const int *,int);
extern int r34_get(int);
extern int r34_start(int,int);
extern unsigned ds2_game_dimension(unsigned,int);
JNIEXPORT jboolean JNICALL PORT_JNI(GameActivity,nativeSettings)(JNIEnv *env,jobject self,jintArray array){
    (void)self;
    if(!array || (*env)->GetArrayLength(env,array)!=R34_N)return JNI_FALSE;
    jint values[R34_N];(*env)->GetIntArrayRegion(env,array,0,R34_N,values);
    if((*env)->ExceptionCheck(env)||!r34_apply(values,R34_N))return JNI_FALSE;
    selected_fps=r34_get(R34_fps);
    return JNI_TRUE;
}'''+s[b:]
    a=s.index('    if (sw>=sh && sh>=480 && sw<=16384)')
    b=s.index('    char render_size[16];',a)
    s=s[:a]+s[b:]
    a='    if (turnip) {\n        char debug_file[1100];'
    s=v.change(s,a,'''    /* Launcher choice wins over diagnostic environment values. */
    if(!r34_start(sw,sh))return EINVAL;
'''+a)
    s=v.change(s,'skip_intro() ? " -nostartupmovies" : ""','r34_get(R34_skip) ? " -nostartupmovies" : ""')
    files[f]=s
    f=G/'functions_0619.c'
    a='    _st[0] *= (double)*(float*)ADDR(0x1B95CD4); /* 0x013CB235: fmul dword ptr [0x1b95cd4] */'
    files[f]=v.change(f.read_text(),a,'''    extern double r34_interval(double,double);
    _st[0] = r34_interval(_st[0],(double)*(float*)ADDR(0x1B95CD4));''')
    # The engine passes the quality record by value (11 booleans + padding + two integers).
    for unit in ('0020','0088'):
        f=G/('functions_'+unit+'.c')
        a='L_0044E080:\n'
        files[f]=v.change(f.read_text(),a,a+'''    { extern void r34_lock_quality(unsigned char *);
      r34_lock_quality((unsigned char *)GPTR(esp+4)); }
''')
    # Keep the renderer, audio and input settings owned by the launcher even when
    # a guest tries to change the in-memory settings map. Other keys pass through.
    for unit in ('0000','0007','0037','0086'):
        f=G/('functions_'+unit+'.c')
        s=f.read_text()
        for addr in ('004486B0','00448760','00448800'):
            a='L_'+addr+':\n'
            if a not in s: continue
            s=v.change(s,a,a+'''    { extern uint32_t r34_locked(const char *,uint32_t);
      if(SMEM32(esp+4)) SMEM32(esp+8)=r34_locked((const char *)GPTR(SMEM32(esp+4)),SMEM32(esp+8)); }
''')
        assert 'r34_locked' in s
        files[f]=s
    from shaders import shaders
    extra['scale.inc']=(HERE/'scale.inc').read_bytes()
    extra['r36_post.inc']=(HERE/'post.inc').read_bytes()
    extra['r36_smaa.inc']=shaders()
    f=H/'d3d9_gl.c'
    s=files[f]
    a='static void gl_device_destroy(void)\n{'
    s=v.change(s,a,'#include "r36_post.inc"\n'+a+'\n    r36_free();')
    a='        glBlitFramebuffer(0, 0, (GLint)bb->width, (GLint)bb->height, dx, dy + dh, dx + dw, dy, GL_COLOR_BUFFER_BIT, exact?GL_NEAREST:GL_LINEAR);'
    s=v.change(s,a,'        if(!r36_present(bb,dx,dy,dw,dh))\n    '+a)
    files[f]=s
    import integrate
    integrate.native(files,H)
    import mobile
    mobile.install(files,extra,G,H)
    return files,extra

def save(path,text):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(text.encode('utf8') if isinstance(text,str) else text)
def android_native(label):
    from concurrent.futures import ThreadPoolExecutor
    files,extras=code()
    d=BUILD/label/'native'
    d.mkdir(parents=True,exist_ok=True)
    assert v.sha(v.APK)=='0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
    rsp=(v.B/'link.rsp').read_text()
    objects=[Path(x.strip('"')) for x in rsp.splitlines()]
    assert len(objects)==v.META['sources']==867
    for o in objects: assert v.sha(o)==json.loads(o.with_suffix('.json').read_text())['object']
    v.OUT=d
    for k,t in extras.items():save(d/k,t)
    with ThreadPoolExecutor(4) as ex:
        for orig,obj in ex.map(v.compile_obj,files.items()):rsp=v.change(rsp,orig.as_posix(),obj.as_posix())
    save(d/'link.rsp',rsp)
    lib=d/'libds2.so'
    v.run(v.CC,'--target=aarch64-linux-android29','-Wl,-z,max-page-size=16384','-shared','-Wl,-z,defs','@'+str(d/'link.rsp'),'-o',lib,'-lm','-ldl','-llog','-landroid','-lEGL','-lGLESv3','-laaudio','-lz')
    binary=lib.read_bytes()
    assert b'[launch34]' in binary and b'GameActivity_nativeSettings' in binary
    assert all(x not in binary for x in [b'DS2_PROBE_',b'r33aa.go',b'[perf32]',b'r32bench.go'])
    save(d/'native.json',json.dumps(dict(lib=v.sha(binary),objects=len(objects),sources={x.name:v.sha(d/x.name)for x in files}),indent=2))
    print('ANDROID NATIVE',len(binary),v.sha(binary))

