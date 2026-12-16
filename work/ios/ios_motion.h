#pragma once
#include <math.h>
typedef struct { int x,y,sprint; } DS2Motion;
static inline DS2Motion ds2_stick(float x,float y,int sprint) {
    float radius=hypotf(x,y),travel=radius/1.2f;
    if(!(travel>.10f))return (DS2Motion){0};
    sprint=travel>=(sprint?.62f:.82f);
    float scale=32767.f*(sprint?1.f:.25f+.75f*(travel-.10f)/.72f)/radius;
    return (DS2Motion){(int)lroundf(x*scale),(int)lroundf(y*scale),sprint};
}
