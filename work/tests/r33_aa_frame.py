"""One-shot Android AA readback. Diagnostic only. Exclude this program from all deliverables."""
from pathlib import Path
import sys,hashlib,re,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ds2_variant as v
import build_r33 as release
from r32_perf_build import markers
R,H,G=v.R,v.H,v.G
FILES=R/'work/build/r33/verify'
def generate():
    files,extra=release.make('native')
    opts={}
    markers({},opts)
    data=opts['bench_aa.inc'].decode().split('#include')[0]
    # Identity shader: input texcoord0, 2D ColorTexture on s1, one texld and one mov.
    copy_ps=struct.pack('<15I',*([4294902528,33554463,2147483653,2416115712,33554463,2415919104,2685339649,50331714,2148466688,2430861312,2699298817,33554433,2148468736,2162425856,65535]))
    extra['verify_ps.inc']=(data+'''
static const unsigned char aa_copy[]={'''+','.join(map(str,copy_ps))+'''};
static _Thread_local int aa_construct;
d3d_shader *aa_copy_ps,*aa_fxaa_ps;
''').encode()
    f=H/'d3d9_shader.c'
    a='d3d_shader *d3d_shader_create(d3d_device *dev, int pixel, gva_t bytecode)'
    s=v.change(f.read_text(),a,'#include "verify_ps.inc"\n'+a)
    s=v.change(s,'    s->size = size;', '''    const void *bytes=GPTR(bytecode);
    int aa_match=pixel && size==sizeof r32_stock && !memcmp(bytes,r32_stock,size);
    if (aa_match && aa_construct==1) {bytes=aa_copy;size=sizeof aa_copy;}
    if (aa_match && aa_construct==2) {bytes=r32_fx;size=sizeof r32_fx;}
    s->size = size;''')
    s=v.change(s,'memcpy(s->bytecode, GPTR(bytecode), size);','memcpy(s->bytecode,bytes,size);')
    a='    d3d_rt_call(run_shader_created, &s, sizeof s);'
    files[f]=v.change(s,a,a+'''
    if(aa_match && !aa_construct && !aa_fxaa_ps){
        aa_construct=1;aa_copy_ps=d3d_shader_create(dev,pixel,bytecode);
        aa_construct=2;aa_fxaa_ps=d3d_shader_create(dev,pixel,bytecode);
        aa_construct=0;
        void_log("[aa33] original=%u copy=%u fxaa=%u",size,aa_copy_ps?aa_copy_ps->size:0,aa_fxaa_ps?aa_fxaa_ps->size:0);
    }''')
    f=G/'functions_0267.c'
    s=v.change(f.read_text(),'#include "functions.h"','#include "functions.h"\nextern int aa_request(unsigned);')
    a='L_006E760A:\n'
    files[f]=v.change(s,a,a+'''    if(aa_request(MEM32(0x20349C0))) MEM32(0x20349C0)|=0x400000u;
''')
    f=H/'d3d9_gl.c'
    s=files[f]
    a='static int gl_draw(d3d_device *d,'
    s=v.change(s,a,'#include "verify_aa.inc"\n'+a)
    a='    d3d_shader *vs = (d3d_shader *)d->st.vs, *ps = (d3d_shader *)d->st.ps;'
    s=v.change(s,a,a+'''
    if(aa_override) ps=aa_override;
''')
    orig=bytes(map(int,re.search(r'r32_stock\[\] = \{(.+?)\};',data)[1].split(',')))
    h=2166136261
    for c in orig:h=((h^c)*16777619)&0xffffffff
    a='        free(after);\n    }\n    return 1;\n}'
    s=v.change(s,a,'''        free(after);
    }
    if (!aa_in_draw && ps && ps->size==1516 && shader_tag(ps)=='''+hex(h)+'''u) {
        ++aa_visible;
        int expect=1;
        if (atomic_compare_exchange_strong(&aa_arm,&expect,2)) {
            d3d_surface *dst=d->rt[0];
            d3d_texture *tex=(d3d_texture *)d->st.textures[1];
            d3d_surface *src=tex && tex->surfaces?tex->surfaces[0]:NULL;
            void_log("[aa33] frame=%u input=%ux%u fmt=%u out=%ux%u fmt=%u forced=%d",d->frame,
                tex?tex->width:0,tex?tex->height:0,tex?tex->format:0,dst?dst->width:0,dst?dst->height:0,dst?dst->format:0,atomic_load(&aa_forced));
            if(dst && aa_fxaa_ps && aa_copy_ps && dst->width>=AA_W && dst->height>=AA_H){
                aa_in_draw=1;
                unsigned char *rgb=(unsigned char *)calloc(5,AA_BYTES);
                if(rgb){
                    int mask=0;
                    if(src && aa_read(src,rgb)) mask|=1;
                    if(aa_read(dst,rgb+AA_BYTES)) mask|=2;
                    d3d_shader *set[3]={aa_copy_ps,aa_fxaa_ps,NULL};
                    for(int m=0;m<3;m++) {
                        aa_override=set[m];
                        int ok=gl_draw(d,primitive,start_vertex,vertex_count,prim_count,indexed,base_vertex,start_index,min_index,
                                       up_vertices,up_stride,up_vertex_bytes,up_indices,up_index32);
                        GLenum glerr=glGetError();
                        if(ok && glerr==GL_NO_ERROR && aa_read(dst,rgb+(2+m)*AA_BYTES)) mask|=4<<m;
                        else void_log("[aa33] replay %d ok=%d GL=%04x",m,ok,glerr);
                    }
                    aa_override=NULL;
                    aa_save(rgb,mask);
                    free(rgb);
                }
                aa_in_draw=0;
            }
        }
    }
    return 1;
}''')
    a='        if (fps_start.tv_sec && frames) void_thunk_stats(frames);'
    files[f]=v.change(s,a,'''        if (fps_start.tv_sec && frames) void_log("[aa33] frame=%u frames=%u edge=%u arm=%d",dev->frame,frames,aa_visible,atomic_load(&aa_arm));
        aa_visible=0;
'''+a)
    extra['verify_aa.inc']=C.encode()
    return files,extra
