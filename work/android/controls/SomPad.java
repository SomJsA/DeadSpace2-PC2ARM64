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
    private static final int NONE=-1,WALK=20,LOOK=21,OUT=22,FULL=23,CARD=24,ZG=25,GRID=30,KEY=31,WORLD=32,CROSS=33,ZC=34;
    private static final int START=16,BACK=32,L3=64,LB=256,RB=512,A=4096,B=8192,X=16384,Y=32768,RT=65536;
    private static final int RIG_HOLD_MS=460, ROUTE_TAIL_MS=4000, MENU_SETTLE_MS=1200;
    private static final String[] ROUTE={"目标","储存点","工作台","商店"};
    private static final int[] COLORS={SKY,0xff86f4ae,0xffe2acff,HOT};
    private final SomPanel panel=new SomPanel();
    private final int[] check=new int[220];
    private static final int[] COMMAND={4,1,2,8,B,A,LB,RB,BACK,X,Y};
    private static final class Contact {
        int kind,slot=-1,bit,sector=-1,context,top,epoch,version,catalog;
        boolean outer,edge,firing;
        float sx,sy,x,y;
        long down;
        boolean drag,armed,held,expanded;
        Contact(int k,float x,float y){kind=k;this.x=sx=x;this.y=sy=y;down=now();}
    }
    private final GameActivity game;
    private final SomMeter meter=new SomMeter();
    private final SomGrid grid=new SomGrid();
    private final SomStation station=new SomStation();
    private final SomLayout q;
    private final SomArt art=new SomArt();
    // Optional launcher-controlled readout. It is off by default.
    private boolean diagnosticOverlay;
    private final SparseArray<Contact> fingers=new SparseArray<>();
    private final MoveStick stick=new MoveStick();
    private final int[] s=new int[220];
    private final long[] pulses=new long[17],keys=new long[256];
    private final Runnable tick=this::poll;
    private boolean running,manual,expanded,aim,active,zeroMode;
    private boolean keepingGameplay;
    private long menuPendingSince=-1,pauseRequestedUntil;
    private float gain=1;
    private int aimPercent=100;
    private int zeroRx,zeroRy;
    private long zeroAxisUntil,zeroActionUntil;
    private int screen,route=-1,steps,pending,melee;
    private long navNext,navEnd,pendingUntil,aimStart,meleeEnd,waitUI;
    private int lastFlags=-1,lx,ly,lastRx,lastRy;
    private final Runnable fadeEdge=this::invalidate;
    SomPad(GameActivity a,boolean dv){
        super(a);game=a;q=SomProfiles.load(a,dv);setContentDescription(q.title());
        Log.i("SomJs","profile="+q.id()+" edge="+q.edge+" ads="+q.aimSpeed+"% hold="+q.holdMs+" nav="+q.navAlways);
    }
    void setDiagnosticOverlay(boolean enabled){diagnosticOverlay=enabled;invalidate();}
    static long now(){return SystemClock.uptimeMillis();}
    @Override void configure(int mode,int sensitivity,int opacity){
        super.configure(1,sensitivity,opacity);gain=.01f*sensitivity;
    }
    /** The launcher owns the common aim setting. Keep profile aimSpeed as a legacy fallback. */
    void setLauncherAimSensitivity(int percent){
        for(int v:SPEEDS)if(v==percent){q.aimSpeed=percent;Log.i("SomJs","launcherAimSensitivity="+percent+"%");return;}
        Log.w("SomJs","invalid launcher aim sensitivity="+percent);
    }
    private static float sensitivityCurve(int percent){
        float p=SomLayout.clip(percent,25,2500);
        // Keep the familiar linear response through 300%, then soften the
        // experimental range so a very high touch value stays controllable.
        if(p<=300f)return p/100f;
        return 3f+(float)Math.sqrt((p-300f)/100f);
    }
    void setLauncherSensitivities(int normal,int aim){
        gain=sensitivityCurve(normal);
        for(int v:SPEEDS)if(v==aim){aimPercent=v;q.aimSpeed=v;break;}
        Log.i("SomJs","sens normal="+normal+" aim="+aimPercent+" zero=normal");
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
    @Override void reset(){
        running=false;keepingGameplay=false;menuPendingSince=-1;pauseRequestedUntil=0;
        removeCallbacks(tick);removeCallbacks(fadeEdge);neutral();
    }
    @Override protected void onDetachedFromWindow(){reset();super.onDetachedFromWindow();}
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(!focus&&running)neutral();
        if(focus&&running){if(legacy())super.resume();else send();}
    }
    private boolean legacy(){return !active||manual;}
    private void neutral(){
        panel.clear();direct.reset(game);nearToken=0;flashKind=-1;flashKey=-1;feedbackEnd=flashEnd=rightUntil=0;
        station.stop();grid.stop();meter.clear(q);fingers.clear();stick.clear();expanded=aim=false;route=-1;pending=melee=0;waitUI=0;
        zeroMode=false;zeroRx=zeroRy=0;zeroAxisUntil=zeroActionUntil=0;
        java.util.Arrays.fill(pulses,0);
        releaseKeys();
        lastFlags=-1;super.reset();invalidate();
    }
    private void releaseKeys(){
        for(int i=0;i<keys.length;i++)if(keys[i]!=0){keys[i]=0;game.padKey(i,false);}
    }
    private void setZeroMode(boolean floating){
        if(zeroMode==floating)return;
        zeroMode=floating;
        if(legacy())return;
        // A pointer from the previous context cannot release into this one.
        fingers.clear();stick.clear();direct.reset(game);cancelPath();releaseKeys();
        java.util.Arrays.fill(pulses,0);
        pending=melee=0;zeroRx=zeroRy=0;zeroAxisUntil=0;
        game.nativeOverlayPad(false,0,0,0,0,0,0,0);
        lastFlags=-1;
        Log.i("SomJs","zeroG="+(floating?"float":"ground")+" signal="+s[5]);
        showFeedback(q.x[USE],q.y[USE],floating?txt("无重力","Zero gravity"):txt("地面","Grounded"));
    }
    private void transition(boolean on,int panel,boolean full){
        neutral();active=on;screen=panel;manual=full;
        Log.i("SomJs","actor="+active+" panel="+screen+" manual="+manual+
                " sample="+s[0]+"/"+Integer.toHexString(s[1])+"/"+s[4]+" slot="+s[16]);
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
            Contact f=fingers.valueAt(i);f.armed=false;if(f.kind==LOOK)f.expanded=true;
            if(f.bit==RT||f.bit==RB)f.bit=0;
        }
    }
    private void beginAim(){
        cancelPath();melee=0;
        if(!aim){aim=true;aimStart=now();removeCallbacks(fadeEdge);if(q.edge)postDelayed(fadeEdge,1080);}
        send();invalidate();
    }
    private float zeroButtonX(){return q.fullX();}
    private float zeroButtonY(){return q.b-.64f*q.u;}
    private float zeroCenterX(){return q.fullX()-1.45f*q.u;}
    private float zeroCenterY(){return zeroButtonY();}
    private float handButtonX(){return q.fullX();}
    private float handButtonY(){return q.t+1.30f*q.u;}
    /** Send the game's original L3 transition from an explicit RIG submenu action. */
    private void zeroRigAction(){
        long t=now();
        if(!running||!active||screen!=0||t<zeroActionUntil)return;
        zeroActionUntil=t+520;
        // End the RIG contact before the game sees L3. This prevents the same
        // pointer-up from being interpreted again after S5 changes.
        for(int i=0;i<fingers.size();i++){
            Contact f=fingers.valueAt(i);
            if(f.kind==RIG||f.kind==USE){f.kind=NONE;f.bit=0;f.drag=false;f.held=false;}
        }
        disarm();pulse(L3,135);buzz(false);
        showFeedback(zeroButtonX(),zeroButtonY(),txt("起飞/降落","Take off/Land"));
        Log.i("SomJs","zero g rig action s5="+s[5]);
    }
    private void send(){
        if(legacy()||!running)return;
        int buttons=0;
        for(int i=0;i<pulses.length;i++)if(pulses[i]!=0)buttons|=1<<i;
        for(int i=0;i<fingers.size();i++)buttons|=fingers.valueAt(i).bit;
        if(stick.sprint&&s[3]==0&&!aim)buttons|=LB;
        if(aim)buttons|=131072;
        if(lastFlags==buttons&&lx==stick.x&&ly==stick.y&&lastRx==zeroRx&&lastRy==zeroRy)return;
        lastFlags=buttons;lx=stick.x;ly=stick.y;lastRx=zeroRx;lastRy=zeroRy;
        game.nativeOverlayPad(true,buttons&65535,aim?255:0,(buttons&RT)!=0?255:0,lx,ly,zeroRx,zeroRy);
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
    private boolean live(){
        game.nativeSom(check);
        return panel.matches(check);
    }
    private void panelChanged(long t){
        int change=panel.update(screen,s,t);
        if(change==0)return;
        if(change==2){
            direct.reset(game);station.stop();grid.stop();fingers.clear();
            java.util.Arrays.fill(pulses,0);
            flashKey=-1;feedbackEnd=0;
        }
        StringBuilder keys=new StringBuilder();
        for(int i=0;i<panel.row.length;i++)if(panel.row[i]!=null)
            keys.append(" ").append(panel.row[i]).append(panel.selected(i)?"*":"").append("@")
                .append(Math.round(px(i))).append(",").append(Math.round(py(i)));
        Log.i("SomJs","panel47 "+q.id()+" screen="+screen+" state="+panel.state+" tab="+panel.tab+" focus="+panel.focus+keys);
        invalidate();
    }
    private void poll(){
        if(!running)return;
        long t=now();
        int prevAim=s[2],prevLink=s[3],prevSlot=s[16],prevEnergy=s[26],prevUse=s[7];
        int sum=s[9]+s[11]+s[13]+s[15];
        game.nativeSom(s);
        boolean actor=s[0]!=0&&(s[1]&0x40000000)==0;
        // A missing or restricted player sample is common between scripted states.
        // Keep continuous controls through the gap. Pause and facility pages have their own paths.
        if(actor||!active||screen!=0)menuPendingSince=-1;
        else if(menuPendingSince<0)menuPendingSince=t;
        keepingGameplay=menuPendingSince>=0&&t-menuPendingSince<MENU_SETTLE_MS&&t>=pauseRequestedUntil;
        boolean on=actor||keepingGameplay;
        int pane=actor?(s[4]!=0?s[4]:(s[1]&0x200000)!=0?1:0):0;
        setOpeningMinimal(!on&&!manual);
        if(on!=active||pane!=screen)transition(on,pane,manual);
        if(!keepingGameplay)setZeroMode(on&&pane==0&&s[5]!=0);
        if(!legacy()){
            if(screen!=0)panelChanged(t);
            if(prevAim!=s[2]||prevLink!=s[3]||prevSlot!=s[16]||prevEnergy!=s[26]||prevUse!=s[7]||sum!=s[9]+s[11]+s[13]+s[15])invalidate();
            for(int j=0;j<keys.length;j++)if(keys[j]!=0&&keys[j]<=t){keys[j]=0;game.padKey(j,false);}
            for(int j=0;j<pulses.length;j++)if(pulses[j]<=t)pulses[j]=0;
            if(zeroAxisUntil!=0&&t>=zeroAxisUntil){zeroAxisUntil=0;zeroRx=zeroRy=0;}
            if(route>=0){
                if(t>=navEnd)cancelPath();
                else if(steps>0&&t>=navNext){
                    game.nativeWheel(1);steps--;navNext=t+1050;
                    Log.i("SomJs","locator step "+(route-steps));
                }
            }
            if(flashEnd!=0&&t>=flashEnd){flashKind=-1;flashKey=-1;flashEnd=0;invalidate();}
            if(feedbackEnd!=0&&t>=feedbackEnd){feedbackEnd=0;invalidate();}
            if(screen==3&&panel.busy()&&fingers.size()==0&&hasWindowFocus()){
                int key=panel.advance(t);
                if(key!=0&&live())pulse(key,85);
                else if(key!=0)panel.stop();
            }
            if(screen>=2&&direct.moving()&&fingers.size()==0&&hasWindowFocus()){
                boolean confirmReady=!direct.confirming()||!panel.guarded(t)&&live()&&direct.focused(check);
                int id=direct.target(),result=direct.poll(game,s,t,confirmReady);
                if(result!=0){
                    java.util.Arrays.fill(pulses,0,4,0L);
                    Log.i("SomJs","point ack="+result+" goal="+id+" elapsedMs="+direct.elapsed(t));
                    if(result==2){panel.applied(t);pulse(A,94);showFeedback(fx,fy,txt("购买","Buy"));buzz(false);}
                    if(result<0)showFeedback(fx,fy,"未选中");
                }
            }
            if(screen>=2&&station.moving()&&fingers.size()==0&&hasWindowFocus()){
                int dir=station.advance(s,t);
                if(dir!=0){
                    Log.i("SomJs","facility from="+SomStation.id(s,SomStation.page(s))+" direction="+dir+" target="+station.goal());
                    pulse(dir,75);
                }else if(!station.moving())Log.i("SomJs","facility stop focus="+SomStation.id(s,SomStation.page(s)));
            }
            if(screen==1&&panel.grid(s)&&fingers.size()==0&&hasWindowFocus()){
                int dir=grid.advance(s[30],s[31],t);
                if(dir!=0){
                    Log.i("SomJs","grid from="+s[30]+" capacity="+s[31]+" direction="+dir);
                    pulse(dir,76);
                }
            }
            if(screen==0&&!keepingGameplay){
                if(aim&&!expanded&&s[2]!=0&&t-aimStart>210)meter.track(game,q,this,t);
                if(aim&&s[2]==0&&t-aimStart>1250&&pending==0)disarm();
                if(nearToken!=s[21]){nearToken=s[21];invalidate();}
                nextAction(t);
                for(int i=0;i<fingers.size();i++){
                    Contact f=fingers.valueAt(i);
                    if(f.firing&&f.armed&&aim&&s[2]!=0&&f.bit==0)f.bit=RT;
                    if(!q.dv&&f.kind==LOOK&&(f.context==0||q.project)&&f.context==s[3]&&!f.expanded&&!f.edge&&aim&&s[2]!=0&&f.armed&&!f.drag&&t-f.down>=q.holdMs&&!f.held){f.bit=RT;f.held=true;}
                    if((q.swipes||zeroMode)&&f.kind==USE&&!f.drag&&!f.held&&t-f.down>=330){f.held=true;buzz(true);invalidate();}
                    if(f.kind==RIG&&!f.drag&&!f.held&&t-f.down>=RIG_HOLD_MS)rigHold(f);
                }
            }
            send();
        }
        if(running)postDelayed(tick,legacy()?72:direct.moving()?12:32);
    }

    private final SomDirect direct=new SomDirect();
    private long flashEnd,feedbackEnd,rightUntil;
    private int flashKind,flashKey=-1,nearToken;
    private String feedback="";
    private float fx,fy;
    private void buzz(boolean threshold){
        if(!q.haptic)return;
        // Respect both Android's user preference and the view's haptic setting.
        performHapticFeedback(threshold?android.view.HapticFeedbackConstants.CLOCK_TICK:
            android.view.HapticFeedbackConstants.VIRTUAL_KEY);
    }
    private void showFeedback(float x,float y,String message){
        fx=x;fy=y;feedback=message;feedbackEnd=now()+340;invalidate();
    }
    private boolean busyRight(){
        if(now()<rightUntil||pulses[16]>now()||pulses[9]>now())return true;
        for(int i=0;i<fingers.size();i++){
            Contact f=fingers.valueAt(i);
            if(f.kind!=NONE&&f.kind!=WALK&&(f.sx>=q.w/2||f.kind==LOOK||f.kind==ALT||f.firing))return true;
        }
        return false;
    }
    private void walk(Contact f,float x,float forward){
        stick.update(x,forward);
        boolean pushed=stick.sprint&&stick.y>24575;
        if(q.autoDisarm&&!f.outer&&pushed&&aim&&s[3]==0&&!busyRight()){
            disarm();Log.i("SomJs","forward sprint releases aim");
        }
        // Consume the edge even when blocked. Lifting the other thumb must
        // never trigger a delayed disarm during a sustained movement.
        f.outer=stick.sprint;
    }
    private boolean worldHit(float x,float y){
        return s[21]!=0&&!aim&&s[2]==0&&s[3]==0&&s[4]==0&&!expanded&&
            Math.abs(x-.5f*q.w)<.34f*q.h&&y>q.h*.205f&&y<q.h*.815f;
    }
    private void paintStrike(Canvas c,float u){
        if(q.hidden[STRIKE])return;
        Contact held=owner(STRIKE);
        u=q.unit(STRIKE);
        if(q.dv&&(aim||s[3]!=0)){
            button(c,STRIKE,s[3]!=0?txt("投射","Launch"):txt("开火","Fire"));return;
        }
        int dir=held!=null?held.slot:flashEnd>now()?flashKind:-1;
        float x=q.x[STRIKE],y=q.y[STRIKE];
        boolean active=held!=null||dir>=0;
        art.rect(c,x,y,1.06f*u,1.13f*u,.33f*u,active?0xd9092333:0x80071a24,active?SKY:0x9965babd);
        if(dir>0)art.rect(c,x,y+(dir==1?-.249f:.249f)*u,.98f*u,.51f*u,.20f*u,SKY,0);
        art.text(c,x,y-.235f*u,.266f*u,q.dv?txt("点 拳","Melee"):txt("↑ 拳","↑ Melee"),dir==1?0xff082332:0xe2defaff);
        art.text(c,x,y+.235f*u,.266f*u,txt("↓ 踩","↓ Stomp"),dir==2?0xff082332:0xe2defaff);
        if(active){
            float bx=x+(x<q.w*.5f?1.40f:-1.40f)*u;
            String msg=dir==0?txt("已取消","Canceled"):dir<0?txt("上下滑","Swipe up/down"):dir==1?txt("出拳","Melee"):txt("踩踏","Stomp");
            art.rect(c,bx,y,1.51f*u,.66f*u,.23f*u,0xea08212b,dir>0?SKY:HOT);
            art.text(c,bx,y,.31f*u,msg,dir>0?SKY:HOT);
        }
    }
    private void paneSwipe(Contact f){
        if(f.slot>=0||f.sector!=SomStation.page(s)||s[20]!=f.epoch||f.context!=s[33]||f.top!=s[34])return;
        float dx=(f.x-f.sx)/q.u,dy=(f.y-f.sy)/q.u;
        float ax=Math.abs(dx),ay=Math.abs(dy);
        if(Math.max(ax,ay)<.42f)return;
        int key;
        if(ax>=.88f&&ax>ay*1.20f&&(f.sector==SomStation.SHOP||f.sector==SomStation.TREE)){
            boolean next=dx<0;key=next?RB:LB;
            flashKey=next?7:6;flashEnd=now()+275;
            showFeedback(f.x,f.y,next?txt("下页","Next page"):txt("上页","Previous page"));
        }else if(ay>ax&&f.sector==SomStation.SHOP&&ay>=.62f){
            int rows=(dy<0?1:-1)*(ay>1.85f?2:1);
            if(direct.scroll(game,s,rows,now())){
                startSelection(s);
                showFeedback(f.x,f.y,dy<0?txt("向下滚动","Scroll down"):txt("向上滚动","Scroll up"));buzz(true);
                Log.i("SomJs","scroll rows="+rows+" target="+direct.target());return;
            }
            showFeedback(f.x,f.y,dy<0?txt("已到底","End of list"):txt("已到顶","Top of list"));return;
        }else key=ax>ay?(dx>0?8:4):(dy>0?2:1);
        direct.reset(game);pulse(key,88);buzz(true);
        Log.i("SomJs","facility drag key="+key);
    }
    private void startSelection(int[] snapshot){
        int dir=direct.transition(snapshot);
        if(dir!=0){
            Log.i("SomJs","focus edge="+dir+" to="+direct.target());
            pulse(dir,68);
        }
    }
    private void selectAt(Contact f,int[] snapshot){
        int id=SomStation.hit(snapshot,f.x,f.y,q.w,q.h);
        int from=SomStation.id(snapshot,f.sector);
        if(id<=0){direct.reset(game);Log.i("SomJs","blank cell");return;}
        if(f.sector==SomStation.CHOOSER){
            direct.reset(game);station.tap(snapshot,f.x,f.y,q.w,q.h,now());
        }else if(!direct.select(game,snapshot,id,f.sector==SomStation.SHOP?snapshot[34]:0,f.x,f.y,q.u,now(),true)){
            showFeedback(f.x,f.y,"请再点一次");return;
        }
        if(f.sector!=SomStation.CHOOSER)startSelection(snapshot);
        showFeedback(f.x,f.y,"");buzz(true);
        Log.i("SomJs","point page="+f.sector+" from="+from+" target="+id);
    }
    private Contact owner(int k){
        for(int i=0;i<fingers.size();i++)if(fingers.valueAt(i).kind==k)return fingers.valueAt(i);
        return null;
    }
    private String txt(String zh,String en){return UiLang.t(zh,en);}
    private String actionLabel(int action){
        switch(action){
            case 1:return txt("交互","Interact"); case 2:return txt("背包","Inventory");
            case 3:return txt("踩踏","Stomp"); case 4:return txt("补血","Heal");
            case 5:return txt("静滞","Stasis"); case 6:return txt("换弹","Reload");
            case 7:return txt("念力","Kinesis"); case 8:return txt("指路","Locator");
            case 9:return txt("暂停","Pause"); case 10:return txt("出拳","Melee");
            case 11:return txt("起飞/降落","Take off/Land"); case 12:return txt("回正","Recenter");
            case 13:return txt("着地","Land"); default:return txt("取消","Cancel");
        }
    }
    private void button(Canvas c,int k,String label){
        if(q.hidden[k]&&k!=MAG)return;
        art.opacity=q.alpha[k];art.ring(c,q.x[k],q.y[k],q.unit(k),label,owner(k)!=null);art.opacity=100;
    }
    private void tag(Canvas c,int k){
        if(q.hidden[k])return;
        art.opacity=q.alpha[k];art.tag(c,q.x[k],q.y[k],q.unit(k),1.37f,NAMES[k],owner(k)!=null);art.opacity=100;
    }
    private void utility(Canvas c){
        Contact f=owner(USE);
        // A zero-G transition clears the contact before the next draw.
        if(f==null)return;
        if((!zeroMode&&!q.swipes)||(!f.held&&!f.outer))return;
        art.opacity=q.alpha[USE];
        float u=q.u;
        for(int i=1;i<=4;i++){
            float x=q.x[USE]+(i==3?-1:i==4?1:0)*1.20f*u;
            float y=q.y[USE]+(i==1?-1:i==2?1:0)*1.05f*u;
            art.tag(c,clip(x,q.l+.69f*u,q.r-.69f*u),clip(y,q.t+.5f*u,q.b-.5f*u),
                    u,1.29f,actionLabel(q.interactionAction(zeroMode,i)),f.slot==i);
        }
        art.ring(c,q.x[USE],q.y[USE],u,f.drag?txt("取消","Cancel"):actionLabel(q.map[5]),false);
        art.opacity=100;
    }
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
        art.ring(c,q.x[k],q.y[k],u,txt("取消","Cancel"),false);
    }
    // Fit beside the hologram's credit readout. Stack the three tabs on narrow displays.
    private boolean stackTabs(){return q.w*.5f-.45f*q.h-q.l<3.86f*q.u;}
    // Leave the item description clear on phones. On narrower panels, keep a usable
    // thumb target and anchor it lower, below the description. Fit and hit-test alike.
    private float crossUnit(){
        float gutter=q.w*.5f-q.h*.50f-q.l;
        return clip((gutter-.05f*q.u)/3.16f,.80f*q.u,q.u);
    }
    private float crossX(){return q.l+1.66f*crossUnit();}
    private float crossY(){return q.b-1.625f*crossUnit();}
    private int directions(){
        int m=0;
        for(int i=0;i<4;i++)if(panel.row[i]!=null)m|=1<<i;
        return m;
    }
    // -2 outside the pad, -1 neutral or disabled. Never capture the rectangle between the arms.
    private int crossHit(float x,float y){
        if(directions()==0)return -2;
        float unit=crossUnit(),dx=(x-crossX())/unit,dy=(y-crossY())/unit;
        float ax=Math.abs(dx),ay=Math.abs(dy);
        if(Math.max(ax,ay)>1.59f||Math.min(ax,ay)>.57f)return -2;
        if(Math.max(ax,ay)<.41f||Math.abs(ax-ay)<.07f)return -1;
        int i=ax>ay?(dx<0?0:3):(dy<0?1:2);
        return panel.row[i]==null?-1:i;
    }
    private float px(int i){
        if(i<4)return crossX()+(i==0?-1:i==3?1:0)*crossUnit();
        if(i<6)return q.r-(i==4?2.45f:.86f)*q.u;
        if(i>=6&&i<=8&&panel.named())return q.l+(stackTabs()?.82f:.68f+1.27f*(i-6))*q.u;
        if(i<8)return q.l+(i==6?.94f:2.56f)*q.u;
        if(i==8)return q.r-.94f*q.u;
        return q.r-(i==9?2.45f:.86f)*q.u;
    }
    private float py(int i){
        if(i<4)return crossY()+(i==1?-1:i==2?1:0)*crossUnit();
        if(i>=6&&i<=8)return q.t+(panel.named()&&stackTabs()?.56f+1.085f*(i-6):.69f)*q.u;
        return q.b-(i>=9?1.93f:.72f)*q.u;
    }
    private float span(int i){return i<4?1.04f:i>=6&&i<=8&&panel.named()&&!stackTabs()?1.15f:1.44f;}
    private boolean near(float x,float y,float cx,float cy,float w,float h){return Math.abs(x-cx)<q.u*w&&Math.abs(y-cy)<q.u*h;}
    private boolean standbyReload(){
        return !zeroMode&&!aim&&s[2]==0&&s[3]==0&&s[16]>=1&&s[16]<=4&&q.standbyMode!=RELOAD_OFF;
    }
    private Contact ammoContact(float x,float y){
        Contact f=new Contact(MAG,x,y);
        f.context=s[16];
        return f;
    }
    private String ammoLabel(){
        int slot=s[16]-1;
        int ammo=slot>=0&&slot<4?s[9+2*slot]:0;
        return txt("换弹 ","Reload ")+ammo;
    }
    @Override protected void onDraw(Canvas c){
        float u=q.u;
        if(legacy()){
            super.onDraw(c);
            if(manual)art.tag(c,q.w/2,q.b-.64f*u,u,2.1f,"小巧思",false);
            return;
        }
        if(screen!=0){
            Contact k=owner(KEY);
            Contact dir=owner(CROSS);
            art.cross(c,crossX(),crossY(),crossUnit(),directions(),dir!=null?dir.slot:flashKey);
            for(int i=4;i<panel.row.length;i++)if(panel.row[i]!=null){
                if(panel.disabled(i)){
                    art.rect(c,px(i),py(i),u*span(i),u*.86f,u*.20f,0xa4091921,0);
                    art.text(c,px(i),py(i),u*.31f,panel.row[i],0xffbbcad0);
                }else art.tag(c,px(i),py(i),u,span(i),panel.row[i],panel.selected(i)||(k!=null&&k.slot==i)||i==flashKey);
            }
            Contact f=owner(GRID);
            if(f!=null&&f.drag&&Math.abs(f.x-f.sx)>.88f*u&&Math.abs(f.x-f.sx)>Math.abs(f.y-f.sy)*1.2f&&
                    (f.sector==SomStation.SHOP||f.sector==SomStation.TREE))
                art.tag(c,q.w*.5f,q.b-.62f*u,u,1.9f,f.x<f.sx?txt("← 下页","← Next page"):txt("上页 →","Previous page →"),true);
            if(feedbackEnd>now()){
                art.rect(c,fx,fy,.88f*u,.88f*u,.17f*u,0x155ffbff,SKY);
                if(!feedback.isEmpty())art.tag(c,fx,Math.max(q.t+u,fy-.95f*u),u,2.15f,feedback,false);
            }
            return;
        }
        Contact rig=owner(RIG),nav=owner(NAV);
        if(rig!=null&&rig.drag){fan(c,rig);return;}
        if(nav!=null&&nav.drag){fan(c,nav);return;}
        if(expanded){
            for(int k=BAG;k<=PAUSE;k++)tag(c,k);
            int[] slots=q.others(s);
            for(int n=0;n<3;n++)if(slots[n]>=0)card(c,slots[n],q.cardX(n),q.cardY(n),false);
            art.tag(c,handButtonX(),handButtonY(),u,1.64f,txt("手柄","Gamepad"),false);
            if(zeroMode&&q.recenterButton)art.tag(c,zeroCenterX(),zeroCenterY(),u,1.72f,txt("回正","Recenter"),false);
            if(q.gravityButton)art.tag(c,zeroButtonX(),zeroButtonY(),u,2.18f,txt("起飞/降落","Take off/Land"),false);
            button(c,RIG,rig!=null&&rig.held&&q.rigLocator?txt("指路","Locator"):txt("收起","Collapse"));return;
        }
        if(rig==null){
            float z=q.unit(RIG);art.opacity=q.alpha[RIG];
            art.rect(c,q.x[RIG],q.y[RIG],1.04f*z,1.04f*z,.52f*z,0x73092230,0x8885e7ec);
            art.text(c,q.x[RIG],q.y[RIG],.297f*z,"RIG",0xb8c6fbff);art.opacity=100;
        }else button(c,RIG,rig.held?(q.rigLocator?txt("指路","Locator"):"RIG"):"RIG");
        if(route>=0){
            art.tag(c,q.w*.5f,q.t+.7f*u,u,2.64f,txt("结束指路  ×","End locator  ×"),false);
        }
        if(q.navAlways)tag(c,NAV);
        if(q.pauseAlways)tag(c,PAUSE);
        button(c,USE,(q.swipes||zeroMode)?actionLabel(q.map[0]):txt("交互","Interact"));button(c,TK,s[3]!=0?txt("解除","Release"):txt("念力","Kinesis"));
        if(!zeroMode){
            art.opacity=q.alpha[STRIKE];paintStrike(c,u);art.opacity=100;
            if(standbyReload()&&q.standbyMode==RELOAD_SHOW)button(c,MAG,ammoLabel());
        }
        if(s[21]!=0&&!aim&&s[2]==0&&s[3]==0){
            art.hint(c,q.w*.5f,q.h*.49f,q.h,owner(WORLD)!=null);
        }
        if(feedbackEnd>now()&&!feedback.isEmpty())art.tag(c,fx,Math.max(q.t+u,fy-.95f*u),u,1.65f,feedback,true);
        if(zeroMode){
            if(q.recenterButton)art.tag(c,zeroCenterX(),zeroCenterY(),u,1.72f,txt("回正","Recenter"),false);
            if(q.gravityButton)art.tag(c,zeroButtonX(),zeroButtonY(),u,2.18f,txt("起飞/降落","Take off/Land"),false);
        }
        if(aim){
            button(c,AIM,txt("退瞄","Lower weapon"));
            int type=s[16]==0?0:q.item(s,s[16]-1);
            if(type!=0&&s[3]==0)button(c,ALT,toggle(type)?txt("切换","Switch"):txt("副模式","Alt fire"));
            button(c,FIRE,s[3]!=0?txt("投射","Launch"):txt("开火","Fire"));
            if(ready()){
                if(s[16]>0)button(c,RELOAD,txt("换弹","Reload"));
                button(c,STASIS,txt("静滞","Stasis"));
                if(charged()&&!q.hidden[CHARGE]){
                    art.opacity=q.alpha[CHARGE];art.anchor(c,q.x[CHARGE],q.y[CHARGE],q.unit(CHARGE));art.opacity=100;
                }
            }
            if(q.edge&&now()-aimStart<1050){
                float x=q.r-.035f*u;
                art.rect(c,x,q.h*.5f,.05f*u,1.03f*u,.02f*u,0xb077edf2,0);
                art.text(c,x-.63f*u,q.h*.5f,.23f*u,s[3]!=0?txt("轻点放下","Tap to drop"):txt("轻点退瞄","Tap to lower weapon"),0xc2c6fbff);
            }
        }
        utility(c);
        if(diagnosticOverlay)paintDiagnostic(c);
    }
    private void paintDiagnostic(Canvas c){
        float u=Math.max(1,q.u), x=q.l+1.7f*u, y=q.t+1.15f*u, w=3.05f*u, h=.72f*u;
        diag(c,x,y,w,h,"SCENE on="+(active?1:0)+" pane="+screen+" actor="+(s[0]!=0?1:0));
        diag(c,x+3.35f*u,y,w,h,"ZERO s5="+s[5]+" active="+(zeroMode?1:0)+" s1="+s[1]);
        diag(c,x+6.70f*u,y,w,h,"INPUT aim="+s[2]+" link="+s[3]+" use="+s[7]);
        diag(c,x,y+.86f*u,w,h,"WORLD slot="+s[16]+" token="+s[21]+" energy="+s[26]+"/"+s[27]);
        diag(c,x+3.35f*u,y+.86f*u,w,h,"LIFE hp="+s[24]+"/"+s[25]+" pack="+s[28]);
        StringBuilder nz=new StringBuilder("NZ");int shown=0;
        for(int i=0;i<s.length&&shown<14;i++)if(s[i]!=0){
            nz.append(' ').append(i).append('=').append(s[i]);shown++;
        }
        diag(c,x,y+1.72f*u,10.05f*u,h,nz.toString());
    }
    private void diag(Canvas c,float x,float y,float w,float h,String text){
        art.rect(c,x,y,w,h,.12f*q.u,0xc90a1b25,0xff70e1e6);
        art.text(c,x,y,.205f*q.u,text,0xffeffdff);
    }
    private void rigHold(Contact f){
        f.held=true;
        buzz(true);
        invalidate();
    }
    private void locator(int which){
        cancelPath();disarm();expanded=false;route=which;steps=which;
        navNext=now()+1270;navEnd=now()+ROUTE_TAIL_MS+steps*1030;key('B',ROUTE_TAIL_MS+60+steps*1030);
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
        if(keepingGameplay)return new Contact(x<q.w/2?WALK:LOOK,x,y);
        if(screen!=0){
            boolean busy=grid.moving()||station.moving()||direct.moving()||panel.busy();
            panel.stop();
            grid.stop();station.stop();
            int dir=crossHit(x,y);
            if(dir!=-2){
                direct.reset(game);
                java.util.Arrays.fill(pulses,0,4,0L);
                Contact f=new Contact(CROSS,x,y);f.slot=dir;f.version=panel.version;return f;
            }
            for(int j=4;j<panel.row.length;j++)if(panel.row[j]!=null&&near(x,y,px(j),py(j),span(j)/2,.54f)){
                direct.reset(game);
                // A tap made during travel may stop it, but must not apply to an intermediate item.
                if(panel.disabled(j)||(busy||panel.guarded(now()))&&(j==5||j==9||j==10))return new Contact(NONE,x,y);
                Contact f=new Contact(KEY,x,y);f.slot=j;f.version=panel.version;return f;
            }
            if(!panel.grid(s)){direct.reset(game);return new Contact(NONE,x,y);}
            int item=screen==3?SomStation.hit(s,x,y,q.w,q.h):0;
            direct.down(game,s,item,x,y,q.u,now());
            Contact f=new Contact(GRID,x,y);f.version=panel.version;
            f.sector=SomStation.page(s);
            f.context=s[33];f.top=s[34];f.epoch=s[20];f.catalog=s[40];
            return f;
        }
        if(route>=0&&near(x,y,q.w/2,q.t+.7f*q.u,1.4f,.53f)){cancelPath();return new Contact(NONE,x,y);}
        if(zeroMode&&q.recenterButton&&near(x,y,zeroCenterX(),zeroCenterY(),1.05f,.54f))return new Contact(ZC,x,y);
        if(q.gravityButton&&(expanded||zeroMode)&&near(x,y,zeroButtonX(),zeroButtonY(),1.16f,.54f))return new Contact(ZG,x,y);
        if(q.touch(RIG,x,y))return new Contact(RIG,x,y);
        if(expanded){
            for(int i=BAG;i<=PAUSE;i++)if(q.touch(i,x,y))return new Contact(i,x,y);
            if(near(x,y,handButtonX(),handButtonY(),1.05f,.52f))return new Contact(FULL,x,y);
            int[] list=q.others(s);
            for(int i=0;i<3;i++)if(list[i]>=0&&near(x,y,q.cardX(i),q.cardY(i),.98f,.52f)){
                Contact f=new Contact(CARD,x,y);f.slot=list[i];return f;
            }
            return new Contact(OUT,x,y);
        }
        if(now()<waitUI)return new Contact(NONE,x,y);
        if(q.navAlways&&q.touch(NAV,x,y))return new Contact(NAV,x,y);
        if(q.pauseAlways&&q.touch(PAUSE,x,y))return new Contact(PAUSE,x,y);
        if(!zeroMode&&q.touch(STRIKE,x,y))return new Contact(STRIKE,x,y);
        if(q.touch(USE,x,y))return new Contact(USE,x,y);
        if(q.touch(TK,x,y))return new Contact(TK,x,y);
        if(standbyReload()&&q.in(MAG,x,y))return ammoContact(x,y);
        if(aim){
            if(q.touch(AIM,x,y))return new Contact(AIM,x,y);
            if(s[3]==0&&s[16]>0&&q.touch(ALT,x,y))return new Contact(ALT,x,y);
            if(q.touch(FIRE,x,y))return new Contact(FIRE,x,y);
            if(ready()&&s[16]>0&&q.touch(RELOAD,x,y))return new Contact(RELOAD,x,y);
            if(ready()&&q.touch(STASIS,x,y))return new Contact(STASIS,x,y);
            if(ready()&&!q.hidden[CHARGE]&&near(x,y,q.x[CHARGE],q.y[CHARGE],.65f*q.hitUnit(CHARGE)/q.u,.64f*q.hitUnit(CHARGE)/q.u))return new Contact(CHARGE,x,y);
            float mag=q.hitUnit(MAG)/q.u;
            if(s[3]==0&&s[16]>0&&!q.hidden[MAG]&&near(x,y,q.x[MAG],q.y[MAG],.79f*mag,.63f*mag))return ammoContact(x,y);
        }
        if(worldHit(x,y)){
            Contact f=new Contact(WORLD,x,y);f.context=s[21];return f;
        }
        float hz=q.hitUnit(SUIT)/q.u;
        if(!q.hidden[SUIT]&&near(x,y,q.x[SUIT]-(aim&&!q.custom(SUIT)?.044f*q.h:0),q.y[SUIT],hz*(q.custom(SUIT)?.58f:1.31f),hz*(q.custom(SUIT)?.56f:2.23f)))return new Contact(SUIT,x,y);
        return new Contact(x<q.w/2?WALK:LOOK,x,y);
    }

    private void move(Contact f,float x,float y){
        float dx=x-f.sx,dy=y-f.sy,d=(float)Math.hypot(dx,dy),u=q.u;
        boolean first=!f.drag;
        // Keep taps distinct while removing the large dead band that made a
        // short flick feel stuck and caused rapid repeated swipes to vanish.
        // The first accepted event still sends the full displacement from the
        // original contact point, so no motion is lost at the threshold.
        float limit=f.kind==LOOK?(aim?.018f:.035f):f.kind==RIG?.24f:f.kind==USE?.20f:.115f;
        if(d>limit*u)f.drag=true;
        if(f.kind==CROSS){
            int dir=crossHit(x,y);
            if(dir>=0&&dir!=f.slot)buzz(false);
            f.slot=dir;
        }else if(f.kind==NAV||f.kind==RIG){
            if(f.drag){f.held=false;f.sector=q.sector(f.kind,dx,dy);}
        }else if(f.kind==USE&&(q.swipes||zeroMode)){
            int dir=SomLayout.direction(dx,dy,u);
            if(dir>=0){f.outer=true;if(dir!=f.slot)buzz(true);}
            f.slot=dir;
        }else if(f.kind==STRIKE&&!f.firing){
            int dir=SomLayout.swipe(dx,dy,.43f*u);
            if(dir!=0&&dir!=f.slot&&s[3]==0)buzz(true);
            f.slot=dir==0?-1:dir;
        }else if(f.kind==GRID){
            if(f.drag)direct.reset(game);
            if(f.drag&&d>.42f*u&&f.slot<0&&screen==1&&f.version==panel.version&&live()){
                f.slot=1;
                pulse(Math.abs(dx)>Math.abs(dy)?(dx>0?8:4):(dy>0?2:1),100);
            }
        }else{
            if(f.drag&&(f.kind==MAG||f.kind==SUIT||f.kind==CHARGE||f.kind==WORLD||f.kind==OUT)){
                int k=f.sx<q.w/2?WALK:LOOK;
                f.kind=owner(k)==null?k:NONE;
            }
            if(f.kind==WALK){
                if(f.drag)walk(f,dx/u,-dy/u);
            }else if(f.kind==LOOK&&f.drag){
                float a=first?f.sx:f.x,b=first?f.sy:f.y;
                // Aim keeps the existing 1.5x relationship at 100%, while
                // the high experimental range follows the same soft curve.
                float aimFactor=1.5f*sensitivityCurve(q.aimSpeed);
                // Zero-G deliberately reuses normal sensitivity.
                // Touch screens need more travel per sample than a physical
                // stick. Keep the multiplier independent from the launcher
                // percentage so the high experimental values remain useful.
                float delta=2.0f*gain*(aim?aimFactor:1)/q.h;
                if(x!=a||y!=b)game.nativeOverlaySwipe((x-a)*delta,(b-y)*delta);
            }
        }
        f.x=x;f.y=y;
    }
    private void heal(){
        if(canHeal(s)){key('Q',108);showFeedback(q.x[SUIT],q.y[SUIT],"补血");}
    }
    private void reload(){
        if(running&&active&&screen==0&&s[16]!=0&&s[3]==0){
            key('R',108);showFeedback(q.x[RIG],q.y[RIG],txt("换弹","Reload"));
            Log.i("SomJs","reload gesture aim="+aim+" slot="+s[16]);
        }
    }
    private void zeroAxis(int x,int y,String label){
        long t=now();
        if(!running||!active||screen!=0||!zeroMode||s[5]==0||s[3]!=0||t<zeroActionUntil)return;
        zeroActionUntil=t+180;
        zeroRx=x;zeroRy=y;zeroAxisUntil=t+125;send();buzz(true);
        showFeedback(q.x[USE],q.y[USE],label);
        Log.i("SomJs","zeroG action="+label+" axis="+x+","+y);
    }
    private void openPanel(int k){
        if(k==PAUSE)pauseRequestedUntil=now()+MENU_SETTLE_MS;
        expanded=false;disarm();stick.clear();cancelPath();
        pulse(k==PAUSE?START:BACK,110);waitUI=now()+450;
    }
    private void interact(Contact f,long held){
        int index=f.drag?f.slot:held>=330?5:0;
        if(index<0)return; // drag back to center cancels
        int action=q.interactionAction(zeroMode,index);
        Log.i("SomJs","utility gesture="+index+" action="+action);
        switch(action){
            case 1: if(q.interactionDisarm)disarm();pulse(A,106);break;
            case 2: openPanel(BAG);break;
            case 3: case 10:
                if(s[3]!=0)return;
                disarm();melee=action==3?2:1;meleeEnd=now()+590;break;
            case 4: heal();return;
            case 5:
                if(aim)cast(CHARGE);
                else if(s[3]==0&&s[2]==0&&s[26]<s[27]&&s[28]>0)key('C',110);
                else return;
                break;
            case 6:
                if(s[16]==0||s[3]!=0||!active||screen!=0)return;
                // Let the original reload action decide legality. Never force aim or fire.
                key('R',108);Log.i("SomJs","reload gesture aim="+aim);return;
            case 7: cast(TK);break;
            case 8: locator(0);break;
            case 9: openPanel(PAUSE);break;
            case 11: zeroRigAction();break;
            case 12: zeroAxis(0,-32767,txt("回正","Recenter"));return;
            case 13: zeroAxis(0,32767,txt("着地","Land"));return;
            default:return;
        }
        if(index!=0)showFeedback(f.sx,f.sy,actionLabel(action));
    }
    private void finish(Contact f){
        int k=f.kind;long held=now()-f.down;
        if(k==WALK){stick.clear();return;}
        if(keepingGameplay)return;
        if(k==LOOK||k==ALT||f.firing)rightUntil=now()+110;
        if(f.firing){
            if(f.bit==RT&&aim&&held<68)pulse(RT,(int)(78-held));
            return;
        }
        if(k==WORLD){
            if(!f.drag&&held<360&&f.context==s[21]&&worldHit(f.x,f.y)){
                pulse(A,106);buzz(false);
                Log.i("SomJs","world tap token="+s[21]);
            }
            return;
        }
        if(k==LOOK){
            if(!f.drag&&!f.held&&!f.expanded){
                if(f.armed&&aim&&f.edge){
                    if(held<300&&q.onEdge(f.x)){disarm();buzz(false);Log.i("SomJs","edge release");}
                }else if(f.armed&&aim&&s[2]!=0){
                    // Both ends of this tap must belong to the same held/empty state.
                    if(f.context!=0&&s[3]!=0){
                        if(!f.held&&held<325){
                            pulse(q.project?RT:A,106);
                            if(q.kinesisDisarm)disarm();
                        }
                    }else if(f.context==0&&s[3]==0){
                        if(!q.dv)pulse(RT,106);
                        else if(held<325)cast(TK);
                    }
                }else if(!aim&&held<325&&!f.armed)beginAim();
            }
            return;
        }
        if(k==RIG||k==NAV){
            if(f.drag){
                expanded=false;
                if(f.sector>=0){if(k==NAV)locator(f.sector);else select(f.sector);}
            }else if(k==NAV)locator(0);
            else if(f.held||held>=RIG_HOLD_MS){
                if(q.rigLocator){
                    // Commit only when released, so a late drag remains a weapon fan.
                    if(!f.held)rigHold(f);
                    locator(0);Log.i("SomJs","rig hold locator "+q.id());
                }else if(zeroMode){
                    zeroRigAction();
                }else if(!f.expanded){
                    expanded=true;cancelPath();Log.i("SomJs","rig hold opens menu");
                }else{
                    // A short RIG tap only collapses the layer. L3 is reserved
                    // for the explicit long-press zero-G action above.
                    expanded=false;cancelPath();invalidate();
                    Log.i("SomJs","rig collapse zeroG");
                }
            }else{
                expanded=!expanded;cancelPath();
                for(int i=0;i<fingers.size();i++)if(fingers.valueAt(i).kind==LOOK)fingers.valueAt(i).armed=false;
                Log.i("SomJs","rig="+expanded);
            }
            return;
        }
        if(k==ZG){if(!f.drag&&held<700)zeroRigAction();return;}
        if(k==ZC){if(!f.drag&&held<700)zeroAxis(0,-32767,txt("回正","Recenter"));return;}
        if(k==STRIKE){
            int swipe=s[3]==0?SomLayout.swipe(f.x-f.sx,f.y-f.sy,.43f*q.u):0;
            if(q.dv&&s[3]==0&&!aim&&!f.drag&&held<325)swipe=1;
            flashKind=swipe;flashEnd=now()+360;
            Log.i("SomJs","gesture="+swipe);
            if(swipe!=0){disarm();melee=swipe;meleeEnd=now()+590;}
            return;
        }
        if(k==USE&&(q.swipes||zeroMode)){interact(f,held);return;}
        if(k==ALT||k==USE){
            if(f.bit!=0&&held<86)pulse(f.bit,(int)(98-held));
            return;
        }
        boolean shopGrid=k==GRID&&screen==3&&f.sector==SomStation.SHOP;
        if(shopGrid){
            // Selection may change between two taps. The same catalog window still owns the contact.
            game.nativeSom(check);
            if(check[0]==0||(check[1]&0x40000000)!=0||f.sector!=SomStation.page(check)||f.epoch!=check[20]||
                    f.context!=check[33]||f.top!=check[34]||f.catalog!=check[40]||f.drag&&!panel.matches(check)){
                direct.reset(game);return;
            }
        }else if((k==GRID||k==KEY||k==CROSS)&&(!live()||f.version!=panel.version)){
            direct.reset(game);return;
        }
        if(k==CROSS){
            if(f.slot>=0){
                flashKey=f.slot;flashEnd=now()+170;
                pulse(COMMAND[f.slot],108);
            }
            return;
        }
        if(k==GRID&&f.drag&&screen>=2){paneSwipe(f);return;}
        if(f.drag)return;
        switch(k){
            case KEY:
                flashKey=f.slot;flashEnd=now()+170;
                if(panel.named()&&f.slot>=6&&f.slot<=8){
                    panel.choose(f.slot-6,now());break;
                }
                if(f.slot==5)panel.applied(now());
                if(f.slot==8&&screen!=1)pulse(B,108);else pulse(COMMAND[f.slot],108);
                break;
            case GRID:
                if(held<365&&screen==1){
                    grid.tap(f.x,f.y,q,now());
                    Log.i("SomJs","inventory focus="+s[30]+" target="+SomGrid.cell(f.x,f.y,q.w,q.h));
                }
                else if(held<365&&shopGrid)selectAt(f,check);
                else if(held<365&&screen>=2&&f.sector!=0&&f.sector==SomStation.page(s)&&
                        f.epoch==s[20]&&f.context==s[33]&&f.top==s[34])selectAt(f,s);
                else direct.reset(game);
                break;
            case OUT: expanded=false;break;
            case FULL: transition(true,0,true);break;
            case CARD: select(f.slot);break;
            case PAUSE: case BAG:
                openPanel(k);break;
            case AIM: disarm();break;
            case CHARGE:case TK: cast(k);break;
            case STASIS: cast(CHARGE);break;
            case RELOAD: if(held<325)reload();break;
            case MAG: if(held<325&&f.context==s[16])reload();break;
            case SUIT: if(held<325)heal();break;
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
            if(action==MotionEvent.ACTION_DOWN)requestUnbufferedDispatch(e);
            Contact f=down(e.getX(idx),e.getY(idx));f.expanded=expanded||keepingGameplay;
            if(screen!=0&&fingers.size()>0){direct.reset(game);f.kind=NONE;for(int i=0;i<fingers.size();i++)fingers.valueAt(i).kind=NONE;}
            if(owner(f.kind)!=null||owner(RIG)!=null||owner(NAV)!=null)f.kind=NONE;
            if(f.kind!=NONE&&f.kind!=OUT&&f.kind!=WALK)cancelPath();
            if(f.kind==STRIKE||f.kind==KEY||f.kind==USE||f.kind==FIRE||(f.kind==CROSS&&f.slot>=0))buzz(false);
            if(f.kind==LOOK){
                f.armed=aim&&s[2]!=0;
                f.edge=aim&&q.onEdge(f.sx);f.context=s[3];
            }
            if(f.kind==FIRE||(f.kind==STRIKE&&q.dv&&(aim||s[3]!=0))){
                f.firing=true; // down sends RT immediately, no gesture timer
                f.armed=aim;
                if(aim&&s[2]!=0){f.bit=RT;Log.i("SomJs","fire down, link="+s[3]);}
            }
            if(f.kind==USE&&!q.swipes&&!zeroMode){disarm();f.bit=A;}
            if(f.kind==ALT&&aim&&s[2]!=0&&s[3]==0&&s[16]>0)f.bit=RB;
            fingers.put(id,f);
        }else if(action==MotionEvent.ACTION_MOVE){
            for(int i=0;i<e.getPointerCount();i++){
                Contact f=fingers.get(e.getPointerId(i));
                if(f!=null){
                    int h=e.getHistorySize();
                    for(int j=0;j<h;j++)move(f,e.getHistoricalX(i,j),e.getHistoricalY(i,j));
                    move(f,e.getX(i),e.getY(i));
                }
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
