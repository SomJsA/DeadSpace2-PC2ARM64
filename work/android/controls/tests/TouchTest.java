package io.github.ds2port;
import static io.github.ds2port.SomLayout.*;
import android.graphics.Canvas;
import android.view.MotionEvent;
import android.view.WindowInsets;
import android.os.SystemClock;

class TouchPad {
    TouchPad(GameActivity a){}
    void configure(int m,int s,int o){}
    void onSizeChanged(int w,int h,int oldW,int oldH){}
    WindowInsets onApplyWindowInsets(WindowInsets i){return i;}
    void onDetachedFromWindow(){}
    void onWindowFocusChanged(boolean focus){}
    boolean hasWindowFocus(){return true;}
    void resume(){} void reset(){} void invalidate(){}
    void post(Runnable r){}void postDelayed(Runnable r,int ms){}void removeCallbacks(Runnable r){}
    void setContentDescription(String s){}void performHapticFeedback(int c){}
    boolean onTouchEvent(MotionEvent e){return false;}
    void onDraw(Canvas c){}
}
class SomArt {
    void cross(Object...a){}
    static final int SKY=1,HOT=2,BG=3;
    int opacity;
    static void fit(Object p,SomLayout q){q.fit(2376,1080,90,121,90,75);}
    void rect(Object...a){}void ring(Object...a){}static int tags;void tag(Object...a){tags++;}
    void anchor(Object...a){}void text(Object...a){}void hint(Object...a){}
}
class SomMeter {
    void clear(SomLayout q){} void track(GameActivity a,SomLayout q,SomPad p,long t){}
}
class SomProfiles {
    static SomLayout load(GameActivity a,boolean dv){return a.q=new SomLayout(dv);}
}
class GameActivity {
    int[] s=new int[220];
    int buttons,lt,rt,lx,ly;
    float x,y;
    boolean[] keys=new boolean[256];
    SomLayout q;
    void nativeSom(int[] out){System.arraycopy(s,0,out,0,s.length);}
    void nativeOverlayPad(boolean active,int b,int l,int r,int x,int y,int u,int v){
        buttons=b;lt=l;rt=r;lx=x;ly=y;
    }
    void nativeOverlaySwipe(float dx,float dy){x+=dx;y+=dy;}
    void nativeWheel(int d){}
    int guideStarts,guideStops;
    void padKey(int vk,boolean down){
        if(vk=='B'){if(down)guideStarts++;else guideStops++;}
        keys[vk]=down;
    }
    boolean nativeFocus(int[] data,int id,int off){return true;}
}
public class TouchTest {
    static int checks;
    static GameActivity g;
    static SomLayout q;
    static SomPad pad;
    static java.lang.reflect.Method poll;
    static void ok(boolean c,String msg){if(!c)throw new AssertionError(msg);checks++;}
    static void tick(int ms){
        SystemClock.t+=ms;
        try{poll.invoke(pad);}catch(Exception e){throw new RuntimeException(e);}
    }
    static void event(int a,int id,float x,float y){pad.onTouchEvent(new MotionEvent(a,id,x,y));}
    static void tap(float x,float y){event(0,0,x,y);SystemClock.t+=42;event(1,0,x,y);}
    static void hit(int k){tap(q.x[k],q.y[k]);}
    static void drag(int k,float x,float y){
        event(0,0,q.x[k],q.y[k]);event(2,0,q.x[k]+x,q.y[k]+y);
        event(1,0,q.x[k]+x,q.y[k]+y);
    }
    static void init(boolean dv){
        g=new GameActivity();
        g.s[0]=g.s[6]=g.s[16]=g.s[8]=1;g.s[26]=20000;g.s[27]=40000;
        g.s[28]=1;g.s[29]=2;g.s[24]=100000;g.s[25]=50000;
        pad=new SomPad(g,dv);q=g.q;pad.configure(dv?4:3,100,100);pad.onSizeChanged(2376,1080,0,0);pad.resume();tick(30);
    }
    static void aim(){
        tap(1520,540);ok(g.lt==255&&g.rt==0,"raise");g.s[2]=1;tick(180);
    }
    public static void main(String[] args)throws Exception{
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        for(boolean dv:new boolean[]{true,false}){
            for(int[] s:new int[][]{{2376,1080,211,121,90,96},{1334,750,0,20,0,15},{1440,1080,0,60,0,40},{1920,1080,82,54,0,60},{2220,1080,40,110,48,60},{900,720,0,0,0,40}}){
                SomLayout b=new SomLayout(dv);b.fit(s[0],s[1],s[2],s[3],s[4],s[5]);
                for(int k=0;k<COUNT;k++){
                    ok(b.overlaps(k)==-1,"collision "+dv+" "+s[0]+" "+k+" "+b.overlaps(k));
                    ok(b.touch(k,b.x[k],b.y[k])!=b.hidden[k],"hidden "+k);
                }
            }
            init(dv);aim();
            event(0,0,1700,520);event(2,0,1704,520);event(2,0,1712,520);event(1,0,1712,520);
            ok(Math.abs(g.x-12f/1080)<.00001f,"first aim delta");ok(g.rt==0&&!g.keys['F'],"no shot on drag");
            event(0,0,1740,500);event(2,0,2220,500);event(1,0,2220,500);
            ok(g.lt==255&&g.rt==0,"drag into edge");
            event(0,0,2220,500);event(2,0,2120,500);event(1,0,2120,500);
            ok(g.lt==255&&g.rt==0,"edge drag");
            tap(q.x[MAG]+.91f*q.u,q.y[MAG]);ok(g.keys['R'],"enlarged reload");
            tick(200);ok(!g.keys['R'],"reload released");
            event(0,0,q.x[ALT],q.y[ALT]);ok((g.buttons&512)!=0,"alt down");tick(350);
            ok((g.buttons&512)!=0,"alt hold");event(1,0,q.x[ALT],q.y[ALT]);ok((g.buttons&512)==0,"alt up");
            init(dv);aim();event(0,0,320,760);event(2,0,320,940);
            ok(g.lt>0&&g.ly<0,"backward retains aim");event(1,0,320,940);
            event(0,0,320,760);event(2,0,320,560);ok(g.lt==0,"forward releases");
            init(dv);aim();g.s[3]=1;tick(50);
            event(0,0,325,760);event(2,0,325,570);ok(g.lt==255,"link protects aim");
            init(dv);hit(SUIT);ok(g.keys['Q'],"heal injured");
            init(dv);g.s[25]=g.s[24];tick(10);hit(SUIT);ok(!g.keys['Q'],"skip full");
            init(dv);g.s[29]=0;tick(10);hit(SUIT);ok(!g.keys['Q'],"no pack");
            init(dv);drag(USE,-100,0);ok(g.keys['Q']&&g.buttons==0,"swipe heal");
            init(dv);drag(USE,0,-110);ok(g.buttons==32,"swipe bag");
            init(dv);drag(USE,100,0);ok(g.keys['C'],"charge");
            init(dv);drag(USE,0,110);tick(40);ok((g.buttons&512)!=0,"stomp");
            init(dv);event(0,0,q.x[USE],q.y[USE]);event(2,0,q.x[USE]+100,q.y[USE]);event(1,0,q.x[USE],q.y[USE]);
            ok(!g.keys['C']&&g.buttons==0,"cancel radial");
            init(dv);hit(USE);ok(g.buttons==4096,"tap interact");tick(160);ok(g.buttons==0,"interact release");
            init(dv);q.swipes=false;event(0,0,q.x[USE],q.y[USE]);tick(550);
            ok(g.buttons==4096,"held interact");event(1,0,q.x[USE],q.y[USE]);ok(g.buttons==0,"held release");
            init(dv);q.map[5]=9;event(0,0,q.x[USE],q.y[USE]);tick(350);event(1,0,q.x[USE],q.y[USE]);ok(g.buttons==16,"custom hold");
            init(dv);aim();hit(CHARGE);tick(40);ok(g.keys['C'],"stasis");
        }
        init(true);tap(1520,540);event(0,0,q.x[STRIKE],q.y[STRIKE]);tick(20);ok(g.rt==0,"no melee while raising");
        g.s[2]=1;tick(20);ok(g.rt==255,"held trigger starts as aim becomes ready");event(1,0,q.x[STRIKE],q.y[STRIKE]);
        init(true);tap(1520,540);hit(STRIKE);g.s[2]=1;tick(100);ok(g.rt==0,"no queued shot after release");
        init(true);aim();
        event(0,0,q.x[STRIKE],q.y[STRIKE]);ok(g.rt==255,"immediate down");
        event(5,1,340,680);event(2,1,340,500);ok(g.lt==255&&g.ly>0&&g.rt>0,"shoot and run");
        event(5,2,1530,480);event(2,2,1560,470);tick(430);
        ok(g.rt==255&&g.lt==255&&g.x>0&&g.y>0,"three fingers");
        event(6,0,q.x[STRIKE],q.y[STRIKE]);ok(g.rt==0&&g.lt==255,"release fire");
        event(6,2,1560,470);event(2,1,340,490);ok(g.lt==255,"no delayed drop");
        event(1,1,340,490);tap(2180,480);ok(g.lt==0&&g.rt==0,"edge exits");
        init(true);aim();tap(1670,530);tick(35);ok(g.keys['F']&&g.rt==0,"tap kinesis");
        init(true);aim();g.s[3]=1;tick(50);tap(1650,530);ok(g.buttons==4096&&g.rt==0,"collect");
        init(true);aim();q.project=true;g.s[3]=1;tick(50);tap(1650,530);ok(g.rt==255,"throw");
        init(true);aim();event(0,0,q.x[STRIKE],q.y[STRIKE]);event(3,0,0,0);ok(g.rt==0&&g.lt==0,"cancel clears");
        init(true);hit(STRIKE);tick(40);ok(g.rt==255,"tap punch");
        init(false);aim();tap(1700,525);ok(g.rt==255,"two thumb fire");
        init(false);aim();event(0,0,1650,480);tick(200);ok(g.rt==0,"prehold");tick(20);ok(g.rt==255,"held shot");event(1,0,1650,480);
        ok(g.rt==0,"two thumb release");
        init(false);aim();q.edge=true;event(0,0,2210,510);tick(450);ok(g.rt==0,"edge hold cannot shoot");event(1,0,2210,510);ok(g.lt==255,"edge hold ignored");
        System.out.println("PASS "+checks+" input and layout checks");
    }
}
