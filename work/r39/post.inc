/* Display filters. Only used when one of the R36 options is selected.
 * All work is on the EGL thread. Units 20-22 are outside the D3D sampler slots. */
#include "r36_smaa.inc"
extern int r36_get(int);
enum { P_RESOLVE, P_EDGE, P_WEIGHT, P_BLEND, P_OUTPUT, P_COUNT };
enum { T_BASE, T_EDGE, T_WEIGHT, T_BLEND, T_AREA, T_SEARCH, T_COUNT };
static struct r36_fx {
    GLuint program[P_COUNT],tex[T_COUNT],fb[4],sampler[2],array;
    GLint metrics_v[P_COUNT],metrics_p[P_COUNT],sharp,ratio;
    int width,height,bad;
    unsigned draws;
} fx36;
static const char quad36[]=
    "#version 300 es\nprecision highp float; out highp vec2 tc;\n"
    "void main(){tc=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));"
    "gl_Position=vec4(2.0*tc-1.0,0.0,1.0);}\n";
/* Exact area average per output pixel for 1..2x ratios. Each bilinear
 * fetch integrates a subrectangle no larger than one source pixel. */
static const char resolve36[]=
    "#version 300 es\nprecision highp float; precision highp sampler2D;\n"
    "uniform sampler2D ps_s0; uniform vec2 ratio; in highp vec2 tc; out vec4 dst;\n"
    "vec2 sampleAt(vec2 p,vec2 span){return floor(p)+0.5+clamp((fract(p)+span-1.0)/span,0.0,1.0);}\n"
    "void main(){vec2 size=vec2(textureSize(ps_s0,0)), start=floor(gl_FragCoord.xy)*ratio;\n"
    "vec2 d=0.5*ratio, a=sampleAt(start,d)/size,b=sampleAt(start+d,d)/size;\n"
    "dst=0.25*(texture(ps_s0,a)+texture(ps_s0,b)+texture(ps_s0,vec2(a.x,b.y))+texture(ps_s0,vec2(b.x,a.y)));}\n";
/* Local low-amplitude detail boost. Limit to the existing neighbourhood range
 * and reduce the gain across high-contrast edges. Touch controls are separate. */
static const char output36[]=
    "#version 300 es\nprecision highp float; precision highp sampler2D;\n"
    "uniform sampler2D ps_s0; uniform float strength; in highp vec2 tc;out vec4 dst;\n"
    "void main(){vec2 uv=vec2(tc.x,1.0-tc.y), q=1.0/vec2(textureSize(ps_s0,0));\n"
    "vec3 c=texture(ps_s0,uv).rgb;\n"
    "if(strength>0.0){vec3 l=texture(ps_s0,uv-vec2(q.x,0)).rgb,r=texture(ps_s0,uv+vec2(q.x,0)).rgb,\n"
    "t=texture(ps_s0,uv-vec2(0,q.y)).rgb,b=texture(ps_s0,uv+vec2(0,q.y)).rgb;\n"
    "vec3 lo=min(c,min(min(l,r),min(t,b))), hi=max(c,max(max(l,r),max(t,b)));\n"
    "float span=dot(hi-lo,vec3(0.2126,0.7152,0.0722));\n"
    "float gain=1.6*strength*(1.0-0.75*smoothstep(0.16,0.65,span));\n"
    "vec3 delta=clamp(gain*(c-0.25*(l+r+t+b)),vec3(-0.055),vec3(0.055));\n"
    "c=clamp(c+delta,lo,hi);}dst=vec4(c,1.0);}\n";
