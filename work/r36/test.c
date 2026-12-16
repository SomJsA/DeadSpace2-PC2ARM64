/* Host-only. Directly tests the generated profile linked into the Android build. */
#include <assert.h>
#include <math.h>
#define void_log(...) ((void)0)
#include "r34_profile.inc"
static void check_scale(int w,int h,int cap,int ss,int aa,int sharp,int wantw,int wanth,int actual){
    int v[R34_N];memcpy(v,r34_default,sizeof v);r34_ready=0;
    v[R34_resolution]=cap;v[R34_supersample]=ss;v[R34_fxaa]=aa;v[R34_sharpen]=sharp;
    assert(r34_apply(v,R34_N));assert(r34_start(w,h));
    assert(r36_get(1)==actual && r36_get(0)==aa && r36_get(2)==sharp);
    assert(r34_w==wantw && r34_h==wanth);
    assert((int)ds2_game_dimension(1,0)==wantw && (int)ds2_game_dimension(1,1)==wanth);
    assert(atoi(getenv("VOID_RENDER_WIDTH"))==wantw && atoi(getenv("VOID_RENDER_HEIGHT"))==wanth);
    assert(atoi(getenv("VOID_FPS_LIMIT"))==30);
    assert(r34_fxaa_enabled()==(aa==1) && r34_locked("QualityOptions.EdgeAA",99)==(aa==1));
    assert(strstr(r34_config,aa==1?"EdgeAA = true":"EdgeAA = false"));
    unsigned char quality[24];r34_lock_quality(quality);
    assert(quality[3]==(aa==1) && !r34_apply(v,R34_N));
    if(actual!=100)assert(wantw<=5120 && wanth<=2560 && wantw*wanth<=11059200);
    assert(r36_get(3)<=wantw && r36_get(4)<=wanth);
}
int main(void){
    assert(R34_N==31 && R34_supersample==29 && R34_sharpen==30);
    assert(r34_default[R34_fxaa]==1&&r34_default[R34_sharpen]==0&&r34_default[R34_supersample]==100);
    const int scale[4]={100,125,150,200};
    const int sharp[4]={0,25,50,75};
    int count=0;
    for(int i=0;i<4;i++)for(int a=0;a<3;a++)for(int j=0;j<4;j++){
        int s=scale[i];
        check_scale(2376,1080,1080,s,a,sharp[j],(2376*s)/100,(1080*s)/100,s);count++;
    }
    check_scale(2376,1080,720,200,1,25,3168,1440,200);
    check_scale(1440,1080,720,150,2,50,1440,1080,150);
    check_scale(3200,1440,0,200,2,25,4800,2160,150);
    check_scale(3840,2160,0,200,2,0,3840,2160,100);
    check_scale(1335,751,0,100,0,0,1335,751,100);
    assert(!r34_valid(R34_fxaa,3)&&!r34_valid(R34_sharpen,100)&&!r34_valid(R34_supersample,0));
    printf("PASS %d display combinations, 5 geometry and fallback cases, FXAA/EdgeAA mutually consistent.\n",count);
}