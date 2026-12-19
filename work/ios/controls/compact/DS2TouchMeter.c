#include "DS2TouchMeter.h"
#include "host.h"
#include <OpenGLES/ES3/gl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <string.h>
#include <math.h>

enum { MeterWidth=156,MeterHeight=72 };
typedef struct { float x,y; uint64_t when; unsigned epoch; } MeterPoint;
static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
static MeterPoint latest[2];
static atomic_uint request;
static atomic_uint generation;
static GLuint small,storage;
static bool ready,attempted;
static uint64_t nextCapture;

void ds2_touch_meter_enable(unsigned mask) {
    unsigned old=atomic_exchange(&request,mask&3u);
    if(old!=(mask&3u))atomic_fetch_add(&generation,1u);
}

bool ds2_touch_meter_get(bool energy,float *x,float *y) {
    unsigned index=energy?0:1;
    if(!(atomic_load(&request)&(1u<<index)))return false;
    pthread_mutex_lock(&gate);
    MeterPoint p=latest[index];
    pthread_mutex_unlock(&gate);
    if(p.epoch!=atomic_load(&generation)||!p.when||void_monotonic_ns()-p.when>650000000ull)return false;
    *x=p.x;*y=p.y;
    return true;
}

static bool find_point(const GLubyte *pixels,bool energy,float *xx,float *yy) {
    const int x0=energy?19:110,x1=energy?53:145,y0=energy?18:5,y1=energy?69:46;
    for(int pass=0;pass<(energy?2:1);pass++){
        int sx=0,sy=0,sxx=0,syy=0,n=0;
        for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
            const GLubyte *p=pixels+4*((MeterHeight-1-y)*MeterWidth+x);
            int r=p[0],g=p[1],b=p[2];
            bool cyan=g>146&&b>138&&r*8<g*7&&r*8<b*7;
            bool yellow=r>=90&&g>=85&&g*4>=r*3&&g*4<=r*5&&b*2<g;
            if(!(energy&&pass==0?yellow:cyan))continue;
            sx+=x;sy+=y;sxx+=x*x;syy+=y*y;n++;
        }
        if(n<7||n>245)continue;
        float x=(float)sx/n,y=(float)sy/n,spread=(float)(sxx+syy)/n-x*x-y*y;
        if(spread<.9f||spread>(energy?56:104))continue;
        *xx=(x+.5f)/MeterWidth;*yy=(y+.5f)/MeterHeight;
        return true;
    }
    return false;
}

void ds2_touch_meter_capture(unsigned framebuffer,int width,int height){
    unsigned mask=atomic_load(&request),epoch=atomic_load(&generation);
    if(!mask||!framebuffer||width<64||height<64)return;
    uint64_t now=void_monotonic_ns();
    if(now<nextCapture)return;
    nextCapture=now+275000000ull;
    if(attempted&&!ready)return;
    GLint draw=0,read=0,render=0,pack=0,buffer=0,rowLength=0,skipRows=0,skipPixels=0;
    GLboolean scissor=glIsEnabled(GL_SCISSOR_TEST);
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&draw);
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);
    glGetIntegerv(GL_RENDERBUFFER_BINDING,&render);
    glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING,&buffer);
    glGetIntegerv(GL_PACK_ALIGNMENT,&pack);
    glGetIntegerv(GL_PACK_ROW_LENGTH,&rowLength);
    glGetIntegerv(GL_PACK_SKIP_ROWS,&skipRows);
    glGetIntegerv(GL_PACK_SKIP_PIXELS,&skipPixels);

    if(!attempted){
        attempted=true;
        glGenFramebuffers(1,&small);
        glGenRenderbuffers(1,&storage);
        if(small&&storage){
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER,small);
            glBindRenderbuffer(GL_RENDERBUFFER,storage);
            glRenderbufferStorage(GL_RENDERBUFFER,GL_RGBA8,MeterWidth,MeterHeight);
            glFramebufferRenderbuffer(GL_DRAW_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_RENDERBUFFER,storage);
            ready=glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE;
        }
    }
    if(ready){
        int left=(int)fmaxf(0,roundf(width*.5f-height*.730f));
        int right=(int)fminf(width,roundf(width*.5f+height*.018f));
        int top=(int)lroundf(height*.552f),bottom=(int)fminf(height,roundf(height*.999f));
        if(left<right&&top<bottom){
            GLubyte pixels[MeterWidth*MeterHeight*4]={0};
            glBindBuffer(GL_PIXEL_PACK_BUFFER,0);
            glPixelStorei(GL_PACK_ALIGNMENT,1);
            glPixelStorei(GL_PACK_ROW_LENGTH,0);
            glPixelStorei(GL_PACK_SKIP_ROWS,0);
            glPixelStorei(GL_PACK_SKIP_PIXELS,0);
            if(scissor)glDisable(GL_SCISSOR_TEST);
            glBindFramebuffer(GL_READ_FRAMEBUFFER,framebuffer);
            glBindFramebuffer(GL_DRAW_FRAMEBUFFER,small);
            glBlitFramebuffer(left,height-bottom,right,height-top,0,0,MeterWidth,MeterHeight,GL_COLOR_BUFFER_BIT,GL_LINEAR);
            glBindFramebuffer(GL_READ_FRAMEBUFFER,small);
            glReadPixels(0,0,MeterWidth,MeterHeight,GL_RGBA,GL_UNSIGNED_BYTE,pixels);
            MeterPoint observed[2]={{0}};
            for(unsigned i=0;i<2;i++){
                if(!(mask&(1u<<i)))continue;
                float x,y;
                if(find_point(pixels,i==0,&x,&y))observed[i]=(MeterPoint){
                    (left+x*(right-left))/width,(top+y*(bottom-top))/height,now,epoch};
            }
            pthread_mutex_lock(&gate);
            if(atomic_load(&generation)==epoch)for(unsigned i=0;i<2;i++)if(observed[i].when)latest[i]=observed[i];
            pthread_mutex_unlock(&gate);
        }
    }
    if(scissor)glEnable(GL_SCISSOR_TEST);
    glPixelStorei(GL_PACK_ALIGNMENT,pack);
    glPixelStorei(GL_PACK_ROW_LENGTH,rowLength);
    glPixelStorei(GL_PACK_SKIP_ROWS,skipRows);
    glPixelStorei(GL_PACK_SKIP_PIXELS,skipPixels);
    glBindBuffer(GL_PIXEL_PACK_BUFFER,buffer);
    glBindRenderbuffer(GL_RENDERBUFFER,render);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,draw);
}
