/* Offline, game-data-free tests for the exact native observers used in the APK. */
#include <stdint.h>
#include <math.h>
#include <stdio.h>
#include <assert.h>
static unsigned memory[0x50000/4];
#define MEM32(addr) memory[(addr)/4]
#define MEM8(addr) (((unsigned char*)memory)[(addr)])
static uint64_t clock41=1000000000ull;
static int setting;
#define R34_fontScale 0
static int r34_get(unsigned id){return setting;}
static uint64_t void_monotonic_ns(void){return clock41;}
static int void_vm_readable(unsigned a,unsigned l){return a<sizeof memory&&l<=sizeof memory-a;}
#define void_log(...) ((void)0)
#include "som.inc"
enum {a=0x12000,p=0x19000,tree=0x1c000,cfg=0x1d000,nodes=0x22000};
static unsigned s[SOM_N];
static void step(int ms){
 clock41+=(uint64_t)ms*1000000;
 som_tick(a,0);
 if(pick_live){
    unsigned page=MEM32(a+12);
    unsigned transient=page==8?16:page+2;
    MEM32(a+12)=transient;
    som_direction(a,som_machine(MEM32(a)),page);
    assert(MEM32(a+12)==transient);
    MEM32(a+12)=page;
    som_tick(a,0);
 }
 som_read(s);
}
static void request(int id,int offset){assert(som_focus(s,id,offset));}
int main(void){
 MEM32(a+0x50)=p;MEM32(a+0x48)=p+16;
 /* The old UI duplicated 4 counts at 20..23. Context must not alias them. */
 MEM32(p+0xc08)=0x25000;MEM32(p+0xc0c)=4;
 for(int i=0;i<4;i++){
  unsigned item=0x35000+i*0x400;
  MEM32(0x25004+12*i)=item+16;
  MEM32(item)=0x1b53100;MEM32(item+0x39c)=66+i;
 }
 MEM32(p+0x404)=0x19110;MEM32(p+0x400)=0x17200; /* not GetNearbyUsable */
 MEM32(a)=0x1b27568;
 step(33);assert(s[0]&&s[9]==66&&s[11]==67&&s[20]==0&&s[21]==0);
 MEM32(p+0x3f8)=0x19010;MEM32(p+0x3f4)=0x17000;step(20);
 unsigned token=s[21];assert(token&&token!=67);
 step(20);assert(s[21]==token);MEM32(p+0x3f4)=0x17400;step(20);assert(s[21]&&s[21]!=token);
 MEM32(p+0x3f8)=0;step(20);assert(s[21]==0);
 MEM32(p+0x3f8)=16;step(20);assert(!s[21]); /* expired reference */
 MEM32(p+0x3f8)=0x19010;MEM32(p+0x298)=128;step(20);assert(!s[21]);
 MEM32(p+0x298)=0;step(20);assert(s[21]);
 MEM32(a)=0x1b29188;MEM32(a+12)=4;MEM32(a+0xb28)=6;MEM32(a+0x12a0)=1;
 step(33);assert(s[4]==2&&!s[21]&&s[20]&&s[33]==1&&s[20]!=66);
 request(5,0);clock41+=17000000;som_tick(a,0);som_read(s);
 assert(s[33]==1&&MEM32(a+0x12a0)==1&&pick_live);
 assert(!som_direction(a,6,8)&&!som_direction(a,5,11));
 assert(pick_source==4&&MEM32(a+0x12a0)==1);
 step(17);assert(s[33]==4&&s[32]==4&&!pick_live);
 assert(!som_direction(a,5,4));
 request(7,0);step(17);assert(s[33]==4);
 request(1,0);step(220);assert(s[33]==4);
 request(3,0);som_focus(NULL,0,0);step(17);assert(s[33]==4);
 request(2,0);MEM32(a+12)=11;MEM32(a+0x60+4*0x5c)=tree;
 MEM32(tree+0x170)=18;MEM32(a+0x129c)=nodes;
 for(int k=0;k<18;k++){
   unsigned ptr=nodes+0x30*k;MEM32(tree+4+k*4)=ptr;
   MEM32(ptr)=0x4000+k;MEM32(ptr+4)=k%8;MEM32(ptr+8)=k/8;
 }
 step(17);assert(s[33]==4&&s[35]==1&&s[36]==18);
 for(int i=1;i<=18;i++)for(int j=1;j<=18;j++){
   request(i,0);step(17);assert(s[35]==i);
   request(j,0);step(17);assert(s[35]==j&&MEM32(a+0x129c)==nodes+0x30*(j-1));
 }
 request(5,0);MEM32(a+12)=28;step(17);assert(MEM32(a+0x129c)==nodes+0x30*17);
 MEM32(a)=0x1b5e360;MEM32(a+12)=8;MEM32(a+0xaf8)=0x18010;
 MEM32(0x1800c)=cfg;MEM32(cfg+0x914)=6;MEM32(cfg+0x910)=3;MEM32(p+0xca8)=16;
 MEM32(a+0xb00)=0;MEM32(a+0xb04)=MEM32(a+0xb08)=MEM32(a+0xb0c)=0;
 step(25);assert(s[4]==3&&s[40]==16);
 for(int i=1;i<=16;++i){
  request(i,0);step(17);assert(s[35]*6+s[36]+1==i);
 }
 request(18,0);step(17);assert(s[35]==2&&s[36]==3);
 MEM32(p+0xca8)=31;step(17);request(19,1);MEM32(a+12)=14;
 assert(!som_direction(a,5,4)&&som_direction(a,6,8)&&!som_direction(a,6,8));
 assert(MEM32(a+12)==14);MEM32(a+12)=8;step(17);
 assert(s[34]==1&&s[35]==2&&s[36]==0);
 request(11,0);MEM32(a+12)=16;assert(som_direction(a,6,8));
 MEM32(a+12)=8;step(17);assert(s[34]==0&&s[35]==1&&s[36]==4);
 request(3,0);MEM32(a+0xb00)=1;MEM32(p+0xbd8)=25;step(17);
 assert(s[33]==1&&s[34]==0&&s[35]==0&&s[36]==0&&s[40]==29);
 MEM32(p+0xbd8)=0;MEM32(p+0xc0c)=0;step(17);assert(s[40]==0);
 MEM32(p+0xbd8)=29;step(17);request(28,2);step(17);
 assert(s[34]==2&&s[35]==2&&s[36]==3);
 request(29,3);step(17);assert(s[34]==2&&s[36]==3);
 request(1,0);MEM32(a+12)=15;step(17);assert(s[34]==2&&s[36]==3);
 assert(!som_font_enabled()&&som_font_apply(.92f,0)==.92f);
 int scales[]={100,110,125,150,175};
 for(int i=0;i<5;i++){
  setting=scales[i];assert(som_font_enabled());
  for(int j=0;j<4;j++)assert(fabsf(som_font_apply(1.5f,j)-1.5f*setting/100.f)<.00001f);
 }
 puts("PASS native context, invalidation, timeout, direct list, 324 node pairs, 16 items, scroll, popups, four font sites");
 return 0;
}
