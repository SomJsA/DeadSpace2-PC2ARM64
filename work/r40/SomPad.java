package io.github.ds2port;

import android.graphics.Canvas;
import android.os.SystemClock;
import android.util.Log;
import android.util.SparseArray;
import android.view.MotionEvent;
import android.view.WindowInsets;
import static io.github.ds2port.SomLayout.*;
import static io.github.ds2port.SomArt.*;

/** SomJs小巧思. Each touch has a single owner, including across modal transitions. */
final class SomPad extends TouchPad {
    private static final int NONE=-1,WALK=20,LOOK=21,OUT=22,FULL=23,CARD=24,GRID=30,KEY=31;
    private static final int START=16,BACK=32,L3=64,LB=256,RB=512,A=4096,B=8192,X=16384,Y=32768,RT=65536;
    private static final String[] ROUTE={"目标","储存点","工作台","商店"};
    private static final int[] COLORS={SKY,0xff86f4ae,0xffe2acff,HOT};
    private static final String[] PANEL={"←","↑","↓","→","返回","确认","上页","下页","关闭","X","Y"};
    private static final int[] COMMAND={4,1,2,8,B,A,LB,RB,BACK,X,Y};
    private static final class Contact {
        int kind,slot=-1,bit,sector=-1,context,top;
        float sx,sy,x,y;
        long down;
        boolean drag,armed,held,expanded;
        Contact(int k,float x,float y){kind=k;this.x=sx=x;this.y=sy=y;down=now();}
    }
    private final GameActivity game;
    private final SomMeter meter=new SomMeter();
    private final SomGrid grid=new SomGrid();
    private final SomStation station=new SomStation();
    private final SomLayout q=new SomLayout();
    private final SomArt art=new SomArt();
    private final SparseArray<Contact> fingers=new SparseArray<>();
    private final MoveStick stick=new MoveStick();
    private final int[] s=new int[220];
    private final long[] pulses=new long[17],keys=new long[256];
    private final Runnable tick=this::poll;
    private boolean running,manual,expanded,aim,active;
    private float gain=1;
    private int screen,route=-1,steps,pending,melee;
    private long navNext,navEnd,pendingUntil,aimStart,meleeEnd,waitUI;
    private int lastFlags=-1,lx,ly;
    SomPad(GameActivity a){
        super(a);game=a;SomArt.load(a,q);setContentDescription("SomJs小巧思");
    }
    static long now(){return SystemClock.uptimeMillis();}
    @Override void configure(int mode,int sensitivity,int opacity){
        super.configure(1,sensitivity,opacity);gain=.01f*sensitivity;
    }
    @Override protected void onSizeChanged(int w,int h,int ow,int oh){
        super.onSizeChanged(w,h,ow,oh);layoutHud();
    }
    @Override public WindowInsets onApplyWindowInsets(WindowInsets i){
        post(this::layoutHud);return super.onApplyWindowInsets(i);
    }
    private void layoutHud(){
        SomArt.fit(this,q);invalidate();
        StringBuilder log=new StringBuilder("hud u=").append(Math.round(q.u));
        for(int k=0;k<COUNT;k++)log.append(' ').append(NAMES[k]).append('=').append(Math.round(q.x[k])).append(',').append(Math.round(q.y[k]));
        Log.i("SomJs",log.toString());
    }
    @Override void resume(){
        running=true;
        removeCallbacks(tick);
        if(legacy())super.resume();else send();
        post(tick);
    }
    @Override void reset(){running=false;removeCallbacks(tick);neutral();}
    @Override protected void onDetachedFromWindow(){reset();super.onDetachedFromWindow();}
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(!focus&&running)neutral();
        if(focus&&running){if(legacy())super.resume();else send();}
    }
    private boolean legacy(){return !active||manual;}
    private void neutral(){
        station.stop();grid.stop();meter.clear(q);fingers.clear();stick.clear();expanded=aim=false;route=-1;pending=melee=0;waitUI=0;
        java.util.Arrays.fill(pulses,0);
        for(int i=0;i<keys.length;i++)if(keys[i]!=0){keys[i]=0;game.padKey(i,false);}
        lastFlags=-1;super.reset();invalidate();
    }
    private void transition(boolean on,int panel,boolean full){
        neutral();active=on;screen=panel;manual=full;
        Log.i("SomJs","actor="+active+" panel="+screen+" manual="+manual);
        if(legacy())super.resume();else send();
    }
    private void pulse(int bit,int duration){
        int pos=Integer.numberOfTrailingZeros(bit);
        if(pos>=pulses.length)return;
        pulses[pos]=now()+duration;send();
    }
    private void key(int vk,long duration){
        if(keys[vk]==0)game.padKey(vk,true);
        keys[vk]=now()+duration;
    }
    private void cancelPath(){
        if(route<0)return;
        route=-1;
        if(keys['B']!=0){keys['B']=0;game.padKey('B',false);}
        invalidate();
    }
    private void disarm(){
        meter.clear(q);aim=false;pending=0;melee=0;pulses[16]=pulses[9]=0;
        for(int i=0;i<fingers.size();i++){
            Contact f=fingers.valueAt(i);f.armed=false;
            if(f.bit==RT||f.bit==RB)f.bit=0;
        }
    }
    private void beginAim(){
        if(stick.sprint&&s[3]==0)return;
        cancelPath();melee=0;
        if(!aim){aim=true;aimStart=now();}
        send();invalidate();
    }
    private void send(){
        if(legacy()||!running)return;
        int buttons=0;
        for(int i=0;i<pulses.length;i++)if(pulses[i]!=0)buttons|=1<<i;
        for(int i=0;i<fingers.size();i++)buttons|=fingers.valueAt(i).bit;
        if(stick.sprint&&s[3]==0&&!aim)buttons|=LB;
        if(aim)buttons|=131072;
        if(lastFlags==buttons&&lx==stick.x&&ly==stick.y)return;
        lastFlags=buttons;lx=stick.x;ly=stick.y;
        game.nativeOverlayPad(true,buttons&65535,aim?255:0,(buttons&RT)!=0?255:0,lx,ly,0,0);
    }
    private boolean ready(){return s[2]!=0&&(s[6]&15)!=0&&s[7]==0&&s[3]==0;}
    private boolean charged(){return s[27]>0&&s[26]>0;}
    private void cast(int action){
        cancelPath();
        if(action==TK&&s[3]!=0){disarm();send();return;}
        if(action==CHARGE&&!ready())return;
        pendingUntil=now()+1550;
        if(action==CHARGE&&!charged()){
            if(s[27]<=0||s[28]<=0)return;
            disarm();pending=100;send();return;
        }
        beginAim();if(aim)pending=action;
    }
    private void nextAction(long t){
        if(t>pendingUntil)pending=0;
        if(pending==100&&s[2]==0){
            if(!charged()&&s[28]>0)key('C',110);
            pending=101;
        }else if(pending==101&&charged()&&keys['C']==0){
            beginAim();pending=aim?CHARGE:0;
        }else if((pending==CHARGE||pending==TK)&&aim&&ready()&&t-aimStart>80){
            if(pending==TK||charged())key(pending==TK?'F':'C',115);
            pending=0;
        }
        if(melee!=0){
            if(t>meleeEnd||aim||s[3]!=0)melee=0;
            else if(s[2]==0){pulse(melee==1?RT:RB,105);melee=0;}
        }
    }
    private void poll(){
        if(!running)return;
        long t=now();
        int prevAim=s[2],prevLink=s[3],prevSlot=s[16],prevEnergy=s[26],prevUse=s[7];
        int sum=s[9]+s[11]+s[13]+s[15];
        game.nativeSom(s);
        boolean on=s[0]!=0&&(s[1]&0x40000000)==0;
        int pane=on?(s[4]!=0?s[4]:(s[1]&0x200000)!=0?1:0):0;
        if(on!=active||pane!=screen)transition(on,pane,manual);
        if(!legacy()){
            if(prevAim!=s[2]||prevLink!=s[3]||prevSlot!=s[16]||prevEnergy!=s[26]||prevUse!=s[7]||sum!=s[9]+s[11]+s[13]+s[15])invalidate();
            for(int j=0;j<keys.length;j++)if(keys[j]!=0&&keys[j]<=t){keys[j]=0;game.padKey(j,false);}
            for(int j=0;j<pulses.length;j++)if(pulses[j]<=t)pulses[j]=0;
            if(route>=0){
                if(t>=navEnd)cancelPath();
                else if(steps>0&&t>=navNext){
                    game.nativeWheel(1);steps--;navNext=t+1050;
                    Log.i("SomJs","locator step "+(route-steps));
                }
            }
            if(screen>=2&&station.moving()&&fingers.size()==0&&hasWindowFocus()){
                int dir=station.advance(s,t);
                if(dir!=0){
                    Log.i("SomJs","facility from="+SomStation.id(s,SomStation.page(s))+" direction="+dir+" target="+station.goal());
                    pulse(dir,75);
                }else if(!station.moving())Log.i("SomJs","facility stop focus="+SomStation.id(s,SomStation.page(s)));
            }
            if(screen==1&&fingers.size()==0&&hasWindowFocus()){
                int dir=grid.advance(s[30],s[31],t);
                if(dir!=0){
                    Log.i("SomJs","grid from="+s[30]+" capacity="+s[31]+" direction="+dir);
                    pulse(dir,76);
                }
            }
            if(screen==0){
                if(aim&&!expanded&&s[2]!=0&&t-aimStart>210)meter.track(game,q,this,t);
                if(aim&&s[2]==0&&t-aimStart>1250&&pending==0)disarm();
                if(stick.sprint&&aim&&s[3]==0)disarm();
                nextAction(t);
                for(int i=0;i<fingers.size();i++){
                    Contact f=fingers.valueAt(i);
                    if(f.kind==LOOK&&aim&&s[2]!=0&&f.armed&&!f.drag&&t-f.down>215&&!f.held){f.bit=RT;f.held=true;}
                    if(f.kind==RIG&&!f.drag&&!f.held&&t-f.down>=460){f.held=true;invalidate();}
                }
            }
            send();
        }
        if(running)postDelayed(tick,legacy()?72:32);
    }

    private Contact owner(int k){
        for(int i=0;i<fingers.size();i++)if(fingers.valueAt(i).kind==k)return fingers.valueAt(i);
        return null;
    }
    private void button(Canvas c,int k,String label){art.ring(c,q.x[k],q.y[k],q.u,label,owner(k)!=null);}
    private void card(Canvas c,int slot,float x,float y,boolean lit){
        float u=q.u;int id=q.item(s,slot);
        if(id==0)return;
        art.rect(c,x,y,1.94f*u,.94f*u,.16f*u,lit?SKY:BG,lit?0xffecffff:0x9373d6db);
        art.text(c,x,y-.182f*u,.258f*u,ITEMS[id],lit?0xff0b2733:0xffc0e9ed);
        art.text(c,x,y+.175f*u,.334f*u,Integer.toString(s[9+2*slot]),lit?0xff08242b:HOT);
    }
    private void fan(Canvas c,Contact f){
        int k=f.kind;float u=q.u;
        for(int i=0;i<4;i++){
            float cx=q.fanX(k,i),cy=q.fanY(k,i);
            boolean hot=i==f.sector;
            if(k==RIG)card(c,i,cx,cy,hot);
            else{
                art.rect(c,cx,cy,1.63f*u,.93f*u,.17f*u,hot?COLORS[i]:BG,COLORS[i]);
                art.text(c,cx,cy,.31f*u,ROUTE[i],hot?0xff081726:COLORS[i]);
            }
        }
        art.ring(c,q.x[k],q.y[k],u,"取消",false);
    }
    private float px(int i){
        if(i<4)return q.l+(.78f+i*1.15f)*q.u;
        if(i<6)return q.r-(i==4?2.45f:.86f)*q.u;
        if(i<8)return q.l+(i==6?.94f:2.56f)*q.u;
        if(i==8)return q.r-.94f*q.u;
        return q.r-(i==9?2.45f:.86f)*q.u;
    }
    private float py(int i){
        if(i>=6&&i<=8)return q.t+.69f*q.u;
        return q.b-(i>=9?1.93f:.72f)*q.u;
    }
    private float span(int i){return i<4?1.04f:1.44f;}
    private boolean near(float x,float y,float cx,float cy,float w,float h){return Math.abs(x-cx)<q.u*w&&Math.abs(y-cy)<q.u*h;}
    @Override protected void onDraw(Canvas c){
        float u=q.u;
        if(legacy()){
            super.onDraw(c);
            if(manual)art.tag(c,q.w/2,q.b-.64f*u,u,2.1f,"小巧思",false);
            return;
        }
        if(screen!=0){
            for(int i=0;i<PANEL.length;i++)art.tag(c,px(i),py(i),u,span(i),PANEL[i],false);
            return;
        }
        Contact rig=owner(RIG),nav=owner(NAV);
        if(rig!=null&&rig.drag){fan(c,rig);return;}
        if(nav!=null&&nav.drag){fan(c,nav);return;}
        if(expanded){
            for(int k=BAG;k<=PAUSE;k++)art.tag(c,q.x[k],q.y[k],u,1.37f,NAMES[k],owner(k)!=null);
            int[] slots=q.others(s);
            for(int n=0;n<3;n++)if(slots[n]>=0)card(c,slots[n],q.cardX(n),q.cardY(n),false);
            art.tag(c,q.w/2,q.b-.64f*u,u,1.64f,"手柄",false);
            button(c,RIG,"收起");return;
        }
        if(rig==null){
            art.rect(c,q.x[RIG],q.y[RIG],1.04f*u,1.04f*u,.52f*u,0x73092230,0x8885e7ec);
            art.text(c,q.x[RIG],q.y[RIG],.297f*u,"RIG",0xb8c6fbff);
        }else button(c,RIG,rig.held?"起降":"RIG");
        if(route>=0){
            art.tag(c,q.w*.5f,q.t+.7f*u,u,2.64f,"结束指路  ×",false);
        }
        button(c,USE,"交互");button(c,TK,s[3]!=0?"解除":"念力");
        art.rect(c,q.x[STRIKE],q.y[STRIKE],1.04f*u,1.10f*u,.38f*u,0x77071a24,0x8865babd);
        art.text(c,q.x[STRIKE],q.y[STRIKE]-.205f*u,.25f*u,"↑ 拳",0xc4d1f5fa);
        art.text(c,q.x[STRIKE],q.y[STRIKE]+.205f*u,.25f*u,"↓ 踩",0xc4d1f5fa);
        if(aim){
            button(c,AIM,"退瞄");
            int type=s[16]==0?0:q.item(s,s[16]-1);
            if(type!=0&&s[3]==0)button(c,ALT,toggle(type)?"切换":"副模式");
            if(ready()&&charged())art.anchor(c,q.x[CHARGE],q.y[CHARGE],u);
        }
    }
    private void locator(int which){
        cancelPath();disarm();expanded=false;route=which;steps=which;
        navNext=now()+1270;navEnd=now()+4000+steps*1030;key('B',4060+steps*1030);
        Log.i("SomJs","locator "+ROUTE[which]);
    }
    private void select(int slot){
        if(slot<0||slot>3||q.item(s,slot)==0)return;
        cancelPath();expanded=false;
        if(slot+1!=s[16]){
            disarm();pulse(DPAD[slot],108);
            Log.i("SomJs","select slot="+(slot+1));
        }
    }
    private Contact down(float x,float y){
        if(screen!=0){
            boolean busy=station.moving();
            grid.stop();station.stop();
            for(int j=0;j<PANEL.length;j++)if(near(x,y,px(j),py(j),span(j)/2,.54f)){
                // A tap made during travel may stop it, but must not apply to an intermediate item.
                if(busy&&(j==5||j==9||j==10))return new Contact(NONE,x,y);
                Contact f=new Contact(KEY,x,y);f.slot=j;return f;
            }
            Contact f=new Contact(GRID,x,y);
            f.sector=SomStation.page(s);
            f.context=s[33];f.top=s[34];
            return f;
        }
        if(route>=0&&near(x,y,q.w/2,q.t+.7f*q.u,1.4f,.53f)){cancelPath();return new Contact(NONE,x,y);}
        if(q.in(RIG,x,y))return new Contact(RIG,x,y);
        if(expanded){
            for(int i=BAG;i<=PAUSE;i++)if(q.in(i,x,y))return new Contact(i,x,y);
            if(near(x,y,q.w/2,q.b-.64f*q.u,1.05f,.52f))return new Contact(FULL,x,y);
            int[] list=q.others(s);
            for(int i=0;i<3;i++)if(list[i]>=0&&near(x,y,q.cardX(i),q.cardY(i),.98f,.52f)){
                Contact f=new Contact(CARD,x,y);f.slot=list[i];return f;
            }
            return new Contact(OUT,x,y);
        }
        if(now()<waitUI)return new Contact(NONE,x,y);
        if(q.in(STRIKE,x,y))return new Contact(STRIKE,x,y);
        if(q.in(USE,x,y))return new Contact(USE,x,y);
        if(q.in(TK,x,y))return new Contact(TK,x,y);
        if(aim){
            if(q.in(AIM,x,y))return new Contact(AIM,x,y);
            if(q.in(ALT,x,y))return new Contact(ALT,x,y);
            if(near(x,y,q.x[CHARGE],q.y[CHARGE],.65f,.64f))return new Contact(CHARGE,x,y);
            if(near(x,y,q.x[MAG],q.y[MAG],.79f,.63f))return new Contact(MAG,x,y);
        }
        if(near(x,y,q.x[SUIT]-(aim&&!q.custom(SUIT)?.044f*q.h:0),q.y[SUIT],q.custom(SUIT)?.58f:1.31f,q.custom(SUIT)?.56f:2.23f))return new Contact(SUIT,x,y);
        return new Contact(x<q.w/2?WALK:LOOK,x,y);
    }

    private void move(Contact f,float x,float y){
        float dx=x-f.sx,dy=y-f.sy,d=(float)Math.hypot(dx,dy),u=q.u;
        if(d>.157f*u)f.drag=true;
        if(f.kind==NAV||f.kind==RIG){
            if(f.drag){f.held=false;f.sector=q.sector(f.kind,dx,dy);}
        }else if(f.kind==GRID){
            if(f.drag&&d>.42f*u&&f.slot<0){
                f.slot=1;
                pulse(Math.abs(dx)>Math.abs(dy)?(dx>0?8:4):(dy>0?2:1),100);
            }
        }else{
            if(f.drag&&(f.kind==MAG||f.kind==SUIT||f.kind==CHARGE||f.kind==OUT)){
                int k=f.sx<q.w/2?WALK:LOOK;
                f.kind=owner(k)==null?k:NONE;
            }
            if(f.kind==WALK){
                if(f.drag){stick.update(dx/u,-dy/u);
                    if(stick.sprint&&aim&&s[3]==0)disarm();
                }
            }else if(f.kind==LOOK&&f.drag){
                if(x!=f.x||y!=f.y)game.nativeOverlaySwipe((x-f.x)*gain/q.h,(f.y-y)*gain/q.h);
            }
        }
        f.x=x;f.y=y;
    }
    private void finish(Contact f){
        int k=f.kind;long held=now()-f.down;
        if(k==WALK){stick.clear();return;}
        if(k==LOOK){
            if(!f.drag&&!f.held&&!f.expanded){
                if(f.armed&&aim&&s[2]!=0)pulse(RT,106);
                else if(!aim&&held<325)beginAim();
            }
            return;
        }
        if(k==RIG||k==NAV){
            if(f.drag){
                expanded=false;
                if(f.sector>=0){if(k==NAV)locator(f.sector);else select(f.sector);}
            }else if(k==NAV)locator(0);
            else if(held>=460){
                expanded=false;disarm();pulse(L3,135);Log.i("SomJs","zero g");
            }else{
                expanded=!expanded;cancelPath();
                for(int i=0;i<fingers.size();i++)if(fingers.valueAt(i).kind==LOOK)fingers.valueAt(i).armed=false;
                Log.i("SomJs","rig="+expanded);
            }
            return;
        }
        if(k==STRIKE&&s[3]==0){
            int swipe=SomLayout.swipe(f.x-f.sx,f.y-f.sy,.43f*q.u);
            if(swipe!=0){disarm();melee=swipe;meleeEnd=now()+590;}
            return;
        }
        if(k==ALT||k==USE){
            if(f.bit!=0&&held<86)pulse(f.bit,(int)(98-held));
            return;
        }
        if(f.drag)return;
        switch(k){
            case KEY:
                if(f.slot==8&&screen!=1)pulse(B,108);else pulse(COMMAND[f.slot],108);
                break;
            case GRID:
                if(held<365&&screen==1){
                    grid.tap(f.x,f.y,q,now());
                    Log.i("SomJs","inventory focus="+s[30]+" target="+SomGrid.cell(f.x,f.y,q.w,q.h));
                }
                else if(held<365&&screen>=2&&f.sector!=0&&f.sector==SomStation.page(s)&&
                        f.context==s[33]&&f.top==s[34]){
                    station.tap(s,f.x,f.y,q.w,q.h,now());
                    Log.i("SomJs","facility tap panel="+screen+" state="+s[32]+" from="+SomStation.id(s,f.sector)+
                            " target="+SomStation.hit(s,f.x,f.y,q.w,q.h));
                }
                break;
            case OUT: expanded=false;break;
            case FULL: transition(true,0,true);break;
            case CARD: select(f.slot);break;
            case PAUSE: case BAG:
                expanded=false;disarm();stick.clear();cancelPath();
                pulse(k==PAUSE?START:BACK,110);waitUI=now()+450;break;
            case AIM: disarm();break;
            case CHARGE:case TK: cast(k);break;
            case MAG: if(held<325&&aim&&s[2]!=0&&s[16]!=0&&s[3]==0)key('R',108);break;
            case SUIT: if(held<325&&s[24]>0&&s[24]<s[25]&&s[29]>0&&s[3]==0)key('Q',108);break;
        }
    }
    @Override public boolean onTouchEvent(MotionEvent e){
        int action=e.getActionMasked(),idx=e.getActionIndex();
        if(legacy()){
            if(manual&&action==MotionEvent.ACTION_DOWN&&near(e.getX(),e.getY(),q.w/2,q.b-.64f*q.u,1.1f,.54f)){
                transition(active,screen,false);return true;
            }
            return super.onTouchEvent(e);
        }
        if(action==MotionEvent.ACTION_CANCEL){neutral();send();return true;}
        int id=e.getPointerId(idx);
        if(action==MotionEvent.ACTION_DOWN||action==MotionEvent.ACTION_POINTER_DOWN){
            Contact f=down(e.getX(idx),e.getY(idx));f.expanded=expanded;
            if(owner(f.kind)!=null||owner(RIG)!=null||owner(NAV)!=null)f.kind=NONE;
            if(f.kind!=NONE&&f.kind!=OUT)cancelPath();
            if(f.kind==LOOK)f.armed=aim&&s[2]!=0;
            if(f.kind==USE){disarm();f.bit=A;}
            if(f.kind==ALT&&aim&&s[2]!=0&&s[3]==0&&s[16]>0)f.bit=RB;
            fingers.put(id,f);
        }else if(action==MotionEvent.ACTION_MOVE){
            for(int i=0;i<e.getPointerCount();i++){
                Contact f=fingers.get(e.getPointerId(i));
                if(f!=null)move(f,e.getX(i),e.getY(i));
            }
        }else if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_POINTER_UP){
            Contact f=fingers.get(id);
            if(f!=null){
                move(f,e.getX(idx),e.getY(idx));fingers.remove(id);finish(f);
            }
        }
        send();invalidate();return true;
    }
}
