"""Run the packaged Java input methods against a recording overlay bridge."""
from pathlib import Path
import subprocess
import sys

ROOT=Path("F:/DS2-Android-DSH")
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/"work/android/controls"))
from build48 import v

def method(source, name):
    start=source.index(name)
    begin=source.index("{",start)
    depth=1
    for index in range(begin+1,len(source)):
        depth+=(source[index]=="{")-(source[index]=="}")
        if depth==0:
            return source[start:index+1]+"\n"
    raise AssertionError(name)

COMMON="""
public class TouchAudit {
    static final int RT=65536,LB=256,USE=2,MAG=7;
    static class Log {static void i(String a,String b){}}
    static class Contact {int bit;}
    static class Fingers extends java.util.ArrayList<Contact> {
        Contact valueAt(int index){return get(index);}
    }
    static class Game {
        int calls,rx,ry,lx,ly,mask,keys;
        boolean active;
        void nativeOverlayPad(boolean enabled,int b,int lt,int rt,int l,int m,int r,int s){
            calls++;active=enabled;mask=b;lx=l;ly=m;rx=r;ry=s;
        }
        void padKey(int key,boolean down){if(!down)keys++;}
    }
    static class Stick {int x,y;boolean sprint;void clear(){x=y=0;sprint=false;}}
    static class Direct {boolean reset;void reset(Game g){reset=true;}}
    static class Layout {float[] x=new float[15],y=new float[15];boolean[] hidden=new boolean[15];}
    int[] s=new int[220];
    long[] pulses=new long[17],keys=new long[256];
    long zeroAxisUntil;
    int lx,ly,zeroRx,zeroRy,lastRx,lastRy,pending,melee,lastFlags=-1;
    boolean running=true,aim,zeroMode,manual,route;
    Stick stick=new Stick();
    Game game=new Game();
    Fingers fingers=new Fingers();
    Direct direct=new Direct();
    Layout q=new Layout();
    boolean legacy(){return manual;}
    void cancelPath(){route=false;}
    void showFeedback(float a,float b,String c){}
    String txt(String a,String b){return b;}
    static void check(boolean value){if(!value)throw new AssertionError();}
"""
OLD_MAIN="""
    public static void main(String[] args){
        TouchAudit t=new TouchAudit();
        t.send();t.zeroRy=32767;t.send();
        check(t.game.ry==0&&t.game.calls==1);
        System.out.println("R56 reproduces a dropped right-axis-only update");
    }
}
"""
NEW_MAIN="""
    public static void main(String[] args){
        TouchAudit t=new TouchAudit();
        t.send();t.zeroRy=32767;t.send();
        check(t.game.ry==32767&&t.game.calls==2);
        t.send();check(t.game.calls==2);
        t.zeroRy=0;t.send();check(t.game.ry==0&&t.game.calls==3);
        t.stick.x=12000;t.stick.sprint=true;
        t.fingers.add(new Contact());t.fingers.get(0).bit=RT;
        t.pulses[6]=100;t.keys[82]=100;t.route=true;t.pending=11;t.melee=2;
        t.setZeroMode(true);t.send();
        check(t.zeroMode&&t.game.active&&t.game.mask==0&&t.game.lx==0&&t.game.ly==0);
        check(t.fingers.isEmpty()&&!t.route&&t.pending==0&&t.melee==0);
        check(t.game.keys==1&&t.direct.reset&&t.keys[82]==0&&t.pulses[6]==0);
        t.fingers.add(new Contact());t.setZeroMode(true);check(t.fingers.size()==1);
        t.setZeroMode(false);check(t.fingers.isEmpty()&&!t.zeroMode);
        t.manual=true;int calls=t.game.calls;t.setZeroMode(true);check(t.game.calls==calls);
        t.manual=false;t.setZeroMode(false);
        t.s[16]=1;check(t.standbyReload());
        t.s[3]=1;check(!t.standbyReload());t.s[3]=0;
        t.s[2]=1;check(!t.standbyReload());t.s[2]=0;
        t.zeroMode=true;check(!t.standbyReload());t.zeroMode=false;
        t.q.hidden[MAG]=true;check(!t.standbyReload());t.q.hidden[MAG]=false;
        t.s[16]=5;check(!t.standbyReload());
        System.out.println("PASS: right-axis press and release, duplicate suppression, stale input reset, manual pad and reload guards");
    }
}
"""

out=Path(sys.argv[1])
jdk=Path(v.ENV["JAVA_HOME"])/"bin"
for label, main, source in (("before",OLD_MAIN,ROOT/"work/build/d76/t1/src"),("after",NEW_MAIN,Path(sys.argv[2]))):
    case=out/label
    case.mkdir(parents=True)
    som=(source/"SomPad.java").read_text(encoding="utf-8")
    names=["private void send()"]
    if label=="after":
        names+=["private void releaseKeys()","private void setZeroMode(","private boolean standbyReload()"]
    text=COMMON+"".join(method(som,name) for name in names)+main
    file=case/"TouchAudit.java"
    file.write_text(text,encoding="utf-8")
    subprocess.run([str(jdk/"javac.exe"),"-encoding","UTF-8","-d",str(case),str(file)],check=True)
    subprocess.run([str(jdk/"java.exe"),"-cp",str(case),"TouchAudit"],check=True)
