package io.github.ds2port;

import android.os.SystemClock;
import static io.github.ds2port.SomLayout.*;

/** Exercise the same contact handler and polling clock as the Android view. */
public final class RigTest extends TouchTest {
    private static void start(){event(0,0,q.x[RIG],q.y[RIG]);}
    private static void stop(){event(1,0,q.x[RIG],q.y[RIG]);}
    private static boolean menu()throws Exception{
        java.lang.reflect.Field f=SomPad.class.getDeclaredField("expanded");
        f.setAccessible(true);
        return f.getBoolean(pad);
    }
    private static void guide(){
        ok(g.keys['B'] && g.buttons==0 && g.guideStarts==1 && g.guideStops==0,"one held locator, no L3");
    }
    private static void clear(){
        ok(!g.keys['B'] && g.guideStarts==1 && g.guideStops==1 && g.buttons==0,"one release");
    }
    public static void main(String[] args)throws Exception{
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        for(boolean dv:new boolean[]{false,true}){
            init(dv);start();tick(459);stop();
            ok(menu() && !g.keys['B'] && g.buttons==0,"short tap opens weapons");
            hit(RIG);ok(!menu(),"tap closes weapons");
            start();tick(459);ok(!g.keys['B'],"no early guide");tick(1);guide();
            for(int i=0;i<7;i++){tick(950);guide();}
            stop();guide();tick(3999);guide();tick(1);clear();
            ok(!menu(),"no expanded menu or restart on release");
            init(dv);start();SystemClock.t+=461;stop();guide();
            tap(q.w/2,q.t+.7f*q.u);clear();
            init(dv);start();tick(600);guide();event(3,0,0,0);clear();
            init(dv);start();tick(600);guide();pad.onWindowFocusChanged(false);clear();
            init(dv);start();tick(600);guide();g.s[4]=1;tick(32);clear();
            init(dv);start();tick(470);guide();
            event(2,0,q.fanX(RIG,0),q.fanY(RIG,0));event(1,0,q.fanX(RIG,0),q.fanY(RIG,0));
            guide();tick(4010);clear();
            init(dv);g.s[16]=3;tick(15);start();event(2,0,q.fanX(RIG,0),q.fanY(RIG,0));tick(660);
            event(1,0,q.fanX(RIG,0),q.fanY(RIG,0));
            ok(g.guideStarts==0 && (g.buttons&1)!=0 && (g.buttons&64)==0,"drag selects weapon only");
            for(boolean enable:new boolean[]{false,true}){
                init(dv);q.rigLocator=enable;hit(RIG);start();tick(570);
                ok(menu() && !g.keys['B'] && g.buttons==0,"expanded hold waits");
                stop();ok(!menu() && g.buttons==64 && g.guideStarts==0,"expanded L3");
                tick(136);ok(g.buttons==0,"short L3 pulse");
                init(dv);q.rigLocator=enable;q.navAlways=false;
                start();tick(500);stop();
                if(enable)guide();else ok(g.buttons==64 && !g.keys['B'],"disabled restores L3");
                init(dv);q.rigLocator=enable;q.navAlways=true;q.place();hit(NAV);guide();
            }
            init(dv);aim();start();tick(550);guide();ok(g.lt==0 && g.rt==0,"guide releases aim");
            stop();pad.reset();clear();
        }
        System.out.println("PASS "+checks+" RIG checks, two profiles, toggle, timing, drag, cancel and L3");
    }
}
