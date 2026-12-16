/* Measure the actual R32 swipe mapping before the game consumes it.
   Only synthetic deltas, no device or game input. */
#include "../../ext/android-win32-d3d9-host/host/ds2_swipe.h"
#include <stdio.h>
#include <assert.h>
static uint64_t time_of(int n,int hz){
    return 1000000000ull+((uint64_t)n*1000000000ull)/(uint64_t)hz;
}
static int run(int sample,int poll,int pixels,int rounding){
    ds2_swipe s={0};
    int16_t x=0,y=0;
    ds2_swipe_read(&s,time_of(0,poll),&x,&y);
    int count=0,events=0;
    float last=0;
    double sum=0;
    for(int i=1;i<=poll;i++){
        while(events<sample && time_of(events+1,sample)<=time_of(i,poll)){
            ++events;
            float point=(float)pixels*events/sample;
            if(rounding)point=roundf(point);
            if(point!=last)ds2_swipe_add(&s,time_of(events,sample),(point-last)/1080.f,0);
            last=point;
        }
        x=y=0;
        ds2_swipe_read(&s,time_of(i,poll),&x,&y);
        assert(x>=0 && y==0);
        if(x)++count;
        sum+=x/32767.;
    }
    x=y=0;
    ds2_swipe_read(&s,time_of(poll+1,poll),&x,&y);
    assert(x==0 && y==0 && events==sample && last==pixels);
    printf("%d,%d,%d,%s,%d,%.6f,%d\n",sample,poll,pixels,rounding?"integer":"fractional",count,sum/poll,x);
    return count;
}
int main(void){
    puts("events_hz,poll_hz,travel_px_per_second,coordinates,nonzero_polls,mean_normalized_x,next_poll_x");
    const int hz[]={30,60,90,120};
    const int speeds[]={20,40,324};
    for(int i=0;i<4;i++)for(int j=0;j<4;j++)for(int k=0;k<3;k++)for(int q=0;q<2;q++){
        int count=run(hz[i],hz[j],speeds[k],q);
        if(!q && hz[i]==120 && speeds[k]==20 && hz[j]==30)assert(count==30);
        if(!q && hz[i]==120 && speeds[k]==20 && hz[j]==60)assert(count==0);
    }
    return 0;
}