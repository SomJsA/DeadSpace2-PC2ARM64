/* Read the live player's own item table exclusively on the guest transition thread.
   No guest pointers are retained by the UI. XInput bit order is U,L,R,D. */
#include <pthread.h>
#include <string.h>
static pthread_mutex_t som_mutex=PTHREAD_MUTEX_INITIALIZER;
enum { SOM_N=220 };
static unsigned som_last[SOM_N];
static uint64_t som_stamp;
static int som_type(unsigned t){
    switch(t){
      case 0x1b515d8:return 1; // cutter
      case 0x1b73780:return 2; // zoom
      case 0x1b53100:return 3;
      case 0x1b50d98:return 4;
      case 0x1b51a00:return 5;
      case 0x1b511b8:return 6;
      case 0x1b521c8:return 7;
      case 0x1b53520:return 8;
      case 0x1b53948:return 9;
      case 0x1b52ce0:return 10;
      case 0x1b78a78:return 11;
      case 0x1b52580:return 12;
      case 0x1b50660:return 13;
      default:return 0;
    }
}
static int som_range(unsigned v,unsigned len){
   return v>=0x10000u&&v<0xffffffffu-len&&!(v&3)&&void_vm_readable(v,len);
}
void som_read(unsigned out[SOM_N]){
    pthread_mutex_lock(&som_mutex);
    memcpy(out,som_last,sizeof som_last);
    uint64_t age=void_monotonic_ns()-som_stamp;
    pthread_mutex_unlock(&som_mutex);
    if(age>480000000ull)memset(out,0,SOM_N*4);
}
static int som_machine(unsigned t) {
    switch(t) {
     case 0x1b27568: return 1; // logical
     case 0x1b2710c: return 2; // idle
     case 0x1b27fb8: return 3;
     case 0x1b28100: return 4;
     case 0x1b29188: return 5;
     case 0x1b5e360: return 6;
     case 0x1b27e1c: return 7;
     case 0x1b26900: return 8;
     case 0x1b26c30: return 9;
     case 0x1b73b04: return 10;
     default:return 0;
    }
}
/* Use the same per-item ammo key and stack counts as Player::CountSpareAmmo.
   Short reads and non-equipped items cannot become slots. */
static unsigned som_stat(unsigned p){
    unsigned map=MEM32(p+0x44),list=MEM32(p+0x48);
    if(!som_range(map,280)||!som_range(list,4))return 0;
    unsigned col=MEM8(0x20a4252),idx=MEM8(map+12+col);
    if(idx==255||!som_range(list,idx*4+4))return 0;
    unsigned s=MEM32(list+4*idx);
    return som_range(s,0x100)?s:0;
}
static unsigned som_fixed(unsigned raw){
    float f;memcpy(&f,&raw,4);
    return f>=0&&f<100000?(unsigned)(f*1000+.5f):0;
}
static void som_inventory(unsigned *r,unsigned p){
    unsigned ammo[4]={0},vec=MEM32(p+0xc08),n=MEM32(p+0xc0c);
    if(n>=1&&n<=64&&som_range(vec,12*(n>4?4:n))){
      for(unsigned j=0;j<4&&j<n;j++){
        unsigned ref=MEM32(vec+4+12*j);
        if(!ref||!som_range(ref-16,0x3a0))continue;
        unsigned item=ref-16,kind=som_type(MEM32(item));
        if(!kind||(MEM32(item+0x310)&8))continue;
        unsigned cfg=MEM32(item+12);
        if(som_range(cfg,0x304))ammo[j]=MEM32(cfg+0x300);
        r[8+2*j]=kind;r[9+2*j]=r[20+j]=MEM32(item+0x39c);
        if(MEM32(p+0xcec)==ref)r[16]=j+1;
      }
    }
    vec=MEM32(p+0xbd4); n=MEM32(p+0xbd8);
    if(n&&n<=96&&som_range(vec,n*12)){
      for(unsigned j=0;j<n;j++){
        unsigned ref=MEM32(vec+4+12*j);
        if(!ref||!som_range(ref-16,0x264))continue;
        unsigned item=ref-16,kind=MEM32(item),cfg=MEM32(item+12),count=MEM32(item+0x260);
        if(count>1000000u||!som_range(cfg,0x344))continue;
        if(kind==0x1b4f908){
          unsigned key=MEM32(cfg+0x2f0);
          for(int z=0;z<4;z++)if(ammo[z]&&ammo[z]==key)r[9+2*z]+=count;
        }else if(kind==0x1b4f1b8){
          if(som_fixed(MEM32(cfg+0x340)))r[28]+=count;
          if(som_fixed(MEM32(cfg+0x334)))r[29]+=count;
        }
      }
    }
    unsigned s=som_stat(p);
    if(s) {
      r[24]=som_fixed(MEM32(s+0xe4));r[25]=som_fixed(MEM32(s+0xe8));
      r[26]=som_fixed(MEM32(s+0xf0));r[27]=som_fixed(MEM32(s+0xf4));
    }
}
/* Small, owned copies of the focus and its directional links only.
   A single GUI read must never follow guest pointers or drive a purchase. */
