"""Generate a Darwin-only host tree. No changes to the Android source or AOT cache."""
from prepare_aot import ROOT,DEST,SRC,IOS,write,archive,replace,sha
from pathlib import Path
import re,shutil,sys
OUT=DEST/'host-src'
def cut(s,a,b,insert=''):
    start=s.index(a)
    return s[:start]+insert+s[s.index(b,start+len(a)):]
def edit(f,s):
    if f=='host.h':
        s=replace(s,'section("void_shims")','section("__DATA,__void_shims")')
    if f=='pe.c':
        s=replace(s,'extern const void_shim __start_void_shims[], __stop_void_shims[];', '''extern const void_shim __start_void_shims[] __asm("section$start$__DATA$__void_shims");
extern const void_shim __stop_void_shims[] __asm("section$end$__DATA$__void_shims");''')
    if f=='pe_builtin.c':
        # Keep the constant data adjacent. Mach-O's assembler uses a leading underscore.
        s=cut(s,'#define LINKED(symbol, file)','#define PE_TABLE_SYMBOLS',r'''__asm__(".section __TEXT,__ds2globals,regular,no_dead_strip\n"
        ".p2align 4\n.globl _void_image_0\n.private_extern _void_image_0\n_void_image_0:\n"
        ".incbin \"input/ds2-globals.bin\"\n"
        ".globl _void_image_0_end\n.private_extern _void_image_0_end\n_void_image_0_end:\n.text\n");

''')
    if f=='main.c':
        s=s[:s.index('#ifndef PORT_ANDROID_APP')]
        s=s.replace('_exit((int)code);','ios_finished((int)code);').replace('setvbuf(stderr, NULL, _IONBF, 0);','')
        s=s.replace('void_install_fault_handlers();','/* Leave signal handlers with the container. */')
    if f=='core.c':
        s=cut(s,'#ifdef RECOMP_CPU_SLOT','#ifndef RECOMP_CPU_SLOT','''VOID_HIDDEN __thread recomp_cpu_t ds2_cpu = {
 .r_fp_sp=RECOMP_X87_SLOTS/2, .r_fp_top=RECOMP_X87_SLOTS/2, .r_fpu_cw=0x027f,
 .r_fp_round_mask=~0ull, .r_fp_store_mask=~0ull, .r_mxcsr=0x1f80, .r_fpu_cmp=1
};
''')
        s=s.replace('g_mem_base = (ptrdiff_t)VOID_GUEST_BASE','g_mem_base = 0').replace('#include <ucontext.h>','')
        s=cut(s,'static void log_host_backtrace(','/* ---------------------------------------------------------------- CPUID')
        s=s.replace('_exit(70);','ios_finished(70);')
    if f=='memory.c':
        s=cut(s,'    void *want = (void *)(uintptr_t)VOID_GUEST_BASE;', '    /* Null guard:', '''    size_t span = VOID_GUEST_SPAN;
    void *want = mmap(NULL,span,PROT_NONE,MAP_PRIVATE|MAP_ANON,-1,0);
    if (want == MAP_FAILED) {
        span = 0x80000000ull;
        guest_user_top = GUEST_USER_TOP;
        want = mmap(NULL,span,PROT_NONE,MAP_PRIVATE|MAP_ANON,-1,0);
    }
    if (want == MAP_FAILED) { void_log("[ios] guest reservation failed: %s", strerror(errno)); return 0; }
    g_mem_base = (ptrdiff_t)want;
    void_log("[ios] guest window %zu MiB; no executable mapping",span>>20);
''')
        s=s.replace('want + VOID_GUEST_SPAN','want + span')
        # DONTNEED does not promise zero-filled recommit on Darwin.
        s=replace(s,'madvise(GPTR(run << 12), (size_t)(end - run) << 12, MADV_DONTNEED);',
                  'if (mmap(GPTR(run << 12), (size_t)(end - run) << 12, PROT_NONE, MAP_PRIVATE|MAP_ANON|MAP_FIXED, -1, 0) == MAP_FAILED) void_fatal("decommit failed");')
    if f=='input.c':
        s+='''\nvoid ios_swipe(float dx,float dy) {
    pthread_mutex_lock(&input_lock);
    if (tpad_active) ds2_swipe_add(&tpad_swipe,void_monotonic_ns(),dx,dy);
    pthread_mutex_unlock(&input_lock);
}\n'''
    if f=='threads.c':
        s=re.sub(r'\bmlock\b','machine_lock',s)
        s=s.replace('#include <sys/syscall.h>','').replace('#include <linux/futex.h>','')
        s=s.replace('syscall(SYS_futex, &hostlock, op | FUTEX_PRIVATE_FLAG, value, NULL, NULL, 0);','ios_wait_word(&hostlock, op, value);')
        s=s.replace('(int)syscall(SYS_futex, word, op | FUTEX_PRIVATE_FLAG, value, NULL, NULL, 0);','ios_wait_word(word, op, value);')
        s=cut(s,'/* Every guest thread waits while another holds the machine','static void *thread_main', '''static void pin_guest_thread_slow(lock_tls_t *lk) { (void)lk; }
void void_native_worker_affinity_begin(void) {}
void void_native_worker_affinity_end(void) {}
int void_native_worker_affinity_apply(void) { return 0; }

''')
        s=cut(s,'        /* And DXVK','        void_log_flush();')
        s=s.replace('pthread_kill(t->pt, SIGUSR2);','').replace('    void_install_stall_signal();','')
        s=replace(s,'if (lk->owned) return 0;\n    machine_acquire_tls(lk);','if (lk->owned) return 0;\n    ios_gate();\n    machine_acquire_tls(lk);')
    if f=='kernel32.c':
        s=s.replace('#include <sys/auxv.h>','')
        s=cut(s,'static inline uint64_t counter_read','uint64_t void_counter_frequency(void)', '''uint64_t void_counter_hz;
static void counter_calibrate(void) {
    mach_timebase_info_data_t info;
    mach_timebase_info(&info);
    __atomic_store_n(&void_counter_hz, 1000000000ull*info.denom/info.numer,__ATOMIC_RELEASE);
}
''')
        s=cut(s,'static inline uint64_t qpc_counter','static __attribute__((noinline, cold)) uint64_t qpc_start','static inline uint64_t qpc_counter(void) { return mach_absolute_time(); }\n')
        s=re.sub(r'    qpc_self_sync = .*','',s)
    if f=='files.c':
        s=re.sub(r'\bst_([acm])tim\b',r'st_\1timespec',s)
    if f=='network.c':
        s=s.replace('events |= POLLRDHUP','events |= POLLIN').replace('POLLRDHUP | POLLHUP','POLLHUP')
        s=s.replace(' | SOCK_CLOEXEC','').replace('accept4(fd, (struct sockaddr *)&in, &size, SOCK_CLOEXEC)','accept(fd, (struct sockaddr *)&in, &size)')
    if f=='postfx.c':
        s=cut(s,'JNIEXPORT jint','static uint32_t fxcall').replace('#include <jni.h>','')
    if f=='dsound.c':
        # The guest calls GetDeviceID(DefaultPlayback) before DirectSoundCreate.
        # Give the actual AudioQueue renderer one stable identity, never capture.
        s=replace(s,'static uint32_t ds_create(uint32_t outer, uint32_t out)', '''static const uint8_t defaultPlayback[16]={
    0x00,0x00,0xf0,0xde,0x6d,0x9c,0xed,0x47,0xaa,0xf1,0x4d,0xda,0x8f,0x2b,0x5c,0x03 };
static const uint8_t audioQueueDevice[16]={
    0xf5,0x95,0x73,0x67,0x92,0xa6,0x6e,0x55,0xb6,0x74,0x0c,0x25,0x64,0x1f,0x41,0xc6 };
static uint32_t ds_create(uint32_t outer, uint32_t out)''')
        s=cut(s,'    /* No concrete endpoint GUID','\n}\n\nstatic uint32_t ds_capture_enumerate','''    if (memcmp(GPTR(source),defaultPlayback,16) && memcmp(GPTR(source),audioQueueDevice,16))
        return 0x88780078u;
    memcpy(GPTR(destination),audioQueueDevice,16);
    static int logged;
    if (!__atomic_exchange_n(&logged,1,__ATOMIC_RELAXED))
        void_log("[dsound] default playback resolved to iOS AudioQueue");
    return DS_OK;''')
        s=replace(s,'ds_enum_string("Android DirectSound", wide)','ds_enum_string("iOS AudioQueue", wide)')
        s=replace(s,'    void_call_guest(callback, 4, args, 1);','''    if (void_call_guest(callback, 4, args, 1)) {
        uint32_t id=void_galloc(16);
        if (id) {
            memcpy(GPTR(id),audioQueueDevice,16);
            args[0]=id;
            void_call_guest(callback,4,args,1);
            void_gfree(id);
        }
    }''')
        s=s.replace('setpriority(PRIO_PROCESS, (id_t)gettid(), -16);','pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE,0);')
        s=s.replace('while (mixer_running) {','while (mixer_running) {\n        ios_gate();')
        s=re.sub(r'__attribute__\(\(weak\)\) (.*?void_audio_output.*?\)) \{.*?\}',r'extern \1;',s)
    if f=='d3d9_thread.c':
        s=s.replace('#include <sys/syscall.h>','')
        s=cut(s,'enum { RT_CORES_AUTO','static _Atomic int render_tid;', 'static void leave_game_cores(void) { pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE,0); }\n')
        s=s.replace('__builtin_thread_pointer()', '(void *)pthread_self()').replace('(int)syscall(SYS_gettid)','(int)pthread_mach_thread_np(pthread_self())').replace('pthread_setname_np(pthread_self(), ','pthread_setname_np(')
        s=s.replace('&& poll(idle);','&& ios_poll(poll,idle);').replace('if (poll) poll(0);','if (poll) ios_poll(poll,0);')
        s=replace(s,'else { r->fn((uint8_t *)r + sizeof *r); at += r->size; }','else { ios_render_begin(); r->fn((uint8_t *)r + sizeof *r); ios_render_end(); at += r->size; }')
    if f=='d3d9_device.c':
        # The guest enumerates refresh rates before GL creation. Its virtual display
        # offers 60 Hz even when presentation is paced to 30 fps on this device.
        s=cut(s,'static uint32_t adapter_refresh_rate(void)','static int adapter_display_size',
              'static uint32_t adapter_refresh_rate(void) { return 60; }\n\n')
    if f=='d3d9_internal.h':
        s=replace(s,'#include <GLES3/gl32.h>\n#include <GLES2/gl2ext.h>', '#include <OpenGLES/ES3/gl.h>\n#include <OpenGLES/ES3/glext.h>')
    if f=='d3d9_ff.c': s=s.replace('#version 310 es','#version 300 es')
    if f=='d3d9_shader.c':
        s=cut(s,'    /* Gather needs 3.10','    return out;')
        s=replace(s,'vec4 depths = textureGather(ps_s1, uv, 3).wzxy;',r'''ivec2 a = ivec2(floor(p)), m = ivec2(size)-ivec2(1);\n"
        " vec4 depths=vec4(texelFetch(ps_s1,clamp(a,ivec2(0),m),0).a,texelFetch(ps_s1,clamp(a+ivec2(1,0),ivec2(0),m),0).a,texelFetch(ps_s1,clamp(a+ivec2(0,1),ivec2(0),m),0).a,texelFetch(ps_s1,clamp(a+ivec2(1),ivec2(0),m),0).a);''')
        s=s.replace('#include <EGL/egl.h>','').replace('eglGetCurrentContext() == EGL_NO_CONTEXT','!ios_has_context()')
    if f=='d3d9_resource.c':
        # Complete surfaces and texture-backed render targets share the same choice.
        s=replace(s,'GL_TEXTURE_2D, 1, s->fmt->internal,',
                  'GL_TEXTURE_2D, 1, ios_target_format(s->fmt->internal),')
        s=replace(s,'native ? native->internal : t->fmt->internal',
                  'native ? native->internal : (t->usage & D3DUSAGE_RENDERTARGET) ? ios_target_format(t->fmt->internal) : t->fmt->internal',2)
    if f=='d3d9_gl.c':
        s=cut(s,'#include <EGL/egl.h>','#include <math.h>')
        s=cut(s,'static EGLDisplay','static int window_mode;', 'static int ios_ready;\n')
        s=cut(s,'/* Opt-in GPU render-span','static int gl_init(void)', '''/* Apple ES 3 has no disjoint timer query. Use frame and CPU metrics. */
static const int gpu_begin_query=0;
static void gpu_profile_init(const char *extensions) { (void)extensions; }
static void gpu_profile_begin(uint32_t f) { (void)f; }
static void gpu_profile_end(uint32_t f) { (void)f; }

''')
        s=s.replace('if (egl_context != EGL_NO_CONTEXT)','if (ios_ready)')
        s=cut(s,'    egl_display = eglGetDisplay','    atomic_store(&surface_live, window_mode);', '''    if (!ios_open_surface()) { void_log("[ios] EAGL surface failed"); return 0; }
    ios_ready = window_mode = 1;
''')
        s=cut(s,'    void_android_gpu_strings(', '    GLint value =')
        s=cut(s,'    if (window_mode && egl_surface != EGL_NO_SURFACE &&','}\n\nvoid d3d_gl_set_present_interval',r'''    void_log("[gl] frame limit %.0f (EAGL)",frame_limit);
''')
        s=cut(s,'static int ring_ready(void)','static uint8_t *ring_alloc', '''/* Use the existing streaming VBO path in the absence of persistent maps. */
static int ring_ready(void) { return 0; }

''')
        s=s.replace('GL_CLAMP_TO_BORDER_EXT','GL_CLAMP_TO_EDGE').replace('glSamplerParameterfv(s, GL_TEXTURE_BORDER_COLOR_EXT, border);','(void)border;')
        s=s.replace('glColorMaski((GLuint)i, (m &','if (!i) glColorMask((m &')
        s=s.replace('for (int i = 1; i < 4; ++i) glColorMaski((GLuint)i, GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);','')
        # GL ES 3.0 has no BaseVertex. Rebase raw index values from the render-side shadow
        # (including negative bases); never shift the per-instance vertex streams.
        s=cut(s,'            GLuint element = ib->gl;', '    } else {\n        GLint draw_start', '''            if (index_hi>ib->size || !vertex_count || vertex_count>UINT32_MAX/4) return 0;
            const uint8_t *raw=(const uint8_t *)GPTR(BUF_RT(ib)->rt_shadow)+index_lo;
            GLenum type=ib->format==102 ? GL_UNSIGNED_INT : GL_UNSIGNED_SHORT;
            const void *ptr=(const void *)(uintptr_t)index_lo;
            GLuint element=ib->gl;
            if (draw_base || sparse_count) {
                static uint32_t *adjusted;
                static size_t cap;
                const uint32_t *indices=sparse_indices;
                if (!sparse_count) {
                    if(cap<vertex_count){
                        uint32_t *next=realloc(adjusted,(size_t)vertex_count*4);
                        if(!next) return 0;
                        adjusted=next; cap=vertex_count;
                    }
                    for (uint32_t k=0;k<vertex_count;k++) {
                        uint32_t x=0;
                        if(type==GL_UNSIGNED_INT) memcpy(&x,raw+4*k,4);
                        else memcpy(&x,raw+2*k,2);
                        adjusted[k]=x+(uint32_t)draw_base;
                    }
                    indices=adjusted;
                }
                draw_buffer_upload(&up_ibo,vertex_count*4,indices);
                ptr=NULL; element=up_ibo; type=GL_UNSIGNED_INT;
            } else d3d_buffer_flush_range(ib,(uint32_t)index_lo,(uint32_t)index_hi);
            if (elem_buffer != element) { glBindBuffer(GL_ELEMENT_ARRAY_BUFFER,element); elem_buffer=element; }
            if(instances) glDrawElementsInstanced(mode,(GLsizei)vertex_count,type,ptr,(GLsizei)instances);
            else glDrawElements(mode,(GLsizei)vertex_count,type,ptr);
        }
''')
        s=cut(s,'    if (window_mode) follow_window();','        d3d_surface *bb = ui_surface', '''    if (window_mode && ios_ready) {
        int sw=0,sh=0;
        GLuint drawable=ios_framebuffer(&sw,&sh);
''')
        s=s.replace('bind_framebuffer(GL_DRAW_FRAMEBUFFER, 0);','bind_framebuffer(GL_DRAW_FRAMEBUFFER, drawable);')
        s=s.replace('eglSwapBuffers(egl_display, egl_surface);','ios_present();').replace('    void_android_frame_presented();','')
    # The game never supplies these optional desktop-only hooks. Keep their null branches
    # at compile time instead of depending on ELF weak import resolution.
    if f in ('input.c','crypt32.c','d3d9_device.c'):
        s=re.sub(r'extern (int|uint32_t) (void_(?:touch_\w+|android_crypt|dxvk_create9))(\([^;]*?\)) __attribute__\(\(weak\)\);',lambda m:'#define '+m[2]+' (('+m[1]+' (*)'+ ' '.join(m[3].split()) +')0)',s)
        s=s.replace(' __attribute__((weak));',';')
    if f=='d3d9_thread.c': s=s.replace(' __attribute__((weak));',';')
    return s
