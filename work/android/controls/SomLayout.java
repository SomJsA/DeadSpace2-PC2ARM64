package io.github.ds2port;

/** Normalized anchors shared by the launcher editor and the full-screen HUD. */
final class SomLayout {
    static final int RIG=0, STRIKE=1, USE=2, TK=3, ALT=4, AIM=5, CHARGE=6, MAG=7, SUIT=8, BAG=9,NAV=10,PAUSE=11, FIRE=12, STASIS=13, RELOAD=14;
    static final String[] NAMES={"RIG","近战","交互","念力","副功能","收起瞄准","静滞","弹药","补血","背包","指路","暂停","开火","静滞键","换弹键"};
    static final String[] IDS={"rig","strike","use","tk","alt","exitAim","gauge","ammo","heal","bag","nav","pause","fire","stasis","reload"};
    static final String[] ACTIONS={"取消","交互","背包","踩踏","补血","静滞","换弹","念力","指路","暂停","出拳","起飞/落地"};
    // Aim values use a steeper camera curve in SomPad. 200% is about 3x the
    // previous aimed speed at normal=100, while 250% and 300% go higher.
    static final int[] SPEEDS={40,50,65,75,85,100,115,125,150,175,200,250,300,350,400,500,
            600,750,900,1100,1300,1500,1750,2000,2250,2500};
    static final int[] SIZES={75,85,100,115,122,125,150};
    static final int[] ALPHAS={0,25,40,55,70,85,100};
    static final int RELOAD_SHOW=0,RELOAD_HIDE=1,RELOAD_OFF=2;
    static final int[] HOLDS={100,140,180,215,260,320};
    static final String[] ITEMS={"","切割机","追踪步枪","引爆枪","标枪","脉冲步枪","线形枪","撕裂者","火焰喷射器","聚力枪","接触光束","铆钉枪","装备","装备"};
    static final int[] DPAD={1,4,8,2};
    static final int COUNT=NAMES.length;
    final float[] x=new float[COUNT],y=new float[COUNT];
    final float[] nx=new float[COUNT],ny=new float[COUNT];
    float w,h,u,l,t,r,b;
    final int[] size=new int[COUNT],area=new int[COUNT],alpha=new int[COUNT];
    final boolean[] hidden=new boolean[COUNT];
    // tap, up, down, left, right, hold. Long-press interaction defaults to
    // the original L3 gravity transition and is available in both profiles.
    final int[] map={1,2,3,4,5,11};
    final boolean dv;
    boolean rigLocator,compactTop,edge,project,navAlways,pauseAlways,haptic,swipes,autoDisarm;
    boolean interactionDisarm,kinesisDisarm,gravityButton,recenterButton,flightVertical;
    int aimSpeed,holdMs,standbyMode;
    SomLayout(){this(false);}
    SomLayout(boolean dv){this.dv=dv;defaults();}
    String id(){return dv?"dv":"somjs";}
    String title(){return dv?"DV机的小巧思":"SomJs小巧思";}
    String name(int k){return k==STRIKE&&dv?"拳 / 开火":NAMES[k];}
    void defaults(){
        for(int k=0;k<COUNT;k++){
            nx[k]=-1;ny[k]=-1;size[k]=area[k]=alpha[k]=100;
            hidden[k]=k>=FIRE||(dv&&(k==TK||k==AIM));
        }
        // 122% × 122% is approximately 149% of the original area.
        area[MAG]=122;
        edge=navAlways=pauseAlways=dv;
        project=!dv;rigLocator=dv;compactTop=haptic=swipes=autoDisarm=true;
        gravityButton=recenterButton=true;flightVertical=false;standbyMode=RELOAD_SHOW;
        interactionDisarm=kinesisDisarm=true;aimSpeed=100;holdMs=215;
        for(int i=0;i<map.length;i++)map[i]=i==5?11:i+1;
        if(w>0)place();
    }
    int interactionAction(boolean floating,int gesture){
        if(floating)switch(gesture){
            case 1:return flightVertical?12:10;
            case 2:return flightVertical?13:3;
            case 3:return 6;
            case 4:return 5;
        }
        return map[gesture];
    }
    boolean inPanel(int k){return k>=BAG&&k<=PAUSE;}
    boolean always(int k){return k==NAV&&navAlways||k==PAUSE&&pauseAlways;}
    boolean visible(int k,boolean panel){
        return visibleInGame(k)&&(k==RIG||always(k)||inPanel(k)==panel);
    }
    boolean visibleInGame(int k){return !hidden[k]||k==MAG&&standbyMode!=RELOAD_OFF;}
    float unit(int k){return u*size[k]*.01f;}
    float hitUnit(int k){return unit(k)*area[k]*.01f;}
    boolean onEdge(float startX){return edge&&startX>=w*5f/6f;}
    static boolean canHeal(int[] v){return v[25]>0&&v[25]<v[24]&&v[29]>0&&v[3]==0;}
    static int direction(float dx,float dy,float u){
        if(Math.max(Math.abs(dx),Math.abs(dy))<.46f*u)return -1;
        if(Math.abs(dx)>Math.abs(dy)*1.2f)return dx<0?3:4;
        if(Math.abs(dy)>Math.abs(dx)*1.2f)return dy<0?1:2;
        return -1;
    }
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
        assign(STRIKE,l+.81f*u,t+(compactTop?.75f:1.25f)*u);
        // Keep the interaction cluster inside the right half. The old anchors
        // put the left/right utility cards against the edge and over the TK
        // button on narrow screens.
        assign(USE,r-2.0f*u,dv?t+2.26f*u:b-1.03f*u);
        assign(TK,r-4.15f*u,b-1.44f*u);
        assign(ALT,r-.93f*u,b-2.56f*u);
        assign(AIM,r-3.2f*u,b-2.92f*u);
        assign(CHARGE,a-h*.55f,h*.78f);
        assign(MAG,a-h*.105f,h*.727f);
        assign(SUIT,a-h*.445f,h*.59f);
        assign(BAG,l+2.39f*u,t+.72f*u);assign(NAV,l+4.05f*u,t+.72f*u);
        assign(PAUSE,pauseAlways?a+.94f*u:l+.81f*u,pauseAlways?b-.64f*u:t+.72f*u);
        assign(FIRE,r-4.12f*u,b-1.06f*u);
        assign(STASIS,r-3.73f*u,b-2.60f*u);
        assign(RELOAD,r-2.40f*u,b-4.05f*u);
    }
    void assign(int k,float dx,float dy){
        float x0=nx[k]>=0?w*nx[k]:dx,y0=ny[k]>=0?h*ny[k]:dy;
        float half=inPanel(k)?.73f:.58f, u=unit(k);
        x[k]=clip(x0,l+u*half,r-u*half);
        y[k]=clip(y0,t+u*(k==STRIKE?(compactTop?.62f:1.18f):.58f),b-u*.58f);
    }
    void change(int k,float cx,float cy){nx[k]=clip(cx/w,0,1);ny[k]=clip(cy/h,0,1);place();}
    boolean custom(int k){return nx[k]>=0;}
    float cardX(int n){return x[RIG]+hx(RIG)*(n==0?3.62f:1.53f)*u;}
    float cardY(int n){return y[RIG]+(n==2?hy(RIG)*1.08f*u:0);}
    float fullX(){return pauseAlways?r-1.35f*u:w/2;}
    int overlaps(int k){
        if(!visibleInGame(k))return -1;
        if(visible(k,true)){
            for(int j=BAG;j<=PAUSE;j++)if(!hidden[j])for(int n=0;n<3;n++)
                if(Math.abs(cardX(n)-x[j])<.96f*u+.70f*unit(j)&&Math.abs(cardY(n)-y[j])<.46f*(u+unit(j)))return j;
            if(Math.abs(x[k]-fullX())<1.60f*u&&Math.abs(y[k]-(b-.64f*u))<1.03f*u)return k;
        }
        for(int i=0;i<COUNT;i++){
            if(i==k||!(visible(k,false)&&visible(i,false)||visible(k,true)&&visible(i,true)))continue;
            float hw=(inPanel(k)?.67f:.48f)*unit(k)+(inPanel(i)?.67f:.48f)*unit(i);
            if(Math.abs(x[k]-x[i])<hw&&Math.abs(y[k]-y[i])<.46f*(unit(k)+unit(i)))return i;
        }return -1;
    }
    boolean in(int k,float px,float py){
        float z=hitUnit(k);
        return Math.abs(px-x[k])<z*(inPanel(k)?.73f:.58f)&&Math.abs(py-y[k])<z*.56f;
    }
    boolean touch(int k,float px,float py){return !hidden[k]&&in(k,px,py);}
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
