#pragma once
#include <stdbool.h>

// The renderer owns the capture. Coordinates use the top-left game surface.
void ds2_touch_meter_enable(unsigned mask);
bool ds2_touch_meter_get(bool energy,float *x,float *y);
void ds2_touch_meter_capture(unsigned framebuffer,int width,int height);