package io.github.ds2port;

/** Normalized anchors shared by the launcher editor and the full-screen HUD. */
final class SomLayout {
    static final int RIG=0, STRIKE=1, USE=2, TK=3, ALT=4, AIM=5, CHARGE=6, MAG=7, SUIT=8, BAG=9,NAV=10,PAUSE=11;
    static final String[] NAMES={"RIG","近战","交互","念力","副功能","收起瞄准","静滞","弹药","补血","背包","指路","暂停"};
    static final String[] ITEMS={"","切割机","追踪步枪","引爆枪","标枪","脉冲步枪","线形枪","撕裂者","火焰喷射器","聚力枪","接触光束","铆钉枪","装备","装备"};
    static final int[] DPAD={1,4,8,2};
    static final int COUNT=NAMES.length;
    final float[] x=new float[COUNT],y=new float[COUNT];
    final float[] nx=new float[COUNT],ny=new float[COUNT];
    float w,h,u,l,t,r,b;
    SomLayout(){defaults();}
    void defaults(){for(int k=0;k<COUNT;k++){nx[k]=-1;ny[k]=-1;}if(w>0)place();}
    static float clip(float v,float lo,float hi){return Math.max(lo,Math.min(hi,v));}
    void fit(float width,float height,float left,float top,float right,float bottom){
        w=width;h=height;
        u=Math.min(w/15.8f,h/8.35f);
        l=left+.12f*u;t=top+.08f*u;r=w-right-.12f*u;b=h-bottom-.1f*u;
        u=Math.min(u,Math.min((r-l)/13.6f,(b-t)/6.5f));if(u<1)u=1;
        place();
    }
    void place(){
        float a=w*.5f; // Center of the actual game viewport, independent of notches.
        assign(RIG,r-.77f*u,t+.78f*u);
        assign(STRIKE,l+.81f*u,t+1.25f*u);
        assign(USE,r-1.05f*u,b-1.03f*u);
        assign(TK,r-2.5f*u,b-1.44f*u);
        assign(ALT,r-.93f*u,b-2.56f*u);
        assign(AIM,r-2.24f*u,b-2.92f*u);
        assign(CHARGE,a-h*.55f,h*.78f);
        assign(MAG,a-h*.105f,h*.727f);
        assign(SUIT,a-h*.445f,h*.59f);
        assign(BAG,l+2.39f*u,t+.72f*u);assign(NAV,l+4.05f*u,t+.72f*u);
        assign(PAUSE,l+.81f*u,t+.72f*u);
    }
    void assign(int k,float dx,float dy){
        float x0=nx[k]>=0?w*nx[k]:dx,y0=ny[k]>=0?h*ny[k]:dy;
        float half=k>=BAG?.73f:.58f;
        x[k]=clip(x0,l+u*half,r-u*half);
        y[k]=clip(y0,t+u*(k==STRIKE?1.18f:.58f),b-u*.58f);
    }
    void change(int k,float cx,float cy){nx[k]=clip(cx/w,0,1);ny[k]=clip(cy/h,0,1);place();}
    boolean custom(int k){return nx[k]>=0;}
    float cardX(int n){return x[RIG]+hx(RIG)*(n==0?3.62f:1.53f)*u;}
    float cardY(int n){return y[RIG]+(n==2?hy(RIG)*1.08f*u:0);}
    int overlaps(int k){
        if(k==RIG||k>=BAG)for(int j=BAG;j<=PAUSE;j++)for(int n=0;n<3;n++)
            if(Math.abs(cardX(n)-x[j])<1.65f*u&&Math.abs(cardY(n)-y[j])<.95f*u)return j;
        if(k==RIG||k>=BAG)if(Math.abs(x[k]-w/2)<1.60f*u&&Math.abs(y[k]-(b-.64f*u))<1.03f*u)return k;
        for(int i=0;i<COUNT;i++){
            if(i==k||((i>=BAG&&k!=RIG&&k<BAG)||(k>=BAG&&i!=RIG&&i<BAG)))continue;
            if(Math.abs(x[k]-x[i])<(i>=BAG||k>=BAG?1.36f:.96f)*u&&Math.abs(y[k]-y[i])<.92f*u)return i;
        }return -1;
    }
    boolean in(int k,float px,float py){return Math.abs(px-x[k])<u*(k>=BAG?.73f:.58f)&&Math.abs(py-y[k])<u*.56f;}
    static int fan(float dx,float dy,float unit){
        if(Math.hypot(dx,dy)<.72f*unit)return -1;
        double a=Math.toDegrees(Math.atan2(dy,dx));
        return a< -15||a>105?-1:Math.min(3,Math.max(0,(int)Math.round(a/30)));
    }
    int hx(int key){return x[key]<w/2?1:-1;}
    int hy(int key){return y[key]<h/2?1:-1;}
    int sector(int key,float dx,float dy){return fan(hx(key)*dx,hy(key)*dy,u);}
    float reach(int key){return Math.min(3.5f*u,(hy(key)>0?b-y[key]:y[key]-t)-.54f*u);}
    float fanX(int key,int i){return clip(x[key]+hx(key)*reach(key)*(float)Math.cos(i*Math.PI/6),l+.98f*u,r-.98f*u);}
    float fanY(int key,int i){return y[key]+hy(key)*reach(key)*(float)Math.sin(i*Math.PI/6);}
    int item(int[] state,int i){int id=state[8+i*2];return id>0&&id<ITEMS.length?id:0;}
    static boolean toggle(int type){return type==1||type==2;}
    static int swipe(float dx,float dy,float threshold){
        if(Math.abs(dy)<threshold||Math.abs(dy)<1.45f*Math.abs(dx))return 0;
        return dy<0?1:2;
    }
    int[] others(int[] data){
        int[] which={-1,-1,-1};int n=0;
        for(int i=0;i<4&&n<3;i++)if(i+1!=data[16]&&item(data,i)>0)which[n++]=i;
        return which;
    }
}
