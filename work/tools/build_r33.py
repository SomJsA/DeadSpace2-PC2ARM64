"""Reproducible R33 isolated build. Reads the verified R32 APK and object cache, writes neither.
Run 'python -B work/tools/build_r33.py prepare wide' then '... publish wide' after checking the payload.
For exact drawable pixels, pass native instead of wide. Use native-aa3 for the local Marker FXAA variant.
The native-aa trial exercises only the first check and must not be published.
The bring-up APK keeps R32's manifest for same-version rollback. Only publish updates the version."""
from pathlib import Path
import sys, json, re, zipfile, shutil
import ds2_variant as v

R,H,G=v.R,v.H,v.G
root=R/'work/build/r33/smart-final'
def version_name(policy):
    if policy=='native-aa':raise ValueError('Incomplete material state in AA2. Use native-aa3.')
    if policy=='native-aa3':return '0.2.13-native-fxaa-internal'
    return '0.2.13-native-internal' if policy=='native' else '0.2.13-internal'

def make(policy):
    wide,narrow={'wide':(1,0),'both':(1,1),'safe':(0,0),'tablet':(0,1),'native':(1,1),'native-aa':(1,1),'native-aa3':(1,1)}[policy]
    files={}
    extras={'ds2_smart_display.h':(R/'work/core/ds2_smart_display.h').read_bytes()}
    # The Java width/height arguments may be clamped to 1280x720. Use the real drawable for selection.
    f=H/'android_main.c'
    t=v.change(f.read_text(),'#include "input.h"','#include "input.h"\n#include "ds2_smart_display.h"')
    t=v.change(t,'static int selected_fps = 60;','''static int selected_fps = 60;
static ds2_display_plan ds2_selected;
unsigned ds2_game_dimension(unsigned fallback, int vertical) {
    int n=vertical?ds2_selected.h:ds2_selected.w;
    return n>0?(unsigned)n:fallback;
}''')
    a='    char render_size[16];'
    t=v.change(t,a,'''    int sw=render_width,sh=render_height;
    pthread_mutex_lock(&window_lock);
    if(window){sw=ANativeWindow_getWidth(window);sh=ANativeWindow_getHeight(window);}
    pthread_mutex_unlock(&window_lock);
    ds2_selected=ds2_display(sw,sh,720,'''+str(wide)+','+str(narrow)+''');
    render_width=ds2_selected.w;
    render_height=ds2_selected.h;
    void_log("[display] source=%dx%d smart=%dx%d",sw,sh,render_width,render_height);
'''+a)
    if policy in ('native','native-aa','native-aa3'):
        # This separate opt-in build passes the exact Android drawable dimensions to both
        # the enumerated virtual display and the game settings. Retain the original plan
        # only for missing or transiently invalid surfaces (e.g. during rotation).
        t=v.change(t,'    ds2_selected=ds2_display(sw,sh,720,1,1);','''    if (sw>=sh && sh>=480 && sw<=16384)
        ds2_selected=(ds2_display_plan){sw,sh,0,0,sw,sh};
    else
        ds2_selected=ds2_display(sw,sh,720,1,1);''')
        t=v.change(t,'[display] source=%dx%d smart=%dx%d','[display] source=%dx%d native-target=%dx%d')
    files[f]=t
    # The embedded Window.Width/Height lookups are also present in alias entries emitted by the lifter.
    for unit,num in [('0034',1),('0076',3)]:
        f=G/f'functions_{unit}.c'
        t=v.change(f.read_text(),'#include "functions.h"','#include "functions.h"\nextern unsigned ds2_game_dimension(unsigned,int);')
        for i,k in enumerate(['CB9','CCE']):
            a=f'/* 0x00434{k}: call 0x406037 */\n    RECOMP_FLAGS_IN();'
            t=v.change(t,a,a+f'\n    eax=ds2_game_dimension(eax,{i});',num)
        files[f]=t
    # Only touch NOOVERWRITE on Adreno. The application already promises that no queued draw
    # reads these bytes. No "discard this range" hint is needed. Keep synchronization elsewhere.
    f=H/'d3d9_resource.c'
    a='''        void *dst = glMapBufferRange(target, b->dirty_lo, length,
            GL_MAP_WRITE_BIT | GL_MAP_UNSYNCHRONIZED_BIT | GL_MAP_INVALIDATE_RANGE_BIT);'''
    files[f]=v.change(f.read_text(),a,'''        /* Adreno 740 can spend over 100 ms/frame preserving the rest of the
           allocation when invalidating many tiny subranges. Keep the map unsynchronized. */
        static _Thread_local int invalidate = -1;
        if (invalidate < 0) {
            const char *renderer = (const char *)glGetString(GL_RENDERER);
            invalidate = !renderer || !strstr(renderer, "Adreno");
            void_log("[display] NOOVERWRITE invalidate-range=%d", invalidate);
        }
        GLbitfield flags = GL_MAP_WRITE_BIT | GL_MAP_UNSYNCHRONIZED_BIT;
        if (invalidate) flags |= GL_MAP_INVALIDATE_RANGE_BIT;
        void *dst = glMapBufferRange(target, b->dirty_lo, length, flags);''')
    # The DS2 hardware check enumerates modes before GLES pacing starts. The presentation
    # limit does not describe a display. I1 already separates these two settings.
    f=H/'d3d9_device.c'
    t=f.read_text()
    i=t.index('static uint32_t adapter_refresh_rate(void)')
    j=t.index('static int adapter_display_size(',i)
    assert 'getenv("VOID_FPS_LIMIT")' in t[i:j]
    files[f]=t[:i]+'''static uint32_t adapter_refresh_rate(void) { return 60; }

'''+t[j:]
    if policy in ('native','native-aa','native-aa3'):
        f=H/'d3d9_gl.c'
        t=f.read_text()
        # Default backbuffer is vertically inverted on this backend. Preserve that flip.
        # Do not resample when pixel grids match. If EGL has resized, keep the host fit.
        line='        glBlitFramebuffer(0, 0, (GLint)bb->width, (GLint)bb->height, dx, dy + dh, dx + dw, dy, GL_COLOR_BUFFER_BIT, GL_LINEAR);'
        files[f]=v.change(t,line,'''        int exact=(sw==(int)bb->width && sh==(int)bb->height && dw==sw && dh==sh && !dx && !dy);
        static int prev_sw,prev_sh,prev_bw,prev_bh;
        if (sw!=prev_sw || sh!=prev_sh || (int)bb->width!=prev_bw || (int)bb->height!=prev_bh) {
            void_log("[display] blit src=%ux%u egl=%dx%d dst=%dx%d offset=%d,%d exact=%d",
                bb->width,bb->height,sw,sh,dw,dh,dx,dy,exact);
            prev_sw=sw; prev_sh=sh; prev_bw=bb->width; prev_bh=bb->height;
        }
        glBlitFramebuffer(0, 0, (GLint)bb->width, (GLint)bb->height, dx, dy + dh, dx + dw, dy, GL_COLOR_BUFFER_BIT, exact?GL_NEAREST:GL_LINEAR);''')
    if policy in ('native-aa','native-aa3'):
        import r33_fxaa
        r33_fxaa.apply(files,extras,draw_state=policy=="native-aa3")
    return files,extras
