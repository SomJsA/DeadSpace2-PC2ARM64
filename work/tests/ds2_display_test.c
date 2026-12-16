/* Compile as C11 on desktop. Output rows are geometry predictions, never device timings. */
#include "../core/ds2_smart_display.h"
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <assert.h>
static int check(int w,int h,int wide,int narrow,int edge) {
    ds2_display_plan p=ds2_display(w,h,edge,wide,narrow);
    assert(p.w%2==0 && p.h%2==0 && p.h>=480 && p.h<=edge);
    assert(p.x>=0 && p.y>=0 && p.x*2+p.fit_w<=w && p.y*2+p.fit_h<=h);
    assert(p.fit_w==w || p.fit_h==h);
    assert(w-p.x*2-p.fit_w<=1 && h-p.y*2-p.fit_h<=1);
    assert(llabs((long long)p.fit_w*p.h-(long long)p.fit_h*p.w)*2<=p.w);
    assert(p.w>=p.h && p.w<=2400);
    return 1;
}
int main(int argc,char **argv) {
    int wide=argc>1?atoi(argv[1]):1,narrow=argc>2?atoi(argv[2]):1;
    const int sizes[][2]={{960,540},{1280,720},{1334,750},{1920,1080},{2160,1080},{2376,1080},
        {2400,1080},{2532,1170},{2796,1290},{2560,1600},{2048,1536},{2266,1488},
        {2208,1840},{2520,1080},{3120,1440},{3840,2160},{2560,1080},{800,450}};
    assert(ds2_display(0,0,720,1,1).w==1280);
    assert(ds2_display(2376,1080,720,1,1).w==1584);
    assert(ds2_display(2376,1080,720,0,0).x==228);
    assert(ds2_display(2048,1536,720,1,1).w==960);
    assert(ds2_display(2048,1536,720,0,0).y==192);
    unsigned count=0;
    int tiers[]={540,720,900,1080};
    for(int w=320;w<=8192;w+=19)
      for(int h=180;h<=w;h+=17)
        for(int i=0;i<4;i++)
          for(int mode=0;mode<4;mode++)count+=check(w,h,mode&1,mode&2,tiers[i]);
    fprintf(stderr,"%u viewport checks passed\n",count);
    puts("source,target,fit,left,top,right,bottom,coverage_pct");
    for(unsigned i=0;i<sizeof sizes/sizeof sizes[0];i++) {
        int w=sizes[i][0], h=sizes[i][1];
        ds2_display_plan p=ds2_display(w,h,720,wide,narrow);
        printf("%dx%d,%dx%d,%dx%d,%d,%d,%d,%d,%.2f\n",w,h,p.w,p.h,p.fit_w,p.fit_h,p.x,p.y,
            w-p.x-p.fit_w,h-p.y-p.fit_h,100.*p.fit_w*p.fit_h/w/h);
    }
    return 0;
}
