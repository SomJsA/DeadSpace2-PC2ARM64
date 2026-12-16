"""Run just the touch event handlers with host-side Android stubs, without launching the game."""
from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[2]
src=root/"work/android/java/io/github/ds2port"
import re
test=root/'work/build/TouchOffline.java'
test.parent.mkdir(exist_ok=True,parents=True)
java=(src/'TouchPad.java').read_text(encoding='utf8')
java=java[java.index('final class TouchPad'):]
java=java.replace('    private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);','').replace('android.util.Log.i','Log.i')
java='\n'.join(x for x in java.splitlines() if 'pen.' not in x)
java=java[:java.index('    @Override protected void onDraw')]+java[java.index('    private int stick('):]
java=java.replace('@Override ','')
test.write_text('''package io.github.ds2port;
import java.util.*;
class View {
 View(GameActivity g){} int getWidth(){return 2376;} int getHeight(){return 1080;}
 void invalidate(){} void requestUnbufferedDispatch(MotionEvent e){} void setContentDescription(String s){}
 void removeCallbacks(Runnable r){} void postDelayed(Runnable r,long n){}
}
class SparseArray<T> extends TreeMap<Integer,T>{ T valueAt(int i){return get(keyAt(i));} int keyAt(int i){return (int)keySet().toArray()[i];} }
record RectF(float a,float b,float c,float d){boolean contains(float x,float y){return a<=x&&x<c&&b<=y&&y<d;}}
class Log {static void i(String a,String b){}}
class SystemClock {static long uptimeMillis(){return 0;}}
class GameActivity {
 int x,y,buttons; float dx,dy; boolean active;
 void nativeOverlayPad(boolean a,int b,int l,int r,int u,int v,int i,int j){active=a;buttons=b;x=u;y=v;}
 void nativeOverlaySwipe(float a,float b){dx+=a;dy+=b;}
 void padLook(float a,float b){} void padKey(int a,boolean b){}
}
class MotionEvent {
 static final int ACTION_DOWN=0,ACTION_MOVE=2,ACTION_UP=1,ACTION_POINTER_DOWN=5,ACTION_POINTER_UP=6,ACTION_CANCEL=3;
 int a,i; float[] c;
 MotionEvent(int action,int index,float... coords){a=action;i=index;c=coords;}
 int getActionMasked(){return a;} int getActionIndex(){return i;} int getPointerCount(){return c.length/2;}
 int getPointerId(int j){return 30+j;} float getX(int j){return c[j*2];} float getY(int j){return c[j*2+1];}
}
''' + java + '''
public class TouchOffline {
 static GameActivity g=new GameActivity();
 static TouchPad p=new TouchPad(g);
 static void touch(int a,int i,float... c){p.onTouchEvent(new MotionEvent(a,i,c));}
 public static void main(String... args){
  p.onSizeChanged(2376,1080,0,0);
  touch(0,0,860,720); assert g.active && g.x==0 && g.y==0;
  touch(2,0,860,665); assert g.y>8000 && g.y<26000 && g.buttons==0;
  touch(5,1,860,520,1640,640); assert g.y==32767 && g.buttons==256 && g.dx==0;
  touch(2,0,860,520,1430,560); assert g.dx<0 && g.dy>0 && g.buttons==256;
  float dx=g.dx;
  touch(2,0,860,520,1430,560); assert g.dx==dx;
  touch(2,0,1300,480,800,560); assert g.x>0 && g.y>0 && g.dx<dx;
  touch(6,1,860,520,800,560); assert g.y==32767 && g.buttons==256;
  touch(1,0,860,520); assert g.buttons==0 && g.y==0;
  touch(0,0,380,700);touch(2,0,380,480);touch(3,0); assert g.buttons==0 && g.active;
  touch(0,0,192,100);touch(0,0,269,615); assert g.buttons==256;
  touch(0,0,192,100);assert !g.active;
  touch(0,0,480,100);assert g.active;
  touch(0,0,2210,100);assert !g.active;
  touch(0,0,2210,100);assert g.active;
  System.out.println("OK smart anchoring, swipe, stationary, crossing, pointer release, cancel, mode switching, hide and restore");
 }
}''',encoding='utf8')
output=test.parent/"stick-tests"
subprocess.run(["javac","-encoding","UTF-8","-d",output,src/"MoveStick.java",test],check=True)
subprocess.run(["java","-ea","-cp",output,"io.github.ds2port.TouchOffline"],check=True)
