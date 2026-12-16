/* Display policy shared by the native benchmark and the Android candidate.
   Input is the landscape drawable in pixels. Insets for on-screen controls are separate.
   Pick the game backbuffer at boot. A resize while playing must keep fitting the existing image. */
#ifndef DS2_SMART_DISPLAY_H
#define DS2_SMART_DISPLAY_H
#include <stdint.h>

typedef struct {
    int w, h;
    int x, y, fit_w, fit_h;
} ds2_display_plan;

static inline int ds2_even(double a) { return 2 * (int)(a * .5 + .5); }

static inline ds2_display_plan ds2_display(int sw, int sh, int max_short, int wide, int narrow) {
    ds2_display_plan out = {1280,720,0,0,0,0};
    if (sw < 1 || sh < 1 || sw>32768 || sh>32768) return out;
    double aspect = (double)sw / sh;
    const double lo = narrow ? 4.0 / 3.0 : 16.0 / 9.0;
    const double hi = wide ? 20.0 / 9.0 : 16.0 / 9.0;
    if (aspect < lo) aspect = lo;
    if (aspect > hi) aspect = hi;
    if (max_short!=540 && max_short!=720 && max_short!=900 && max_short!=1080) max_short=720;
    int h=sh<max_short?sh:max_short;
    if (sw<aspect*h) h=(int)(sw/aspect+.0001);
    /* Keep the guest usable on a transiently tiny surface. Only the final fit may downscale. */
    if (h<480) h=480;
    out.h=h & ~1;
    out.w=ds2_even(aspect*out.h);
    int64_t x=(int64_t)sw*out.h, y=(int64_t)sh*out.w;
    out.fit_w=x<=y?sw:(int)((y+out.h/2)/out.h);
    out.fit_h=x>=y?sh:(int)((x+out.w/2)/out.w);
    out.x=(sw-out.fit_w)/2;
    out.y=(sh-out.fit_h)/2;
    return out;
}
#endif
