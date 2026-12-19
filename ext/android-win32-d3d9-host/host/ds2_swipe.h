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
    s->poll=now;
    float x=s->dx, y=s->dy;
    s->dx=s->dy=0;
    int changed=s->active;
    s->active=0;
    if ((x==0 && y==0) || now-s->sample>150000000u) return changed;
    float r=hypotf(x,y);
    if (r<.00045f) return changed;
    /* Normalize by display height. A rightward or upward swipe is positive.
     * The old mapping used dt and therefore made the same travel produce a
     * different turn when Android coalesced samples at a different cadence.
     * Keep the response proportional to displacement. Java already applies
     * the user sensitivity multiplier before this point. */
    /* R48 made the response time-independent but kept the old low gain.
     * Raise the base response so 100% is usable on a phone-sized swipe while
     * preserving the displacement-only mapping and the launcher multiplier. */
    const float response=16.0f;
    float magnitude=fminf(1.f,r*response);
    float scale=32767.f*magnitude/r;
    if (!*rx && !*ry) {
        *rx=(int16_t)lroundf(x*scale);
        *ry=(int16_t)lroundf(y*scale);
        s->active=1;
    }
    return changed || s->active;
}
#endif
