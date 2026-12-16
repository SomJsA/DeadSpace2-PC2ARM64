/* Exercise the exact generated native settings code, independent of the APK. */
#include <assert.h>
#include <math.h>
#define void_log(...) ((void)0)
#include "r34_profile.inc"
static void one(int cap,int hz,int vs,int automatic) {
    r34_ready=0;
    int values[R34_N];
    memcpy(values,r34_default,sizeof values);
    values[R34_resolution]=1080;
    values[R34_fps]=cap;
    values[R34_autoRefresh]=automatic;
    values[R34_vsync]=vs;
    values[R34_supersample]=200;
    assert(!r38_set_adapter(30) && !r38_set_adapter(45) && !r38_set_adapter(241));
    assert(r38_set_adapter(hz));
    assert(!r34_apply(values,R34_N-1) && r34_apply(values,R34_N));
    assert(r34_start(2376,1080));
    assert(!r38_set_adapter(hz));
    assert(r38_adapter_hz()==hz && r38_vsync()==vs);
    assert(r34_w==4752 && r34_h==2160);
    assert(r34_locked("Window.Hz",999)==hz && r34_locked("Window.VSync",999)==vs);
    assert(r34_locked("other",999)==999 && atoi(getenv("VOID_FPS_LIMIT"))==cap);
    char want[112];
    snprintf(want,sizeof want,"Window.Hz = %d\r\nWindow.VSync = %s\r\n",hz,vs?"true":"false");
    assert(strstr(r34_config,want));
    for(int src_hz=60;src_hz<=240;src_hz+=30){
        double ms=1000.0/src_hz;
        assert(fabs(r34_interval(2,ms)*cap-1000.0)<1e-8);
        assert(r34_interval(1,ms)==ms && r34_interval(3,ms)==3*ms);
        assert(r34_interval(2,0)==0);
    }
}
int main(void){
    assert(R34_N==33 && r34_default[R34_autoRefresh]==1 && r34_default[R34_vsync]==1 && r34_default[R34_fps]==30);
    int values[R34_N];memcpy(values,r34_default,sizeof values);
    values[R34_fps]=91;assert(!r34_apply(values,R34_N));
    assert(r34_interval(2,16.5)==33);
    int caps[]={30,45,60,90,120};
    int modes[]={60,90,120,144,240};
    for(int i=0;i<5;i++)for(int j=0;j<5;j++)for(int a=0;a<=1;a++)for(int v=0;v<=1;v++)one(caps[i],modes[j],v,a);
    puts("PASS native profile. 100 combinations, 7 input clocks; 2x resolve size, config lock and both VSync flags.");
    return 0;
}