enum { SOM_EXTRA = SOM_N - 32, SOM_HEADER = 8, SOM_NODE = 6, SOM_MAX = 30 };
static unsigned som_list_size(unsigned inventory){
    unsigned n=MEM32(inventory+8),items=MEM32(inventory+4),used=0;
    if(!n||n>4096)return 0;
    if(!(MEM8(inventory+0x30)&2))return n;
    if(!som_range(items,n*12))return 0;
    for(unsigned i=0;i<n;++i){
        unsigned item=MEM32(items+i*12+4);
        if(item&&item!=16)++used;
    }
    return used;
}
static void som_station(unsigned *v,unsigned a,int m){
    memset(v,0,sizeof(unsigned)*SOM_EXTRA);
    if(!som_range(a,m==5?0x12a4:0xb28))return;
    v[0]=MEM32(a+12);
    if(m==6){
        /* PlayerStoreSM uses (top+row)*columns+column, separately for each tab. */
        unsigned tab=MEM32(a+0xb00),ref=MEM32(a+0xaf8);
        if(tab>=3||ref<16||!som_range(ref-16,16))return;
        unsigned cfg=MEM32(ref-4),offset=a+0xb04+tab*12;
        if(!som_range(cfg,0x91c))return;
        v[1]=tab;v[2]=MEM32(offset);v[3]=MEM32(offset+4);v[4]=MEM32(offset+8);
        v[5]=MEM32(cfg+0x914);v[6]=MEM32(cfg+0x910);v[7]=1;
        unsigned player=MEM32(a+0x50);
        if(!som_range(player,0xcb0))return;
        if(tab==0)v[8]=MEM32(player+0xca8);
        else if(tab==1){
           unsigned bag=som_list_size(player+0xbd0),gear=som_list_size(player+0xc04);
           v[8]=bag+gear;
        }else v[8]=som_list_size(player+0xc38);
        return;
    }
    /* PlayerUpgradeMainSM. The highlighted entry has its own directed graph.
       0x1c..0x28 are the real navigation links. 0x0c..0x18 have different semantics. */
    unsigned row=MEM32(a+0x12a0),count=MEM32(a+0xb28);
    if(row>=count||count>SOM_MAX)return;
    v[1]=row;v[2]=count;v[7]=1;
    unsigned tree=MEM32(a+0x60+row*0x5c),cursor=MEM32(a+0x129c);
    if(!cursor||!som_range(tree,0x174))return;
    unsigned n=MEM32(tree+0x170);
    if(n==0||n>SOM_MAX)return;
    unsigned node[SOM_MAX],id[SOM_MAX],at=0;
    for(unsigned i=0;i<n;i++){
        unsigned obj=MEM32(tree+4+i*4);
        if(!som_range(obj,0x2c))return;
        node[i]=obj;id[i]=MEM32(obj);
        if(!id[i])return;
        if(obj==cursor)at=i+1;
    }
    if(!at)return;
    for(unsigned i=0;i<n;i++){
        unsigned *out=v+SOM_HEADER+SOM_NODE*i;
        out[0]=MEM32(node[i]+4);out[1]=MEM32(node[i]+8);
        for(unsigned d=0;d<4;d++){
            unsigned target=MEM32(node[i]+0x1c+d*4);
            if(!target)continue;
            for(unsigned j=0;j<n;j++)if(target==id[j]){out[2+d]=j+1;break;}
        }
    }
    v[3]=at;v[4]=n;
}