C=r"""
#include <stdatomic.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#define AA_W 640u
#define AA_H 360u
#define AA_BYTES (3u*AA_W*AA_H)
extern d3d_shader *aa_copy_ps,*aa_fxaa_ps;
static unsigned aa_visible;
static int aa_in_draw;
static d3d_shader *aa_override;
static _Atomic int aa_arm,aa_forced;
int aa_request(unsigned raw) {
    static unsigned tick;
    static int prior=-1;
    int current=(raw&0x400000u)!=0;
    if(current!=prior) {void_log("[aa33] native-bit=%d checks=%u",current,tick);prior=current;}
    if((++tick%12)==0 && !atomic_load(&aa_arm)){
        char name[1230];
        snprintf(name,sizeof name,"%s/r33aa.go",void_data_dir());
        if(access(name,F_OK)==0) {
            atomic_store(&aa_forced,!current);
            atomic_store(&aa_arm,1);
            void_log("[aa33] armed native-bit=%d",current);
        }
    }
    return atomic_load(&aa_arm)==1 && !current;
}
static int gl_read_rgba(d3d_surface *s,const uint32_t *r,float *out);
static int aa_read(d3d_surface *s,unsigned char *pixels){
    if(!s || s->width<AA_W || s->height<AA_H) return 0;
    unsigned x=(s->width-AA_W)/2,y=(s->height-AA_H)/2;
    uint32_t rect[4]={x,y,x+AA_W,y+AA_H};
    float *rgba=(float *)malloc(AA_W*AA_H*4*sizeof(float));
    int ok=rgba && gl_read_rgba(s,rect,rgba);
    if(ok) for(unsigned k=0;k<AA_W*AA_H;++k)for(int j=0;j<3;++j){
        float v=rgba[k*4+j];
        pixels[k*3+j]=!(v>0)?0:v>=1?255:(unsigned char)(v*255.f+.5f);
    }
    free(rgba);
    return ok;
}
static void aa_save(const unsigned char *p,int mask) {
    char name[1230];
    snprintf(name,sizeof name,"%s/r33aa.rgb",void_data_dir());
    int fd=open(name,O_WRONLY|O_CREAT|O_EXCL,0600);
    size_t count=0;
    if(fd>=0){
        while(count<5*AA_BYTES){
            ssize_t n=write(fd,p+count,5*AA_BYTES-count);
            if(n<=0)break;
            count+=(size_t)n;
        }
        close(fd);
    }
    void_log("[aa33] wrote=%u mask=%02X %ux%u source stock copy fxaa repeat",(unsigned)count,mask,AA_W,AA_H);
}
"""
if __name__=='__main__':
    files,extra=generate()
    v.build(files,sys.argv[1],extra,FILES)
