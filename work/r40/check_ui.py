"""Deterministic host checks for production SomPad methods. No device, no game data.
Only framework types, the native input sink, and async sampling are stubbed."""
from pathlib import Path
from subprocess import run
import pack
here=Path(__file__).parent.resolve()
d=pack.BUILD/'checks'/'events'
d.mkdir(parents=True,exist_ok=True)
jdk=Path(pack.v.ENV['JAVA_HOME'])/'bin'
src=(here/'SomPad.java').read_text('utf8')
src='\n'.join(t for t in src.splitlines() if not t.startswith('import android.'))
(d/'SomPad.java').write_text(src,encoding='utf8')
(d/'Events.java').write_text("""package io.github.ds2port;
import static io.github.ds2port.SomLayout.*;
import java.util.*;
class Canvas {}
class Log{static int i(String s,String t){return 0;}}
class SystemClock {static long time=500;static long uptimeMillis(){return time;}}
class WindowInsets{}
class SparseArray<T> extends TreeMap<Integer,T> {
    T valueAt(int i){return new ArrayList<T>(values()).get(i);}
}
class TouchPad {
    TouchPad(GameActivity a){}
    void configure(int m,int s,int a){}
    protected void onSizeChanged(int w,int h,int ow,int oh){reset();resume();}
    public WindowInsets onApplyWindowInsets(WindowInsets w){return w;}
    void resume(){}void reset(){}
    protected void onDetachedFromWindow(){}
    public void onWindowFocusChanged(boolean b){}
    protected void onDraw(Canvas c){}
    public boolean onTouchEvent(MotionEvent e){return true;}
    Object getContext(){return null;}void setContentDescription(String s){}void invalidate(){}
    Runnable posted;
    void post(Runnable r){posted=r;}void removeCallbacks(Runnable r){if(r==posted)posted=null;}
    void postDelayed(Runnable r,long t){posted=r;}boolean hasWindowFocus(){return true;}
}
class SomArt {
    static final int SKY=0,HOT=0,BG=0;
    void text(Object... a){}void anchor(Object... a){}void tag(Object... a){}
    void ring(Object... a){}void rect(Object... a){}
    static void load(Object v,SomLayout q){}
    static void fit(Object v,SomLayout q){q.fit(2376,1080,211,120,90,96);}
}
class SomMeter{void clear(SomLayout q){}void track(GameActivity g,SomLayout q,SomPad v,long t){}}
class GameActivity {
    int bits,lt,rt,x,y,scroll,swipe,pressed;
    int[] s=new int[220], keys=new int[256]; boolean[] held=new boolean[256];
    void nativeOverlayPad(boolean b,int flags,int l,int r,int xx,int yy,int a,int c){bits=flags;lt=l;rt=r;x=xx;y=yy;pressed|=bits;}
    void nativeOverlaySwipe(float dx,float dy){swipe++;}
    void nativeSom(int[] dest){System.arraycopy(s,0,dest,0,s.length);}
    void nativeWheel(int i){scroll+=i;}
    void padKey(int vk,boolean b){if(b)keys[vk]++;held[vk]=b;}
}
class MotionEvent {
    static final int ACTION_DOWN=0,ACTION_POINTER_DOWN=5,ACTION_MOVE=2,ACTION_UP=1,ACTION_POINTER_UP=6,ACTION_CANCEL=3;
    int a,id;float x,y;
    MotionEvent(int p,int k,float u,float v){id=p;a=k;x=u;y=v;}
    int getActionMasked(){return a;}int getActionIndex(){return 0;}int getPointerCount(){return 1;}
    int getPointerId(int i){return id;}
    float getX(int i){return x;}float getY(int i){return y;}
    float getX(){return x;}float getY(){return y;}
}
public class Events {
    static GameActivity g=new GameActivity();
    static SomPad p=new SomPad(g);static SomLayout q=new SomLayout();
    static int count;
    static void ok(boolean b,String m){if(!b)throw new AssertionError(m);count++;}
    static void advance(int ms){
        for(int i=0;i<ms;i+=32){SystemClock.time+=32;if(p.posted!=null)p.posted.run();}
    }
    static void e(int id,int a,float x,float y){p.onTouchEvent(new MotionEvent(id,a,x,y));}
    static void tap(float x,float y){e(0,0,x,y);advance(32);e(0,1,x,y);}
    static void tap(int k){tap(q.x[k],q.y[k]);}
    static void drag(int k,float dx,float dy){e(0,0,q.x[k],q.y[k]);e(0,2,q.x[k]+dx,q.y[k]+dy);e(0,1,q.x[k]+dx,q.y[k]+dy);}
    static void aimed(){tap(1650,525);ok(g.lt>0&&g.rt==0,"first tap");g.s[2]=1;advance(120);}
    static void clear(){e(0,3,0,0);g.s[2]=g.s[3]=g.s[4]=0;g.pressed=0;advance(160);}
    public static void main(String[] args){
        SomArt.fit(p,q);g.s[0]=1;g.s[6]=31;g.s[8]=1;g.s[10]=9;g.s[12]=4;g.s[14]=5;g.s[16]=3;
        g.s[24]=50;g.s[25]=100;g.s[26]=20;g.s[27]=80;g.s[28]=1;g.s[29]=2;
        p.onSizeChanged(2376,1080,0,0);advance(160);
        e(0,0,1650,525);e(0,2,1745,565);e(0,1,1745,565);ok(g.lt==0&&g.swipe>0,"pan not aim");
        aimed();tap(1650,525);ok(g.rt==255,"tap while aimed");advance(200);ok(g.rt==0,"rt release");
        e(0,0,425,740);e(0,2,425,694);ok(g.lt>0&&g.y>0&&g.y<32767,"walk");
        e(0,2,425,525);ok(g.lt==0&&g.y==32767&&(g.bits&256)!=0,"sprint");
        e(0,1,425,525);ok(g.y==0&&g.bits==0,"stop");
        clear();aimed();g.s[3]=1;advance(32);e(0,0,400,735);e(0,2,400,520);
        ok(g.lt>0&&g.y>0&&(g.bits&256)==0,"preserve kinesis");
        e(0,1,400,520);tap(TK);ok(g.lt==0&&g.rt==0&&g.keys['F']==0,"release not throw");
        clear();tap(TK);advance(96);ok(g.keys['F']==0,"cast waits for aim");g.s[2]=1;advance(70);
        ok(g.keys['F']==1,"cast after aim");tap(MAG);ok(g.keys['R']==1,"reload");
        tap(ALT);ok((g.bits&512)!=0,"secondary");clear();
        tap(SUIT);ok(g.keys['Q']==1,"heal");advance(160);g.s[24]=100;advance(40);tap(SUIT);ok(g.keys['Q']==1,"no heal if full");
        g.s[24]=15;advance(80);drag(SUIT,230,90);ok(g.keys['Q']==1&&g.x==0,"drag not heal");
        aimed();tap(CHARGE);advance(60);ok(g.keys['C']==1,"stasis");
        g.s[26]=0;advance(210);tap(CHARGE);ok(g.lt==0,"prepare pack");
        g.s[2]=0;advance(63);ok(g.keys['C']==2,"only recharge");
        advance(160);ok(g.lt==0,"wait for meter");g.s[26]=50;advance(60);ok(g.lt>0,"resume after charge");
        g.s[2]=1;advance(156);ok(g.keys['C']==3,"stasis after recharge");
        clear();tap(RIG);ok(g.pressed==0,"RIG not pause");tap(q.cardX(0),q.cardY(0));ok(g.bits==1,"top card");
        for(int i=0;i<4;i++){clear();drag(RIG,q.fanX(RIG,i)-q.x[RIG],q.fanY(RIG,i)-q.y[RIG]);ok(g.bits==(i==2?0:DPAD[i]),"fan "+i);}
        clear();e(0,0,q.x[RIG],q.y[RIG]);advance(620);e(0,2,q.x[RIG]-200,q.y[RIG]);e(0,1,q.x[RIG],q.y[RIG]);
        ok(g.pressed==0,"center cancel after hold");e(0,0,q.x[RIG],q.y[RIG]);advance(620);e(0,1,q.x[RIG],q.y[RIG]);ok(g.bits==64,"flight only");
        clear();tap(RIG);tap(BAG);ok(g.bits==32,"bag");g.s[4]=1;advance(60);ok(g.bits==0&&g.lt==0,"enter modal");
        g.s[30]=1;g.s[31]=25;tap(1340,257);ok(g.bits==0,"grid does not confirm");
        advance(80);ok(g.bits==8,"move right");advance(252);ok(g.bits==0,"stalled focus never repeats");
        g.s[30]=2;advance(150);ok(g.bits==0,"stop at second");
        g.s[30]=0;clear();
        for(int capacity:new int[]{1,8,10,13,15,17,20,25}){
            for(int from=1;from<=capacity;from++)for(int target=1;target<=capacity;target++){
                SomGrid grid=new SomGrid();
                grid.tap(q.w/2+q.h*(.05f+.091f*((target-1)%5)),q.h*(.235f+.094f*((target-1)/5)),q,0);
                int current=from;
                for(int step=0;step<10;step++){
                    int dir=grid.advance(current,capacity,210*step);
                    if(dir==0)break;
                    int col=(current-1)%5;int last=current;
                    current+=dir==1?-5:dir==2?5:dir==4?-1:dir==8?1:500;
                    ok(current>0&&current<=capacity&&(dir!=4||col>0)&&(dir!=8||col<4),"bounded step");
                    ok(grid.advance(last,capacity,210*step+198)==0,"needs acknowledgement");
                }
                ok(current==target,"grid "+from+" to "+target);
            }
        }
        g.s[4]=2;g.s[32]=4;g.s[33]=1;g.s[34]=6;g.s[39]=1;advance(140);
        tap(1260,500);advance(45);ok(g.bits==2,"RIG first move");
        tap(q.r-.86f*q.u,q.b-.72f*q.u);advance(260);
        ok((g.pressed&4096)==0,"no confirm while moving");
        clear();
        g.s[4]=3;g.s[32]=8;g.s[33]=0;g.s[34]=0;g.s[35]=0;g.s[36]=0;g.s[37]=6;g.s[38]=3;g.s[39]=1;g.s[40]=16;
        advance(130);tap(1552,441);advance(62);ok(g.bits==8,"shop right");advance(810);
        ok(g.bits==0&&(g.pressed&~15)==0,"no repeat on stale shop");
        clear();g.s[4]=3;advance(140);tap(1680,553);advance(420);
        ok(g.pressed==0,"shop blank");
        tap(1552,441);g.s[32]=14;advance(230);
        ok(g.pressed==0,"popup canceled before first directional pulse");
        clear();tap(RIG);tap(PAUSE);ok(g.bits==16,"pause");
        clear();drag(STRIKE,3,-110);advance(48);ok(g.rt==255,"up swipe");
        clear();drag(STRIKE,0,105);advance(48);ok(g.bits==512,"down swipe");
        clear();tap(RIG);drag(NAV,200,340);advance(3600);ok(g.scroll==2&&g.held['B'],"two nav steps");
        clear();ok(!g.held['B'],"cancel locator");
        tap(RIG);drag(NAV,0,355);advance(130);p.reset();advance(4900);
        ok(g.scroll==2&&!g.held['B']&&g.lt==0&&g.rt==0&&g.bits==0&&p.posted==null,"pause cleanup");
        System.out.println("PASS SomPad "+count+" checks");
    }
}
""",encoding='utf8')
paths=[here/'SomLayout.java',here/'SomGrid.java',here/'SomStation.java',here/'TestSom.java',pack.J/'MoveStick.java',d/'SomPad.java',d/'Events.java']
run([jdk/'javac.exe','-encoding','UTF-8','-d',d,*paths],check=True)
for entry in ['TestSom','Events']:
    run([jdk/'java.exe','-cp',d,'io.github.ds2port.'+entry],check=True)