void som_tick(unsigned a,unsigned ip) {
    if(!a)return;
    int m=som_machine(MEM32(a));
    if(!m)return;
    unsigned p=MEM32(a+0x50);
    if(!p||p<0x10000||MEM32(a+0x48)!=p+16)return;
    uint64_t now=void_monotonic_ns();
    static __thread struct {
      uint64_t time[11],next;
      unsigned player,held,lastState[11],cursor,capacity,station[SOM_EXTRA],facility;
      uint64_t sampled;
    } obs;
    if(obs.player!=p){memset(&obs,0,sizeof obs);obs.player=p;}
    obs.time[m]=now;
    obs.lastState[m]=MEM32(a+12);
    if(m==3)obs.held=MEM32(a+0xc0)!=0;
    if(m==4){
        /* PlayerMX9InventorySM. Keep its selected item, not an estimate from what
           part of the hologram is lit. Ordinal is 1-based. Negative = gear. */
        obs.cursor=obs.capacity=0;
        if(som_range(a,0x1f0)){
            unsigned table=MEM32(a+0x1c8),row=MEM32(a+0x1b8),col=MEM32(a+0x1bc);
            unsigned area=MEM32(a+0x60),count=MEM32(a+0x1ec),slot=MEM32(a+0x1cc);
            if(som_range(table,8)&&MEM32(table+4)==5&&count>0&&count<=30){
                obs.capacity=count;
                if(area==0&&row<6&&col<5&&row*5+col<count)obs.cursor=1+row*5+col;
                if(area==1&&slot<4)obs.cursor=0u-(1+slot);
            }
        }
    }
    if((m==5||m==6)&&(m!=obs.facility||now>=obs.sampled)){
        obs.facility=m;obs.sampled=now+15000000ull;
        som_station(obs.station,a,m);
    }
    if(now<obs.next)return;
    obs.next=now+16000000ull;
    if(!som_range(p,0x1754))return;
    unsigned r[SOM_N]={0};
    #define FRESH(k) (obs.time[k]&&now-obs.time[k]<160000000ull)
    unsigned flags=MEM32(p+0x298);
    r[0]=1;r[1]=flags;r[2]=(flags&0x80)!=0;r[3]=FRESH(3)&&obs.held;
    r[4]=obs.facility&&FRESH(obs.facility)?obs.facility-3:FRESH(4)?1:0;
    if(r[4]>=2)memcpy(r+32,obs.station,sizeof obs.station);
    r[5]=FRESH(7);r[6]=MEM32(p+0x4d0);r[7]=FRESH(8);
    som_inventory(r,p);
    r[17]=MEM32(p+0x444);
    r[18]=FRESH(9)?obs.lastState[9]:0;
    r[19]=MEM32(p+0x29c);
    #undef FRESH
    if(r[4]==1){r[30]=obs.cursor;r[31]=obs.capacity;}
    static __thread unsigned prior[9];
    if(memcmp(prior,r+32,sizeof prior)){
        memcpy(prior,r+32,sizeof prior);
        void_log("[facility] panel=%u state=%u list=%u topOrSize=%u focus=%u colOrNodes=%u cols=%u rows=%u valid=%u extent=%u",r[4],r[32],r[33],r[34],r[35],r[36],r[37],r[38],r[39],r[40]);
    }
    static __thread unsigned oldFocus;
    if(oldFocus!=r[30]){
        oldFocus=r[30];
        void_log("[som] grid focus=%d capacity=%u",(int)r[30],r[31]);
    }
    static __thread unsigned prev;
    unsigned summary=(r[16]<<20)|(r[4]<<12)|(r[2]<<10)|(r[3]<<9)|(r[0]);
    if(summary!=prev){
        prev=summary;
        void_log("[som] current=%u eq=%u/%u,%u/%u,%u/%u,%u/%u screen=%u aim=%u link=%u vitals=%u/%u energy=%u/%u packs=%u/%u",r[16],r[8],r[9],r[10],r[11],r[12],r[13],r[14],r[15],r[4],r[2],r[3],r[24],r[25],r[26],r[27],r[28],r[29]);
    }
    pthread_mutex_lock(&som_mutex);
    memcpy(som_last,r,sizeof r);som_stamp=now;
    pthread_mutex_unlock(&som_mutex);
}
