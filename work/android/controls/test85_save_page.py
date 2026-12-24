"""Exercise the real Android TouchPad against in-game save screen state transitions."""

import ast
from pathlib import Path
import sys
import tempfile

from test84_menu_context import STUB
from build48 import v


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
JAVA = Path(v.ENV["JAVA_HOME"]) / "bin"

VIEW = '''public class View {
    public View(Object context){}
    public int getWidth(){return 2376;} public int getHeight(){return 1080;}
    protected void onSizeChanged(int w,int h,int oldW,int oldH){}
    public WindowInsets onApplyWindowInsets(WindowInsets insets){return insets;}
    protected void onDraw(android.graphics.Canvas canvas){}
    protected void onDetachedFromWindow(){} public void onWindowFocusChanged(boolean focus){}
    public boolean onTouchEvent(MotionEvent e){return false;}
    public boolean hasWindowFocus(){return true;}
    public void setAlpha(float alpha){} public void setContentDescription(String description){}
    public void post(Runnable r){} public void postDelayed(Runnable r,long ms){}
    public void removeCallbacks(Runnable r){} public void invalidate(){}
    public void requestUnbufferedDispatch(MotionEvent e){}
    public void performHapticFeedback(int code){}
}'''

PAINT = '''public class Paint {
    public static final int ANTI_ALIAS_FLAG=1;
    public enum Align { CENTER }
    public enum Style { FILL, STROKE }
    public Paint(int flags){} public void setStyle(Style s){} public void setColor(int c){}
    public void setTypeface(Typeface t){} public void setTextAlign(Align a){}
    public void setStrokeWidth(float w){} public void setTextSize(float s){}
    public float ascent(){return 0;} public float descent(){return 0;}
}'''

RECT = '''public class RectF {
    private final float l,t,r,b;
    public RectF(float l,float t,float r,float b){this.l=l;this.t=t;this.r=r;this.b=b;}
    public boolean contains(float x,float y){return x>=l&&x<r&&y>=t&&y<b;}
    public float centerX(){return (l+r)/2;} public float centerY(){return (t+b)/2;}
    public float width(){return r-l;} public float height(){return b-t;}
}'''

TEST = r'''
package io.github.ds2port;

public final class SavePageTest extends TouchTest {
    private static final float UNIT=1080/8.2f;
    private static final float ROW=1080-2.12f*UNIT;
    private static final float A=2376-1.35f*UNIT, B=2376-3.35f*UNIT;
    private static final float DELETE=2376-2.35f*UNIT, CROSS=2.26f*UNIT;

    private static void button(float x,float y,int bit){
        event(0,0,x,y);
        ok(g.buttons==bit,"expected button "+bit+", got "+g.buttons);
        event(1,0,x,y);
        ok(g.buttons==0,"button released");
    }

    private static void run(boolean dv){
        init(dv);
        ok(!pad.savePageOpen(),"gameplay starts without the save page");
        g.s[0]=0;
        g.menuNative=2|16;
        tick(32);
        ok(pad.savePageOpen(),"PlayerSaveSM opening is visible without an actor sample");
        event(0,0,A,ROW);
        ok(g.buttons==0,"confirm cannot fire while opening");
        g.menuNative=2|32;
        tick(32);
        event(1,0,A,ROW);
        ok(g.buttons==0,"opening contact cannot confirm a ready slot");
        button(CROSS,ROW-1.06f*UNIT,1);
        button(CROSS,ROW+1.06f*UNIT,2);
        button(A,ROW,0x1000);
        button(DELETE,ROW+1.08f*UNIT,0x8000);
        button(B,ROW,0x2000);

        // The guest closes the save station after consuming B. A held menu contact is cleared.
        event(0,0,B,ROW);
        g.menuNative=2;
        tick(32);
        event(1,0,B,ROW);
        ok(!pad.savePageOpen()&&g.buttons==0,"closing switches layout while actor is still absent");
        event(0,0,350,735);
        event(2,0,350,550);
        ok(g.ly>0,"gameplay movement works immediately after closing");
        event(1,0,350,550);
    }

    public static void main(String[] args)throws Exception{
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        for(boolean dv:new boolean[]{false,true}){
            int before=checks;run(dv);
            System.out.println("PASS "+(checks-before)+" real TouchPad checks for "+(dv?"DV":"SomJs"));
        }
    }
}
'''


def run(source, temporary, fixture_code=TEST, game_stub=STUB):
    tree = ast.parse((HERE / "test47.py").read_text(encoding="utf-8"))
    stubs = next(ast.literal_eval(item.value) for item in tree.body if isinstance(item, ast.Assign)
                 and any(getattr(target, "id", None) == "stubs" for target in item.targets))
    stubs["graphics.Canvas"] = "public class Canvas {public void drawCircle(float x,float y,float r,Paint p){} public void drawText(String s,float x,float y,Paint p){}}"
    stubs["graphics.Paint"] = PAINT
    stubs["graphics.RectF"] = RECT
    stubs["graphics.Typeface"] = "public class Typeface {public static final int NORMAL=0;public static Typeface create(String s,int w){return new Typeface();}}"
    stubs["view.View"] = VIEW
    stubs["util.Log"] = "public class Log {public static void i(String tag,String value){} public static void w(String tag,String value){}}"
    stubs["view.MotionEvent"] = stubs["view.MotionEvent"].replace("int a,id;", """int a,id;
        public int getHistorySize(){return 0;}
        public float getHistoricalX(int i,int j){return x;}
        public float getHistoricalY(int i,int j){return y;}""")
    stubs["util.SparseArray"] = stubs["util.SparseArray"].replace("    public T valueAt", """    public int keyAt(int i){return new java.util.ArrayList<>(keySet()).get(i);}
    public T valueAt""")
    paths = [source / (name + ".java") for name in
             ("TouchPad", "SomLayout", "SomPad", "SomPanel", "SomGrid", "MoveStick", "SomDirect", "SomStation")]
    for key, code in stubs.items():
        package, name = key.split(".")
        path = temporary / (name + ".java")
        path.write_text("package android." + package + ";" + code, encoding="utf-8")
        paths.append(path)

    harness = (HERE / "tests/TouchTest.java").read_text(encoding="utf-8")
    # Reuse the recording game harness, but give SomPad its real parent view.
    first = harness.index("class TouchPad {")
    last = harness.index("class SomArt {", first)
    harness = harness[:first] + """class UiLang {
        static boolean english(){return true;}
        static String t(String zh,String en){return en;}
    }
    """ + harness[last:]
    harness = harness.replace("class GameActivity {", "class GameActivity {" + game_stub +
                              "    void padLook(float x,float y){}\n")
    harness = harness.replace("    void cross(Object...a){}", """    void cross(Object...a){}
        void face(Object...a){} void fittedText(Object...a){} void key(Object...a){}""")
    touch = temporary / "TouchTest.java"
    touch.write_text(harness, encoding="utf-8")
    fixture = temporary / "SavePageTest.java"
    fixture.write_text(fixture_code, encoding="utf-8")
    v.run(JAVA / "javac.exe", "-encoding", "UTF-8", "--release", "8", "-d", temporary, *paths, touch, fixture)
    return v.run(JAVA / "java.exe", "-cp", temporary, "io.github.ds2port.SavePageTest").strip()


if __name__ == "__main__":
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work/build/d85/t8/src"
    with tempfile.TemporaryDirectory(prefix="save-page-", dir=HERE) as temporary:
        print(run(source, Path(temporary)))
