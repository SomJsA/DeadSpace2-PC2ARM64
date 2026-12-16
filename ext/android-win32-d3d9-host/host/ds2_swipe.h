/* Smart camera. Consume relative travel only once, on the game's XInput
 * poll. Keep it separate from sustained right-stick and physical pad data. */
#ifndef DS2_SWIPE_H
#define DS2_SWIPE_H
#include <stdint.h>
#include <math.h>
typedef struct {
    float dx, dy;
    uint64_t sample, poll;
    int active;
} ds2_swipe;

static void ds2_swipe_add(ds2_swipe *s, uint64_t now, float dx, float dy)
{
    if (!isfinite(dx) || !isfinite(dy) || fabsf(dx)>3 || fabsf(dy)>3) return;
    if (now-s->sample > 150000000u) s->dx=s->dy=0;
    s->dx+=dx; s->dy+=dy; s->sample=now;
}
static int ds2_swipe_read(ds2_swipe *s, uint64_t now, int16_t *rx, int16_t *ry)
{
    float dt=s->poll ? (float)(now-s->poll)*1e-9f : 1.f/30.f;
    s->poll=now;
    float x=s->dx, y=s->dy;
    s->dx=s->dy=0;
    int changed=s->active;
    s->active=0;
    if ((x==0 && y==0) || now-s->sample>150000000u) return changed;
    float r=hypotf(x,y);
    if (r<.00045f) return changed;
    dt=fminf(.12f,fmaxf(.008f,dt));
    /* Normalize by display height. A rightward or upward swipe is positive. */
    float speed=fminf(1.f,r/(1.35f*dt));
    float scale=32767.f*(.24f+.76f*speed)/r;
    if (!*rx && !*ry) {
        *rx=(int16_t)lroundf(x*scale);
        *ry=(int16_t)lroundf(y*scale);
        s->active=1;
    }
    return changed || s->active;
}
#endif
