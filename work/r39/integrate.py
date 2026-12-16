"""Window preferences stay in Java. The immutable launch snapshot controls virtual D3D and EGL."""
from pathlib import Path

def once(src,a,b):
    assert src.count(a)==1,(a[:80],src.count(a))
    return src.replace(a,b)
def activity(s):
    s=once(s,'    private SurfaceView surfaceView;', '    private SurfaceView surfaceView;\n    private RefreshMatch refreshMatch;')
    s=once(s,'boolean nativeSettings(int[] values);','boolean nativeSettings(int[] values, int guestHz);')
    s=once(s,'        if(!nativeSettings(config.snapshot())){','''        refreshMatch=new RefreshMatch(this,config.value("fps"),config.value("autoRefresh")==1,config.value("vsync")==1);
        if(!nativeSettings(config.snapshot(refreshMatch.plan.cap),refreshMatch.plan.guestHz)){''')
    assert s.count('        nativeSurface(holder.getSurface());')==2
    s=s.replace('        nativeSurface(holder.getSurface());','        refreshMatch.attach(holder.getSurface());\n        nativeSurface(holder.getSurface());')
    s=once(s,'    public void surfaceDestroyed(SurfaceHolder holder) {','    public void surfaceDestroyed(SurfaceHolder holder) {\n        if(refreshMatch!=null)refreshMatch.detach();')
    s=once(s,'        super.onResume();','        super.onResume();\n        if(refreshMatch!=null)refreshMatch.resume();')
    s=once(s,'        super.onPause();','        if(refreshMatch!=null)refreshMatch.pause();\n        super.onPause();')
    s=once(s,'        guard.close();','        if(refreshMatch!=null)refreshMatch.pause();\n        guard.close();')
    return s

def native(files,H):
    f=H/'android_main.c'
    s=files[f]
    # Do not reassert a stale default 30/60 hint on surfaceChanged after onResume().
    i=s.index('    if (next) {',s.index('PORT_JNI(GameActivity, nativeSurface)'))
    j=s.index('    pthread_mutex_lock(&window_lock);',i)
    assert 'ANativeWindow_setFrameRate' in s[i:j] and s[i:j].count('if (')==2
    s=s[:i]+'    /* R38 Surface hints are owned by RefreshMatch. */\n'+s[j:]
    i=s.index('    pthread_mutex_lock(&window_lock);',s.index('PORT_JNI(GameActivity, nativeConfigure)'))
    j=s.index('    pthread_mutex_unlock(&window_lock);',i)+len('    pthread_mutex_unlock(&window_lock);\n')
    assert 'ANativeWindow_setFrameRate' in s[i:j]
    s=s[:i]+s[j:]
    s=once(s,'nativeSettings)(JNIEnv *env,jobject self,jintArray array){','nativeSettings)(JNIEnv *env,jobject self,jintArray array,jint guestHz){')
    s=once(s,'    selected_fps=r34_get(R34_fps);','''    extern int r38_set_adapter(int);
    if(!r38_set_adapter(guestHz))return JNI_FALSE;
    selected_fps=r34_get(R34_fps);''')
    files[f]=s
    f=H/'d3d9_device.c'
    files[f]=once(files[f],'static uint32_t adapter_refresh_rate(void) { return 60; }',
                   'extern unsigned r38_adapter_hz(void);\nstatic uint32_t adapter_refresh_rate(void) { return r38_adapter_hz(); }')
    f=H/'d3d9_gl.c'
    s=files[f]
    s=once(s,'static int egl_swap_interval = 1;', 'extern int r38_vsync(void);\nstatic int egl_swap_interval = 1;')
    s=once(s,'    const char *limit = getenv("VOID_FPS_LIMIT");','    egl_swap_interval=r38_vsync();\n    const char *limit = getenv("VOID_FPS_LIMIT");')
    s=once(s,'    int swap = interval == 0x80000000u ? 0 : 1;', '''    int swap=r38_vsync();
    void_log("[r38] present D3D=%08x launcherSwap=%d",interval,swap);''')
    i=s.index('    egl_swap_interval = *(const int *)args;')
    j=s.index('    void_log("[gl] frame limit',i)
    s=s[:i]+'''    int requested=*(const int *)args;
    egl_swap_interval=requested;
    if(window_mode && egl_surface!=EGL_NO_SURFACE){
        EGLint lo=0,hi=1;
        int known=eglGetConfigAttrib(egl_display,egl_config,EGL_MIN_SWAP_INTERVAL,&lo)
            && eglGetConfigAttrib(egl_display,egl_config,EGL_MAX_SWAP_INTERVAL,&hi);
        if(known && lo<=hi){
            if(egl_swap_interval<lo)egl_swap_interval=lo;
            if(egl_swap_interval>hi)egl_swap_interval=hi;
        }
        EGLBoolean accepted=eglSwapInterval(egl_display,egl_swap_interval);
        if(!accepted){
            void_log("[r38] EGL swap %d rejected %04x, retry 1",egl_swap_interval,eglGetError());
            egl_swap_interval=1;
            accepted=eglSwapInterval(egl_display,egl_swap_interval);
        }
        void_log("[r38] EGL requested=%d allowed=%d..%d known=%d applied=%d accepted=%d",
            requested,lo,hi,known,egl_swap_interval,accepted==EGL_TRUE);
    }
'''+s[j:]
    files[f]=s
