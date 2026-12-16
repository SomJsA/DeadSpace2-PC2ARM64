"""Local P1/P2 profiling overlays. Never include these overlays in a user build."""
from pathlib import Path
import sys,re,struct,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ds2_variant import R,H,G,change,sha,build

def markers(files,extra):
    import r32_marker_shaders as m
    glob=(R/'generated/input/ds2-globals.bin').read_bytes()
    magic,base,sz,entry,parts=struct.unpack_from('<8sIIII',glob)
    cursor=52+struct.unpack_from('<I',glob,48)[0]*20
    mem=bytearray(sz)
    for i in range(parts):
        rva,n=struct.unpack_from('<II',glob,cursor)
        mem[rva:rva+n]=glob[cursor+8:cursor+8+n]
        cursor+=8+n
    slots=struct.unpack_from('<4I',mem,0x1ebb850-base)
    assert slots==(0x1eb6070,)*4 and mem.count(struct.pack('<I',slots[0]))==4
    stock=m.shader(mem,slots[0]-base)
    fx=bytes(int(a,16) for a in re.findall(r'0x([0-9A-Fa-f]{2})',(m.SRC/'Shaders/FXAAPS.hpp').read_text()))
    assert sha(stock)=='59dcea642fc98566691b472ee8173d402e22c21f2fcc0903f70cbd553750489b'
    assert sha(fx)=='ef8cdff1377be68b290e047a12256e8c3efa465806097f9ab58f9873183a1101'
    assert m.shader(fx,0)==fx
    extra['shader-report.json']=json.dumps({sha(x):m.test(x) for x in [stock,fx]},indent=1).encode()
    def array(name,b):return 'static const unsigned char '+name+'[] = {'+','.join(map(str,b))+'};\n'
    extra['bench_aa.inc']=(array('r32_stock',stock)+array('r32_fx',fx)+'''
#include <stdlib.h>
int r32_aa(void) {
    const char *s=getenv("DS2_PROBE_AA");
    if(!s) return 0;
    if(!strcmp(s,"fxaa")) return 2;
    if(!strcmp(s,"stock")) return 1;
    if(!strcmp(s,"off")) return -1;
    return 0;
}
''').encode()
    f=H/'d3d9_shader.c'
    a='d3d_shader *d3d_shader_create(d3d_device *dev, int pixel, gva_t bytecode)'
    t=change(f.read_text(),'d3d_shader *d3d_shader_create(d3d_device *dev, int pixel, gva_t bytecode)','#include "bench_aa.inc"\n'+a)
    a='    s->size = size;'
    t=change(t,a,'''    const void *r32_source=GPTR(bytecode);
    if(pixel && size==sizeof r32_stock && !memcmp(r32_source,r32_stock,size)) {
        if(r32_aa()==2){size=sizeof r32_fx; r32_source=r32_fx;}
        void_log("[probe] matched stock edge shader at %08X chosen=%d bytes=%u",(unsigned)bytecode,r32_aa(),size);
    }
'''+a)
    files[f]=change(t,'memcpy(s->bytecode, GPTR(bytecode), size);','memcpy(s->bytecode, r32_source, size);')
    f=G/'functions_0267.c'
    t=change(f.read_text(),'#include "functions.h"','#include "functions.h"\nextern int r32_aa(void);')
    a='L_006E760A:\n'
    assert '0x006E760A: test dword ptr [0x20349c0], 0x400000' in t
    files[f]=change(t,a,a+'''    if(r32_aa()>0) MEM32(0x20349C0)|=0x400000u;
    if(r32_aa()<0) MEM32(0x20349C0)&=~0x400000u;
''')
    f=H/'d3d9_gl.c'
    def fnv(b):
        v=2166136261
        for c in b:v=((v^c)*16777619)&0xffffffff
        return f'0x{v:08x}u'
    t=change(f.read_text(),'static int gl_draw(d3d_device *d,','''extern int r32_aa(void);
static unsigned r32_original,r32_fxaa;
static int gl_draw(d3d_device *d,''')
    a='    /* GL errors stay set until read: present checks once per frame, a traced'
    t=change(t,a,f'''    if(ps && ps->size=={len(stock)} && shader_tag(ps)=={fnv(stock)}) ++r32_original;
    if(ps && ps->size=={len(fx)} && shader_tag(ps)=={fnv(fx)}) ++r32_fxaa;
'''+a)
    a='        if (fps_start.tv_sec && frames) void_thunk_stats(frames);'
    files[f]=change(t,a,'''        if (fps_start.tv_sec && frames)
            void_log("[probe] frame=%u frames=%u dt=%.5f AA=%d edge=%u fxaa=%u",dev->frame,frames,dt,r32_aa(),r32_original,r32_fxaa);
        r32_fxaa=r32_original=0;
'''+a)

