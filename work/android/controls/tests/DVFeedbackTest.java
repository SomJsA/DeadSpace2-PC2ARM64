package io.github.ds2port;

import android.graphics.Canvas;
import android.os.SystemClock;
import static io.github.ds2port.SomLayout.*;

/** Drive the shipping handlers and record input without pressing any real device buttons. */
public final class DVFeedbackTest extends TouchTest {
    private static void press(int button){event(0,0,q.x[button],q.y[button]);}
    private static void release(int button){event(1,0,q.x[button],q.y[button]);}
    private static boolean painted(String label){
        SomArt.labels.clear();pad.onDraw(new Canvas());return SomArt.labels.contains(label);
    }
    private static float position(String name)throws Exception{
        java.lang.reflect.Method m=SomPad.class.getDeclaredMethod(name);
        m.setAccessible(true);return (float)m.invoke(pad);
    }
    private static void rig(boolean dv){
        init(dv);ok(q.rigLocator==dv,"scheme RIG default");
        q.rigLocator=true;press(RIG);tick(500);ok(g.guideStarts==0,"hold is still eligible for a fan");
        release(RIG);ok(g.guideStarts==1&&g.keys['B']&&g.buttons==0,"stationary release starts locator once");
        tick(4001);ok(g.guideStops==1&&!g.keys['B'],"locator times out once");
        init(dv);q.rigLocator=true;g.s[16]=3;tick(22);press(RIG);tick(520);
        float x=q.fanX(RIG,0),y=q.fanY(RIG,0);
        event(2,0,x,y);event(1,0,x,y);
        ok((g.buttons&1)==1&&g.guideStarts==0,"drag after hold selects weapon only");
    }
    private static void reload(boolean dv){
        init(dv);
        for(int mode:new int[]{RELOAD_SHOW,RELOAD_HIDE,RELOAD_OFF}){
            q.standbyMode=mode;
            ok(painted("Reload 0")==(mode==RELOAD_SHOW),"standby visual by mode");
            hit(MAG);ok(g.keys['R']==(mode!=RELOAD_OFF),"standby hit by mode");tick(160);
        }
        aim();q.standbyMode=RELOAD_OFF;
        tap(q.x[MAG],q.y[MAG]);ok(g.keys['R'],"standby off leaves aimed ammo hit active");
    }
    private static void flight(boolean dv)throws Exception{
        init(dv);g.s[5]=1;tick(410);tick(410);
        ok(painted("Recenter")&&painted("Take off/Land"),"both standalone actions default on");
        q.recenterButton=q.gravityButton=false;
        ok(!painted("Recenter")&&!painted("Take off/Land"),"both standalone actions hidden");
        tap(position("zeroCenterX"),position("zeroCenterY"));
        ok(g.ry==0,"hidden recenter has no hit area");
        tap(position("zeroButtonX"),position("zeroButtonY"));
        ok((g.buttons&64)==0,"hidden take-off button has no hit area");
        press(USE);tick(350);
        ok(painted("Melee")&&painted("Reload")&&painted("Stasis")&&painted("Stomp")&&painted("Take off/Land"),"flight cross matches reference");
        release(USE);ok((g.buttons&64)!=0,"hold releases the L3 transition even with bottom buttons off");
        tick(700);
        q.flightVertical=true;
        drag(USE,0,-110);ok(g.ry==-32767,"alternative flight vertical swipes re-center");
        init(dv);hit(USE);ok(g.buttons==4096&&!painted("Interact feedback"),"interact dispatches and has no toast");
        java.lang.reflect.Field expiry=SomPad.class.getDeclaredField("feedbackEnd");
        expiry.setAccessible(true);ok(expiry.getLong(pad)==0,"single interact did not enqueue any overlay feedback");
    }
    private static void openShop(boolean dv,int tab){
        init(dv);
        g.s[4]=3;g.s[20]=2;g.s[32]=8;g.s[33]=tab;g.s[37]=6;g.s[38]=3;g.s[39]=1;g.s[40]=16;
        tick(32);
    }
    private static void shop(boolean dv,int tab){openShop(dv,tab);tick(568);}
    private static void cell(int edge,float x){
        event(edge,0,x,324);
    }
    private static void quickPair(boolean dv){
        for(boolean focusDuringSecond:new boolean[]{false,true}){
            shop(dv,0);cell(0,1198);SystemClock.t+=8;cell(1,1198);
            tick(8);cell(0,1198);
            if(focusDuringSecond){g.s[36]=1;tick(10);}
            else SystemClock.t+=10;
            cell(1,1198);
            ok((g.buttons&4096)==0&&g.requests==1,"fast second tap reuses pending native request");
            if(!focusDuringSecond){tick(10);ok((g.buttons&4096)==0,"wait for actual focus");g.s[36]=1;}
            tick(12);ok((g.buttons&4096)!=0,"within 45ms opens native confirmation after matching focus");
            g.s[32]=28;tick(35);ok((g.buttons&4096)==0,"native dialog never receives a second A");
        }
        shop(dv,0);cell(0,1198);SystemClock.t+=8;cell(1,1198);
        tick(12);cell(0,1315);SystemClock.t+=9;cell(1,1315);
        g.s[36]=2;tick(110);ok((g.buttons&4096)==0,"different item never buys");
        shop(dv,1);cell(0,1084);SystemClock.t+=9;cell(1,1084);
        tick(9);cell(0,1084);SystemClock.t+=9;cell(1,1084);
        tick(30);ok((g.buttons&4096)==0,"inventory cannot double-buy");
        shop(dv,0);cell(0,1084);SystemClock.t+=8;cell(1,1084);
        tick(401);cell(0,1084);SystemClock.t+=9;cell(1,1084);
        tick(30);ok((g.buttons&4096)==0,"expired pair never buys");
    }
    private static void shopRaces(boolean dv){
        shop(dv,0);cell(0,1198);SystemClock.t+=8;cell(1,1198);
        cell(0,1198);g.s[36]=1;SystemClock.t+=8;cell(1,1198);
        tick(12);ok(g.requests==1&&(g.buttons&4096)!=0,"focus changes between overlay poll and second pointer-up");

        openShop(dv,0);cell(0,1084);SystemClock.t+=8;cell(1,1084);
        cell(0,1084);SystemClock.t+=8;cell(1,1084);
        tick(12);ok((g.buttons&4096)==0,"shop transition guard delays confirm");
        tick(192);ok((g.buttons&4096)!=0,"valid double tap survives the transition guard");

        openShop(dv,0);cell(0,1084);SystemClock.t+=8;cell(1,1084);
        cell(0,1084);SystemClock.t+=8;cell(1,1084);
        tick(12);g.s[33]=1;tick(212);
        ok((g.buttons&4096)==0,"pending purchase is canceled on tab change");
    }
    public static void main(String[] args)throws Exception{
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        for(boolean dv:new boolean[]{false,true}){
            rig(dv);reload(dv);flight(dv);quickPair(dv);shopRaces(dv);
        }
        System.out.println("PASS "+checks+" compact-control checks for SomJs and DV");
    }
}
