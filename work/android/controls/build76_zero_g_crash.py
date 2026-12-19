"""Package the zero-G HUD fix on the verified Android R55 baseline."""
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path("F:/DS2-Android-DSH")
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "work/android/controls"))
from build48 import assemble, v

BASE = ROOT / "work/build/d75/t1"
VERSION = "0.2.56-zero-g-crashfix"
CODE = 58
PIN = "e3947de18992c87274788c75806d93b02f7b26f40409c58364b8311cffe14bb7"
OLD = "        if(!zeroMode&&(!q.swipes||f==null||(!f.held&&!f.outer)))return;"
NEW = """        // A zero-G transition clears the contact before the next draw.
        if(f==null)return;
        if(!zeroMode&&(!q.swipes||(!f.held&&!f.outer)))return;"""


def source(dst):
    shutil.copytree(BASE / "src", dst)
    som = dst / "SomPad.java"
    text = som.read_text(encoding="utf-8")
    assert text.count(OLD) == 1
    som.write_text(text.replace(OLD, NEW), encoding="utf-8")
    launcher = dst / "MainActivity.java"
    text = launcher.read_text(encoding="utf-8")
    title = "Android   ·   0.2.38-internal"
    assert text.count(title) == 2
    launcher.write_text(text.replace(title, "Android   ·   " + VERSION), encoding="utf-8")


def check_overlay(out, sources):
    harness = """
public class ZeroGHudTest {
    static final int USE=0;
    static class Canvas {}
    static class Contact { int slot; boolean drag,held,outer; }
    static class Layout {
        float u=1,l=0,r=20,t=0,b=10;
        float[] x={15},y={5};
        int[] map={0,1,2,3,4,5};
        boolean swipes=true;
    }
    static class Art {
        int tags,rings,selected;
        void tag(Canvas c,float x,float y,float u,float w,String s,boolean hot){
            tags++; if(hot)selected++;
        }
        void ring(Canvas c,float x,float y,float u,String s,boolean hot){rings++;}
    }
    final Layout q=new Layout();
    Art art=new Art();
    Contact contact;
    boolean zeroMode;
    Contact owner(int k){return contact;}
    static float clip(float v,float lo,float hi){return Math.max(lo,Math.min(hi,v));}
    String txt(String zh,String en){return en;}
    String actionLabel(int action){return Integer.toString(action);}
    private void check(int tags,int rings,int selected){
        art=new Art();
        utility(new Canvas());
        if(art.tags!=tags||art.rings!=rings||art.selected!=selected)throw new AssertionError();
    }
    public static void main(String[] args){
        ZeroGHudTest t=new ZeroGHudTest();
        t.check(0,0,0);
        t.zeroMode=true;
        t.check(0,0,0);
        t.contact=new Contact();
        t.contact.slot=2;
        t.check(2,1,1);
        t.contact=null;
        t.check(0,0,0);
        t.zeroMode=false;
        t.contact=new Contact();
        t.check(0,0,0);
        t.contact.held=true;
        t.contact.slot=4;
        t.check(4,1,1);
        System.out.println("PASS: six cases for zero-G entry, contact release, and ground HUD");
    }
"""
    java = Path(v.ENV["JAVA_HOME"]) / "bin"
    for label, path in (("before", BASE / "src"), ("after", sources)):
        text = (path / "SomPad.java").read_text(encoding="utf-8")
        utility = text.split("    private void utility(Canvas c){", 1)[1].split("    private void card(", 1)[0]
        case = out / label
        case.mkdir(parents=True)
        mock = case / "ZeroGHudTest.java"
        mock.write_text(harness + "    private void utility(Canvas c){" + utility + "}\n", encoding="utf-8")
        v.run(java / "javac.exe", "-encoding", "UTF-8", "-d", case, mock)
        run = subprocess.run([str(java / "java.exe"), "-cp", str(case), "ZeroGHudTest"],
                             capture_output=True, text=True)
        if label == "before":
            assert run.returncode != 0 and "NullPointerException" in run.stderr, run.stderr
            print("R55 control reproduces NullPointerException without a zero-G contact")
        else:
            run.check_returncode()
            print(run.stdout.strip())


def run_build_tool(*args):
    if Path(args[0]).name.lower() == "d8.bat":
        files = [Path(arg) for arg in args[1:] if str(arg).endswith(".class")]
        classes = files[0].parents[3]
        archive = classes.with_suffix(".jar")
        with zipfile.ZipFile(archive, "x") as jar:
            for file in files:
                jar.write(file, file.relative_to(classes).as_posix())
        return original_run(*(arg for arg in args if not str(arg).endswith(".class")), archive)
    return original_run(*args)


if __name__ == "__main__":
    original_run = v.run
    v.run = run_build_tool
    out = Path(sys.argv[1]).resolve()
    assemble("t1", BASE, out, PIN, VERSION, CODE, source, False)
    check_overlay(out / "hud-test", out / "t1/src")
