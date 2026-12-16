#include <stdio.h>
#include <string.h>
static unsigned rv(unsigned p){unsigned v=0;if(p>=0x10000 && p<0xfffffff0 && void_vm_readable(p,4)) memcpy(&v,GPTR(p),4);return v;}
static void itemFields(unsigned obj,int first,int last,const char *name,int filter){
 char msg[680];int z=0;
 for(int i=first;i<last;i+=4){
   unsigned val=rv(obj+i);
   if(!val || (filter&&val>10000))continue;
   z+=snprintf(msg+z,sizeof msg-z," %x:%x",i,val);
   if(z>500){void_log("[r39p] %s %s",name,msg);z=0;}
 }
 if(z)void_log("[r39p] %s %s",name,msg);
}
static void probeItem(unsigned g){
 unsigned t=rv(g),cfg=rv(g+12);
 void_log("[r39p] active id=%x class=%x type=%x cat=%x data=%x flags=%x",g,t,rv(t+16),rv(cfg+0x1cc),cfg,rv(g+0x310));
 itemFields(g,0x2f0,0x540,"counts",1);
 itemFields(g,0x310,0x3b0,"meter",0);
}
void som_tick(unsigned a,unsigned ip) {
 static const unsigned vt[]={0x1b27bc4,0x1b27fb8,0x1b26900,0x1b26c60,0x1b2737c,0x1b27298,0x1b29158,0x1b73b04,0x1b27e1c,0x1b5e360,0x1b29188,0x1b28100,0x1b26c30,0x1b271d0,0x1b27568,0x1b2710c};
 if(!a)return;unsigned t=MEM32(a);
 int i;for(i=0;i<16&&t!=vt[i];i++){}
 if(i>=16)return;
 static __thread unsigned old[16],last[16],num[16],prevgun,prevp;
 static __thread uint64_t until;
 unsigned state=MEM32(a+12),p=MEM32(a+0x50);
 if(!p||p<0x10000||MEM32(a+0x48)!=p+16)return;
 if((!old[i]||old[i]!=a||last[i]!=state)&&num[i]++<26){
  old[i]=a;last[i]=state;void_log("[r39p] sm=%d state=%x ip=%x player=%x",i,state,ip,p);
 }
 if(i>0&&i!=3&&i!=14&&i!=15&&i!=11)return;
 uint64_t now=void_monotonic_ns();
 if(now<until)return;
 until=now+500000000ull;
 if(!void_vm_readable(p,0x1754))return;
 unsigned q=rv(p+0xcec),bag=rv(p+0x1750);
 unsigned g=q?q-16:0;
 void_log("[r39p] player=%x g=%x bag=%x flags=%x,%x,%x,%x state=%d:%x",p,g,bag,rv(p+0x298),rv(p+0x29c),rv(p+0x444),rv(p+0x4d0),i,state);
 if(!g || !void_vm_readable(g,0x400))return;
 if(prevgun==g&&prevp==p)return;
 prevgun=g;prevp=p;probeItem(g);
 unsigned ref=rv(g+20);
 for(int j=0;j<38&&ref>=0x10000&&rv(ref)==g+16;j++){
   void_log("[r39p] equipped ref=%x inplayer=%x inUI=%x",ref,ref-p,ref-bag);
   ref=rv(ref+4);
 }
 for(int j=0x400;j<0x1754;j+=4){
    unsigned e=rv(p+j);if(e==g||e==q)void_log("[r39p] current offset=%x",j);
 }
 itemFields(p,0xcc0,0xd44,"activeSet",0);
}