def perf_probe(files,extra):
    # Only on the render thread. One 12 s period per map strategy. Keep upload, pointer offsets,
    # command order, GL usage, masks and visible draw count independent of the timer.
    extra["bench_map.inc"]=b'''
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <unistd.h>
static int r32_map_mode=-1, r32_cycle;
static int r32_mode(void){
    if(r32_map_mode<0){
        const char *s=getenv("DS2_PROBE_MAP");
        r32_cycle=s && !strcmp(s,"cycle");
        r32_map_mode=s && !strcmp(s,"plain")?1:s && !strcmp(s,"sub")?2:s && !strcmp(s,"compact")?3:0;
        void_log("[probe] mapping=%d cycle=%d",r32_map_mode,r32_cycle);
    }
    return r32_map_mode;
}
static uint64_t r32_time(clockid_t id){
    struct timespec t;clock_gettime(id,&t);return (uint64_t)t.tv_sec*1000000000ull+t.tv_nsec;
}
static uint64_t r32_maps,r32_volume,r32_pools,r32_cpu,r32_fallback,r32_index,r32_peak;
void r32_present(uint32_t frame, unsigned edge, unsigned fxaa, uint64_t draws){
    static uint64_t last,lastcpu,lastdraws,origin,check;
    static int step=-1;
    uint64_t now=r32_time(CLOCK_MONOTONIC), c=r32_time(CLOCK_THREAD_CPUTIME_ID);
    int mode=r32_mode();
    if(r32_cycle && !origin && now>check){
        char flag[1200]; snprintf(flag,sizeof flag,"%s/r32bench.go",void_data_dir());
        if(access(flag,F_OK)==0){origin=now;void_log("[probe] cycle start %u",frame);}
        check=now+200000000ull;
    }
    if(last && ((origin && step>=0 && step<5) || !r32_cycle))
        void_log("[perf32] f=%u n=%d t=%llu m=%d dt=%llu cpu=%llu map=%llu cnt=%llu bytes=%llu pools=%llu max=%llu ib=%llu fallback=%llu draws=%llu aa=%u fx=%u",
            frame,step,(unsigned long long)((now-origin)/1000),mode,
            (unsigned long long)((now-last)/1000),(unsigned long long)((c-lastcpu)/1000),
            (unsigned long long)(r32_cpu/1000),(unsigned long long)r32_maps,
            (unsigned long long)r32_volume,(unsigned long long)r32_pools,(unsigned long long)r32_peak,
            (unsigned long long)r32_index,(unsigned long long)r32_fallback,(unsigned long long)(draws-lastdraws),edge,fxaa);
    last=now;lastcpu=c;lastdraws=draws;
    r32_maps=r32_volume=r32_pools=r32_cpu=r32_fallback=r32_index=r32_peak=0;
    if(origin){
        static const int pattern[]={0,1,2,1,0};
        int next=(int)((now-origin)/12000000000ull);
        if(next!=step && next<=5){
            step=next;
            r32_map_mode=step>=5?0:pattern[step];
            void_log("[probe] cycle phase=%d mode=%d frame=%u",step,r32_map_mode,frame);
        }
    }
}
'''
    f=H/'d3d9_resource.c'
    t=change(f.read_text(),'#include <time.h>','#include <time.h>\n#include "bench_map.inc"')
    a='        void *dst = glMapBufferRange(target, b->dirty_lo, length,'
    i=t.index(a)
    j=t.index('\n    } else {',i)
    assert t[i:j].count('glBufferSubData(')==1 and 'GL_MAP_INVALIDATE_RANGE_BIT' in t[i:j]
    t=t[:i]+'''        int mode=r32_mode();
        uint64_t begin=r32_time(CLOCK_THREAD_CPUTIME_ID);
        if(mode==2){
            glBufferSubData(target,b->dirty_lo,length,src);
        } else {
            GLbitfield flags=GL_MAP_WRITE_BIT | GL_MAP_UNSYNCHRONIZED_BIT;
            if(mode!=1) flags|=GL_MAP_INVALIDATE_RANGE_BIT;
            void *dst = glMapBufferRange(target,b->dirty_lo,length,flags);
            if(dst) {
                memcpy(dst,src,length);
                if(!glUnmapBuffer(target)) {++r32_fallback;void_log("[probe] unmap failed");}
            } else {
                ++r32_fallback;
                glBufferSubData(target,b->dirty_lo,length,src);
            }
        }
        r32_cpu+=r32_time(CLOCK_THREAD_CPUTIME_ID)-begin;
        ++r32_maps;
        r32_volume+=length;r32_pools+=b->size;
        if(b->size>r32_peak)r32_peak=b->size;
        r32_index+=!!b->index;'''+t[j:]
    files[f]=change(t,'!b->dirty_pages && !offset && size == b->size && (flags & D3DLOCK_NOOVERWRITE)',
        '!b->dirty_pages && ((!offset && size == b->size) || r32_mode()==3) && (flags & D3DLOCK_NOOVERWRITE)')
    f=H/'d3d9_gl.c'
    t=change(files[f],'static unsigned r32_original,r32_fxaa;','''static unsigned r32_original,r32_fxaa,r32_lastedge,r32_lastfx;
extern void r32_present(uint32_t frame,unsigned edge,unsigned fxaa,uint64_t draws);''')
    a='    depth_trace_present(dev);'
    t=change(t,a,a+'''
    r32_present(dev->frame,r32_original-r32_lastedge,r32_fxaa-r32_lastfx,draw_calls);
    r32_lastedge=r32_original;r32_lastfx=r32_fxaa;''')
    files[f]=change(t,'r32_fxaa=r32_original=0;','r32_fxaa=r32_original=r32_lastedge=r32_lastfx=0;')
    f=G/'functions_0034.c'
    t=change(f.read_text(),'#include "functions.h"','#include "functions.h"\nextern unsigned r32_dim(unsigned,int);')
    for i,k in enumerate(['CB9','CCE']):
        a=f'/* 0x00434{k}: call 0x406037 */\n    RECOMP_FLAGS_IN();'
        t=change(t,a,a+f'\n    eax=r32_dim(eax,{i});')
    files[f]=t
    extra['bench_map.inc']+=b'''
unsigned r32_dim(unsigned v,int h){
    const char *p=getenv("DS2_PROBE_RES");
    if(!p) return v;
    if(!strcmp(p,"540"))return h?540:960;
    if(!strcmp(p,"720"))return h?720:1280;
    if(!strcmp(p,"900"))return h?900:1600;
    if(!strcmp(p,"1080"))return h?1080:1920;
    return v;
}
'''