def prepare(policy):
    files,extras=make(policy)
    for line in (v.B/'link.rsp').read_text().splitlines():
        o=Path(line.strip('"'))
        assert v.sha(o)==json.loads(o.with_suffix('.json').read_text())['object'],o
    info=v.build(files,policy,extras,root)
    out=root/policy
    assert (out/'libds2.so').stat().st_size>130000000
    data=(out/'libds2.so').read_bytes()
    assert all(x not in data for x in [b'[perf32]',b'DS2_PROBE_',b'r32bench.go',b'[probe] cycle',b'[pace] call='])
    assert b'[display] NOOVERWRITE' in data and b'[display] source=' in data
    (out/'sources.json').write_text(json.dumps({str(k.relative_to(R)):v.sha(k) for k in files},indent=2))
def publish(policy):
    VERSION=version_name(policy)
    NAME='DS2Game-arm64-'+VERSION+'.apk'
    out=root/policy
    meta=json.loads((out/'manifest.json').read_text())
    check=Path(meta['apk'])
    assert v.sha(check)==meta['sha256'] and v.sha(out/'libds2.so')==meta['lib']
    files,extras=make(policy)
    assert all((out/f.name).read_text(encoding='utf8')==s for f,s in files.items())
    assert all((out/n).read_bytes()==s for n,s in extras.items())
    apk=out/NAME
    final=R/'deliverables'/NAME
    assert not final.exists() and not apk.exists()
    xml=out/'AndroidManifest.xml'
    xml.write_text((R/'work/android/AndroidManifest.xml.in').read_text(encoding='utf8').replace('@DEBUGGABLE@',' android:debuggable="true"'),encoding='utf8')
    aapt=v.BT/'aapt2.exe'
    resources=out/'resources.apk'
    v.run(aapt,'link','-o',resources,'-I',v.SDK/'platforms/android-35/android.jar','--manifest',xml,
          '-A',R/'work/android/assets','--min-sdk-version','29','--target-sdk-version','35','--version-code','15','--version-name',VERSION)
    with zipfile.ZipFile(resources) as res,zipfile.ZipFile(v.APK) as src:
        assert all(res.read(n)==src.read(n) for n in res.namelist() if n!='AndroidManifest.xml')
        v.package(out,apk,res.read('AndroidManifest.xml'))
    with zipfile.ZipFile(check) as a,zipfile.ZipFile(apk) as z:
        def entries(x):return {n:v.sha(x.read(n))for n in x.namelist() if not n.startswith('META-INF/')}
        u,w=entries(a),entries(z)
        assert z.testzip() is None and u.keys()==w.keys() and [k for k in u if u[k]!=w[k]]==['AndroidManifest.xml']
    cert=v.verify(apk)
    assert cert==meta['signer']
    badge=v.run(aapt,'dump','badging',apk)
    assert "name='io.github.ds2port'" in badge and "versionCode='15'" in badge and f"versionName='{VERSION}'" in badge
    assert "native-code: 'arm64-v8a'" in badge
    dest=R/('evidence/r33-native' if policy=='native' else 'evidence/r32-near')
    if policy=='native-aa3':dest=R/'evidence/r33-native/aa-fixed'
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'candidate-badging.txt').write_text(badge,encoding='utf8')
    d=dict(apk=NAME,version=VERSION,versionCode=15,display=policy,sha256=v.sha(apk),bytes=apk.stat().st_size,
           signer=cert,base_apk=meta['baseline'],payload_sha256=meta['lib'],same_code_as=meta['sha256'],entries=w)
    shutil.copyfile(apk,final)
    assert v.sha(final)==d['sha256']
    (dest/'candidate.json').write_text(json.dumps(d,indent=2))
    print(NAME,d['sha256'],d['bytes'])
if __name__=='__main__':
    {'prepare':prepare,'publish':publish}[sys.argv[1]](sys.argv[2])