static void r36_free(void){
    for(int i=0;i<P_COUNT;i++)if(fx36.program[i])glDeleteProgram(fx36.program[i]);
    glDeleteFramebuffers(4,fx36.fb);
    glDeleteTextures(T_COUNT,fx36.tex);
    glDeleteSamplers(2,fx36.sampler);
    if(fx36.array)glDeleteVertexArrays(1,&fx36.array);
    memset(&fx36,0,sizeof fx36);
}
static int r36_program(int pass,const char *vs,const char *fs){
    const char *src[2]={vs,fs};
    GLuint p=glCreateProgram();
    fx36.program[pass]=p;
    if(!p)return 0;
    char log[512]={0};GLint ok=0;
    for(int i=0;i<2;i++){
        GLuint s=glCreateShader(i?GL_FRAGMENT_SHADER:GL_VERTEX_SHADER);
        glShaderSource(s,1,&src[i],NULL);glCompileShader(s);
        glGetShaderiv(s,GL_COMPILE_STATUS,&ok);
        if(!ok){glGetShaderInfoLog(s,sizeof log,NULL,log);glDeleteShader(s);
            void_log("[r36] compile pass=%d fragment=%d error=%s",pass,i,log);return 0;}
        glAttachShader(p,s);glDeleteShader(s);
    }
    glLinkProgram(p);glGetProgramiv(p,GL_LINK_STATUS,&ok);
    if(!ok){glGetProgramInfoLog(p,sizeof log,NULL,log);void_log("[r36] link pass=%d error=%s",pass,log);return 0;}
    glUseProgram(p);
    for(int i=0;i<3;i++){
        char name[]="ps_s0"; name[4]=(char)('0'+i);
        glUniform1i(glGetUniformLocation(p,name),20+i);
    }
    fx36.metrics_v[pass]=glGetUniformLocation(p,"vs_uniforms_vec4[0]");
    fx36.metrics_p[pass]=glGetUniformLocation(p,"ps_uniforms_vec4[0]");
    if(pass==P_RESOLVE)fx36.ratio=glGetUniformLocation(p,"ratio");
    if(pass==P_OUTPUT)fx36.sharp=glGetUniformLocation(p,"strength");
    return 1;
}
static int r36_texture(int k,int w,int h,GLenum internal,GLenum fmt,const void *pixels){
    activate_unit(20);
    glGenTextures(1,&fx36.tex[k]);
    glBindTexture(GL_TEXTURE_2D,fx36.tex[k]);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAX_LEVEL,0);
    glTexImage2D(GL_TEXTURE_2D,0,internal,w,h,0,fmt,GL_UNSIGNED_BYTE,pixels);
    if(k==T_AREA)glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_SWIZZLE_A,GL_GREEN);
    if(k<4){
        glGenFramebuffers(1,&fx36.fb[k]);
        bind_framebuffer(GL_DRAW_FRAMEBUFFER,fx36.fb[k]);
        glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,fx36.tex[k],0);
        if(glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE)return 0;
    }
    return glGetError()==GL_NO_ERROR;
}
static int r36_init(int w,int h,int ss,int smaa){
    fx36.width=w;fx36.height=h;
    glGenVertexArrays(1,&fx36.array);
    glGenSamplers(2,fx36.sampler);
    for(int i=0;i<2;i++){
        GLuint s=fx36.sampler[i];GLint filter=i?GL_NEAREST:GL_LINEAR;
        glSamplerParameteri(s,GL_TEXTURE_MIN_FILTER,filter);glSamplerParameteri(s,GL_TEXTURE_MAG_FILTER,filter);
        glSamplerParameteri(s,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);glSamplerParameteri(s,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
    }
    if(ss && (!r36_program(P_RESOLVE,quad36,resolve36) || !r36_texture(T_BASE,w,h,GL_RGBA8,GL_RGBA,NULL)))return 0;
    if(smaa){
        if(!r36_program(P_EDGE,r36_EdgeDetectionVS,r36_EdgeDetectionPS)||
           !r36_program(P_WEIGHT,r36_BlendingWeightVS,r36_BlendingWeightPS)||
           !r36_program(P_BLEND,r36_NeighborhoodBlendingVS,r36_NeighborhoodBlendingPS))return 0;
        static unsigned char area[160*560*2];
        memcpy(area,r36_AreaTex,sizeof r36_AreaTex); /* SMAA 1x uses the first 80 rows. */
        if(!r36_texture(T_AREA,160,560,GL_RG8,GL_RG,area)||
           !r36_texture(T_SEARCH,64,16,GL_R8,GL_RED,r36_SearchTex)||
           !r36_texture(T_EDGE,w,h,GL_RG8,GL_RG,NULL)||
           !r36_texture(T_WEIGHT,w,h,GL_RGBA8,GL_RGBA,NULL)||
           !r36_texture(T_BLEND,w,h,GL_RGBA8,GL_RGBA,NULL))return 0;
    }
    if(!r36_program(P_OUTPUT,quad36,output36))return 0;
    return glGetError()==GL_NO_ERROR;
}
static void r36_source(GLuint i,GLuint tex,int point){
    activate_unit(20+i);glBindTexture(GL_TEXTURE_2D,tex);glBindSampler(20+i,fx36.sampler[point]);
}
static void r36_pass(int which,int dst,GLuint src){
    int w=fx36.width,h=fx36.height;
    bind_framebuffer(GL_DRAW_FRAMEBUFFER,dst<0?0:fx36.fb[dst]);
    if(which==P_EDGE||which==P_WEIGHT)glClear(GL_COLOR_BUFFER_BIT);
    glUseProgram(fx36.program[which]);
    glUniform4f(fx36.metrics_v[which],1.f/w,1.f/h,(float)w,(float)h);
    glUniform4f(fx36.metrics_p[which],1.f/w,1.f/h,(float)w,(float)h);
    r36_source(0,src,0);
}
static int r36_present(d3d_surface *bb,int dx,int dy,int dw,int dh){
    int ss=r36_get(1)>100, smaa=r36_get(0)==2, sharp=r36_get(2);
    if((!ss&&!smaa&&!sharp)||fx36.bad||!bb||dw<1||dh<1)return 0;
    int w=ss?r36_get(3):(int)bb->width,h=ss?r36_get(4):(int)bb->height;
    GLenum target=0;GLint level=0,layer=0;
    GLuint source=d3d_surface_gl_texture(bb,&target,&level,&layer);
    if(!source || target!=GL_TEXTURE_2D || level || w<=0 || h<=0){
        void_log("[r36] fallback surface=%u target=%x level=%d",source,target,level);fx36.bad=1;return 0;
    }
    GLint saved_program=0;
    glGetIntegerv(GL_CURRENT_PROGRAM,&saved_program);
    int okay=1;
    if(fx36.width!=w||fx36.height!=h){
        if(fx36.width)r36_free();
        GLint unpack=0,row=0,pbo=0;
        glGetIntegerv(GL_UNPACK_ALIGNMENT,&unpack);glPixelStorei(GL_UNPACK_ALIGNMENT,1);
        glGetIntegerv(GL_UNPACK_ROW_LENGTH,&row);glPixelStorei(GL_UNPACK_ROW_LENGTH,0);
        glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING,&pbo);glBindBuffer(GL_PIXEL_UNPACK_BUFFER,0);
        okay=r36_init(w,h,ss,smaa);
        glPixelStorei(GL_UNPACK_ALIGNMENT,unpack);glPixelStorei(GL_UNPACK_ROW_LENGTH,row);
        glBindBuffer(GL_PIXEL_UNPACK_BUFFER,pbo);
        void_log("[r36] pipeline ready=%d input=%ux%u resolve=%dx%d output=%dx%d smaa=%d sharp=%d",
            okay,bb->width,bb->height,w,h,dw,dh,smaa,sharp);
    }
    if(okay){
        glDisable(GL_DEPTH_TEST);glDisable(GL_STENCIL_TEST);glDisable(GL_CULL_FACE);
        glDisable(GL_BLEND);glDisable(GL_SCISSOR_TEST);glBindVertexArray(fx36.array);
        glViewport(0,0,w,h);
        if(ss){
            r36_pass(P_RESOLVE,T_BASE,source);
            glUniform2f(fx36.ratio,(float)bb->width/w,(float)bb->height/h);
            glDrawArrays(GL_TRIANGLES,0,3);source=fx36.tex[T_BASE];
        }
        if(smaa){
            glClearColor(0.f,0.f,0.f,0.f);
            r36_pass(P_EDGE,T_EDGE,source);glDrawArrays(GL_TRIANGLES,0,3);
            r36_pass(P_WEIGHT,T_WEIGHT,fx36.tex[T_EDGE]);
            r36_source(1,fx36.tex[T_AREA],0);r36_source(2,fx36.tex[T_SEARCH],1);
            glDrawArrays(GL_TRIANGLES,0,3);
            r36_pass(P_BLEND,T_BLEND,source);r36_source(1,fx36.tex[T_WEIGHT],0);
            glDrawArrays(GL_TRIANGLES,0,3);source=fx36.tex[T_BLEND];
        }
        glViewport(dx,dy,dw,dh);
        r36_pass(P_OUTPUT,-1,source);
        glUniform1f(fx36.sharp,sharp*.01f);
        glDrawArrays(GL_TRIANGLES,0,3);
    }
    for(int k=0;k<3;k++){activate_unit(20+k);glBindTexture(GL_TEXTURE_2D,0);glBindSampler(20+k,0);}
    glBindVertexArray(vao);glUseProgram((GLuint)saved_program);
    bind_framebuffer(GL_DRAW_FRAMEBUFFER,0);raster_state_valid=0;
    GLenum error=glGetError();
    if(error!=GL_NO_ERROR || !okay){
        void_log("[r36] fallback gl=%04x init=%d",error,okay);
        r36_free();fx36.bad=1;return 0;
    }
    ++fx36.draws;
    if(fx36.draws==1||fx36.draws%300==0)void_log("[r36] frames=%u resolve=%d smaa=%d sharp=%d",fx36.draws,ss,smaa,sharp);
    return 1;
}