def smart_probe(files,extra):
    extra['ds2_smart_display.h']=(R/'work/core/ds2_smart_display.h').read_bytes()
    f=H/'android_main.c'
    a='    if (turnip) {\n        char debug_file[1100];'
    t=change(f.read_text(),'#include "input.h"','#include "input.h"\n#include "ds2_smart_display.h"')
    files[f]=change(t,a,'''    {
        const char *policy=getenv("DS2_PROBE_RES");
        if(policy && (!strcmp(policy,"smart")||!strcmp(policy,"tablet"))) {
            int sw=render_width,sh=render_height;
            pthread_mutex_lock(&window_lock);
            if(window){sw=ANativeWindow_getWidth(window);sh=ANativeWindow_getHeight(window);}
            pthread_mutex_unlock(&window_lock);
            if(!strcmp(policy,"tablet")){sw=1440;sh=1080;}
            ds2_display_plan p=ds2_display(sw,sh,720,1,1);
            char buf[24];
            snprintf(buf,sizeof buf,"%d",p.w);setenv("VOID_RENDER_WIDTH",buf,1);
            snprintf(buf,sizeof buf,"%d",p.h);setenv("VOID_RENDER_HEIGHT",buf,1);
            void_log("[smart] source=%dx%d policy=%s target=%dx%d fit=%dx%d+%d+%d",sw,sh,policy,p.w,p.h,p.fit_w,p.fit_h,p.x,p.y);
        }
    }
'''+a)
    s=extra['bench_map.inc'].decode()
    s=change(s,'    if(!p) return v;', '''    if(!p) return v;
    if(!strcmp(p,"smart") || !strcmp(p,"tablet")) {
        const char *dim=getenv(h?"VOID_RENDER_HEIGHT":"VOID_RENDER_WIDTH");
        if(dim && atoi(dim)>0) return (unsigned)atoi(dim);
    }''')
    s=change(s,'static int r32_map_mode=-1, r32_cycle;', '''#include <stdatomic.h>
static int r32_map_mode=-1, r32_cycle;
static _Atomic int pace_fast;
double r32_wait(double interval,double ms){
    static unsigned calls;
    int fast=atomic_load_explicit(&pace_fast,memory_order_relaxed);
    double actual=(fast && interval==2 && ms>16 && ms<17)?ms:interval*ms;
    if((++calls%120)==1)void_log("[pace] call=%u fast=%d n=%.1f period=%.4f chosen=%.4f",calls,fast,interval,ms,actual);
    return actual;
}''')
    s=change(s,'r32_cycle=s && !strcmp(s,"cycle");','r32_cycle=s && !strcmp(s,"pace") ? 2 : (s && !strcmp(s,"cycle"));')
    s=change(s,'r32_map_mode=s && !strcmp(s,"plain")?1:', 'r32_map_mode=(r32_cycle==2 || (s && !strcmp(s,"plain")))?1:')
    s=change(s,'r32_map_mode=step>=5?0:pattern[step];','''if(r32_cycle==2) atomic_store_explicit(&pace_fast,step==1||step==3,memory_order_relaxed);
            else r32_map_mode=step>=5?0:pattern[step];''')
    extra['bench_map.inc']=s.encode()
    f=G/'functions_0619.c'
    t=change(f.read_text(),'#include "functions.h"','#include "functions.h"\nextern double r32_wait(double,double);')
    a='    _st[0] *= (double)*(float*)ADDR(0x1B95CD4); /* 0x013CB235: fmul dword ptr [0x1b95cd4] */'
    files[f]=change(t,a,'    _st[0] = r32_wait(_st[0],(double)*(float*)ADDR(0x1B95CD4));')

if __name__=='__main__':
    files,extra={},{}
    markers(files,extra)
    perf_probe(files,extra)
    if sys.argv[1].startswith("p2"):smart_probe(files,extra)
    build(files,sys.argv[1],extra)
