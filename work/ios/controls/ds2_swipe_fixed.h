/* I4 fixed-displacement camera response.
 * Include this as host/ds2_swipe.h in the iOS delta. */
#ifndef DS2_SWIPE_H
#define DS2_SWIPE_H
#include <stdint.h>
#include <math.h>
typedef struct { float dx,dy; uint64_t sample,poll; int active; } ds2_swipe;
static void ds2_swipe_add(ds2_swipe *s,uint64_t now,float dx,float dy){
    if(!isfinite(dx)||!isfinite(dy)||fabsf(dx)>3||fabsf(dy)>3)return;
    if(now-s->sample>150000000u)s->dx=s->dy=0;
    s->dx+=dx;s->dy+=dy;s->sample=now;
}
static int ds2_swipe_read(ds2_swipe *s,uint64_t now,int16_t *rx,int16_t *ry){
    s->poll=now; float x=s->dx,y=s->dy; s->dx=s->dy=0;
    int changed=s->active; s->active=0;
    if((x==0&&y==0)||now-s->sample>150000000u)return changed;
    float r=hypotf(x,y); if(r<.00045f)return changed;
    float amplitude=fminf(1.f,r*18.f);
    float scale=32767.f*amplitude/r;
    if(!*rx&&!*ry){*rx=(int16_t)lroundf(x*scale);*ry=(int16_t)lroundf(y*scale);s->active=1;}
    return changed||s->active;
}
#endif
