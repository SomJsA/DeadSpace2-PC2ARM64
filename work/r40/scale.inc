/* Width/height multiplier, applied after the original smart resolution choice.
 * Keep a bounded footprint on wide tablets. A request never lowers the base plan. */
static int r36_mode,r36_scale,r36_w,r36_h;
int r36_get(int key){
    switch(key){
    case 0:return r36_mode;
    case 1:return r36_scale;
    case 2:return r34_get(R34_sharpen);
    case 3:return r36_w;
    case 4:return r36_h;
    default:return 0;
    }
}
static void r36_select(void){
    r36_w=r34_w; r36_h=r34_h;
    r36_mode=r34_values[R34_fxaa];
    r34_values[R34_fxaa]=(r36_mode==1);
    const int steps[]={200,150,125,100};
    const int requested=r34_get(R34_supersample);
    r36_scale=100;
    for(int i=0;i<3;i++){
        int s=steps[i];if(s>requested)continue;
        int w=2*((r36_w*s+100)/200),h=2*((r36_h*s+100)/200);
        if(w>5120 || h>2560 || (long long)w*h>11059200)continue;
        r34_w=w;r34_h=h;r36_scale=s;break;
    }
    void_log("[r36] base=%dx%d request=%d scale=%d render=%dx%d aa=%d sharpen=%d",
        r36_w,r36_h,requested,r36_scale,r34_w,r34_h,r36_mode,r34_get(R34_sharpen));
}
