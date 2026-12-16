#include <assert.h>
#include <stdio.h>
#include "../../ext/android-win32-d3d9-host/host/ds2_swipe.h"
int main(void) {
    ds2_swipe s={0};
    int16_t x=0,y=0;
    uint64_t t=1000000000;
    assert(!ds2_swipe_read(&s,t,&x,&y));
    ds2_swipe_add(&s,t+1,.01f,-.005f);
    ds2_swipe_add(&s,t+2,.01f,-.005f);
    assert(ds2_swipe_read(&s,t+33000000,&x,&y) && x>9000 && y<0);
    int first=x;
    x=y=0;
    assert(ds2_swipe_read(&s,t+66000000,&x,&y) && !x && !y);
    assert(!ds2_swipe_read(&s,t+99000000,&x,&y));
    ds2_swipe_add(&s,t+100000000,.04f,-.02f);
    assert(ds2_swipe_read(&s,t+165000000,&x,&y) && x==first);
    ds2_swipe_add(&s,t+166000000,-.9f,.9f);
    x=y=0;
    assert(ds2_swipe_read(&s,t+190000000,&x,&y) && x==-y && x< -23000);
    ds2_swipe_add(&s,t+200000000,1.f,1.f);
    x=y=0;
    ds2_swipe_read(&s,t+400000000,&x,&y);
    assert(!x && !y);
    ds2_swipe_add(&s,t+410000000,-1.f,-1.f);
    x=2000;
    ds2_swipe_read(&s,t+420000000,&x,&y);
    assert(x==2000 && !y);
    puts("OK swipe deltas, idle, time scaling, saturation, stale samples and physical stick priority");
    return 0;
}
