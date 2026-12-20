"""Exercise the compact controls against a recording overlay and controllable clock."""
from pathlib import Path
import ast
import sys
import tempfile

from build48 import v

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRC = Path(sys.argv[1])
EVIDENCE = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "evidence/r62/host"
EVIDENCE.mkdir(parents=True, exist_ok=True)
JAVA = Path(v.ENV["JAVA_HOME"]) / "bin"

tree = ast.parse((HERE / "test47.py").read_text(encoding="utf-8"))
stubs = next(ast.literal_eval(item.value) for item in tree.body
            if isinstance(item, ast.Assign) and any(getattr(t, "id", None) == "stubs" for t in item.targets))
stubs["util.Log"] = stubs["util.Log"].replace("void i", "void w(String tag,String msg){}public static void i")
stubs["view.MotionEvent"] = stubs["view.MotionEvent"].replace(
    "int a,id;", "public int getHistorySize(){return 0;} public float getHistoricalX(int i,int j){return x;} public float getHistoricalY(int i,int j){return y;} int a,id;")
names = ("SomLayout", "SomPad", "SomPanel", "SomGrid", "MoveStick", "SomDirect", "SomStation")
with tempfile.TemporaryDirectory(dir=EVIDENCE) as tmp:
    dest = Path(tmp)
    paths = [SRC / (name + ".java") for name in names]
    for key, value in stubs.items():
        package, name = key.split(".")
        p = dest / (name + ".java")
        p.write_text("package android." + package + ";" + value, encoding="utf-8")
        paths.append(p)

    harness = (HERE / "tests/TouchTest.java").read_text(encoding="utf-8")
    harness = harness.replace("class TouchPad {",
        "class UiLang { static boolean useEnglish=true; static boolean english(){return useEnglish;} "
        "static String t(String zh,String en){return english()?en:zh;} }\nclass TouchPad {")
    harness = harness.replace("    void onDraw(Canvas c){}", "    void requestUnbufferedDispatch(MotionEvent e){} void setOpeningMinimal(boolean enabled){}\n    void onDraw(Canvas c){}")
    harness = harness.replace("    void rect(Object...a){}void ring(Object...a){}static int tags;void tag(Object...a){tags++;}",
        "    static final java.util.ArrayList<String> labels=new java.util.ArrayList<>();\n"
        "    static void record(Object[] a){for(Object v:a)if(v instanceof String)labels.add((String)v);}\n"
        "    void rect(Object...a){}void ring(Object...a){if(opacity!=0)record(a);}static int tags;"
        "void tag(Object...a){if(opacity!=0){tags++;record(a);}}\n"
        "    void face(Object...a){} void fittedText(Object...a){if(opacity!=0)record(a);}"
        "void key(Object...a){if(opacity!=0)record(a);}")
    harness = harness.replace("int buttons,lt,rt,lx,ly;", "int buttons,lt,rt,lx,ly,rx,ry,requests;")
    harness = harness.replace("buttons=b;lt=l;rt=r;lx=x;ly=y;","buttons=b;lt=l;rt=r;lx=x;ly=y;rx=u;ry=v;")
    harness = harness.replace("boolean nativeFocus(int[] data,int id,int off){return true;}",
                              "boolean nativeFocus(int[] data,int id,int off){if(data!=null)requests++;return true;}")
    touch = dest / "TouchTest.java"
    touch.write_text(harness,encoding="utf-8")
    v.run(JAVA/"javac.exe","-encoding","UTF-8","--release","8","-d",dest,*paths,touch,HERE/"tests/DVFeedbackTest.java")
    log = v.run(JAVA/"java.exe","-cp",dest,"io.github.ds2port.DVFeedbackTest").strip()
    (EVIDENCE/"java-input.txt").write_text(log+"\n",encoding="utf-8",newline="\n")
    print(log)