MOJO=['mojoshader.c','mojoshader_common.c','mojoshader_assembler.c','mojoshader_preprocessor.c','mojoshader_lexer.c',
      'profiles/mojoshader_profile_common.c','profiles/mojoshader_profile_glsl.c','profiles/mojoshader_profile_d3d.c','profiles/mojoshader_profile_bytecode.c']
def main():
    for f in (SRC/'host').iterdir():
        if f.suffix not in ['.c','.h','.inc'] or f.name.startswith('host64') or f.name in (
            'android_main.c','guest_mem.c','openal.c','adpf.c','hlsl_vkd3d.c','d3d9_dxvk.c','touch_pad.c'): continue
        write(OUT/'host'/f.name,edit(f.name,f.read_text(encoding='utf-8')))
    for f in (ROOT/'android/game').iterdir():
        if f.suffix in ('.h','.inc','.c'): write(OUT/'game'/f.name,f.read_text(encoding='utf-8'))
    src=SRC/'reference/mojoshader'
    for f in [src/name for name in MOJO]+list(src.rglob('*.h'))+[src/'LICENSE.txt',SRC/'reference/dlmalloc/malloc.c']:
        target=OUT/f.relative_to(SRC)
        target.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,target)
    for f in IOS.iterdir():
        if f.suffix in ('.h','.c','.m','.plist','.png') or f.name=='build_ipa.py':
            shutil.copyfile(f,OUT/f.name)
    if sys.argv[1].startswith('lc'):
        import plistlib
        path=OUT/'Info.plist'
        info=plistlib.loads(path.read_bytes())
        info.update({'CFBundleDisplayName':'DS2 LC','CFBundleVersion':'2',
                     'CFBundleIdentifier':'io.github.ds2port.ios.lc','DS2LCSharedData':True})
        path.write_bytes(plistlib.dumps(info))
    data=ROOT/'generated/input/ds2-globals.bin'
    assert sha(data)=='06604b5b0707f72741883aa94e2e6ba686247db666bdce80161f0e4462743ab6'
    (OUT/'input').mkdir(exist_ok=True)
    shutil.copyfile(data,OUT/'input'/data.name)
    archive(OUT,DEST/('host-'+sys.argv[1]+'.tar.gz'))
if __name__=='__main__': main()
