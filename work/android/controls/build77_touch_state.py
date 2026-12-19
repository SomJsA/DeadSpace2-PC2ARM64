"""Assemble R57 from R56, preserving all native libraries and profile assets."""
from pathlib import Path
import json
import shutil
import sys
import zipfile

ROOT = Path("F:/DS2-Android-DSH")
CONTROLS = ROOT / "work/android/controls"
sys.dont_write_bytecode = True
sys.path.insert(0, str(CONTROLS))
from build48 import assemble, v

BASE = ROOT / "work/build/d76/t1"
VERSION = "0.2.57"
CODE = 59
PIN = "5452e41b37a3a539c7adbc1e372c00996dff48eb80272c111b025a221a6e150d"

def patch(text, old, new):
    if text.count(old)!=1:
        raise ValueError(f"Expected exactly one occurrence of {old!r}")
    return text.replace(old,new)

def sompad(text):
    text=patch(text,"private int lastFlags=-1,lx,ly;","private int lastFlags=-1,lx,ly,lastRx,lastRy;")
    text=patch(text,"""        if(lastFlags==buttons&&lx==stick.x&&ly==stick.y)return;
        lastFlags=buttons;lx=stick.x;ly=stick.y;""","""        if(lastFlags==buttons&&lx==stick.x&&ly==stick.y&&lastRx==zeroRx&&lastRy==zeroRy)return;
        lastFlags=buttons;lx=stick.x;ly=stick.y;lastRx=zeroRx;lastRy=zeroRy;""")
    keys="        for(int i=0;i<keys.length;i++)if(keys[i]!=0){keys[i]=0;game.padKey(i,false);}"
    text=patch(text,keys,"        releaseKeys();")
    anchor="    private void transition(boolean on,int panel,boolean full){"
    text=patch(text,anchor,"""    private void releaseKeys(){
"""+keys+"""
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
"""+anchor)
    text=patch(text,"        boolean wasZero=zeroMode;\n","")
    text=patch(text,"""        boolean nowZero=on&&pane==0&&s[5]!=0;
        if(nowZero!=wasZero){
            zeroMode=nowZero;
            for(int i=0;i<fingers.size();i++){
                Contact f=fingers.valueAt(i);f.kind=NONE;f.drag=false;f.held=false;f.slot=-1;f.bit=0;
            }
            direct.reset(game);java.util.Arrays.fill(pulses,0,4,0L);zeroRx=zeroRy=0;zeroAxisUntil=0;
            Log.i("SomJs","zeroG="+(nowZero?"float":"ground")+" signal="+s[5]);
            showFeedback(q.x[USE],q.y[USE],nowZero?"无重力":"地面");
        }""","        setZeroMode(on&&pane==0&&s[5]!=0);")
    text=patch(text,"    private String ammoLabel(){","""    private boolean standbyReload(){
        return !zeroMode&&!aim&&s[2]==0&&s[3]==0&&s[16]>=1&&s[16]<=4&&!q.hidden[MAG];
    }
    private Contact ammoContact(float x,float y){
        Contact f=new Contact(MAG,x,y);
        f.context=s[16];
        return f;
    }
    private String ammoLabel(){""")
    text=patch(text,"if(!aim&&s[16]>0&&!q.hidden[MAG])button(c,MAG,ammoLabel());","if(standbyReload())button(c,MAG,ammoLabel());")
    text=patch(text,"if(expanded&&near(x,y,zeroButtonX(),zeroButtonY(),1.16f,.54f))return new Contact(ZG,x,y);","if((expanded||zeroMode)&&near(x,y,zeroButtonX(),zeroButtonY(),1.16f,.54f))return new Contact(ZG,x,y);")
    text=patch(text,"if(!aim&&s[3]==0&&s[16]>0&&!q.hidden[MAG]&&q.touch(MAG,x,y))return new Contact(MAG,x,y);","if(standbyReload()&&q.touch(MAG,x,y))return ammoContact(x,y);")
    text=patch(text,".79f*mag,.63f*mag))return new Contact(MAG,x,y);",".79f*mag,.63f*mag))return ammoContact(x,y);")
    text=patch(text,"""            if(k==RIG&&!f.drag&&zeroMode){
                // In zero-G a long RIG press is the explicit take-off/landing
                // action. A short press only closes an already open layer.
                if(held>=RIG_HOLD_MS)zeroRigAction();
                else {expanded=false;cancelPath();invalidate();}
                return;
            }""","""            if(k==RIG&&!f.drag&&zeroMode&&held>=RIG_HOLD_MS){
                zeroRigAction();return;
            }""")
    text=patch(text,"        if(k==ZG){if(held<700)zeroRigAction();return;}","        if(k==ZG){if(!f.drag&&held<700)zeroRigAction();return;}")
    text=patch(text,"        if(k==ZC){if(held<700)zeroAxis(0,-32767,txt(\"回正\",\"Recenter\"));return;}","        if(k==ZC){if(!f.drag&&held<700)zeroAxis(0,-32767,txt(\"回正\",\"Recenter\"));return;}")
    text=patch(text,"""            case CARD:
                if(f.slot+1==s[16]&&held<365){reload();break;}
                select(f.slot);break;""","            case CARD: select(f.slot);break;")
    text=patch(text,"            case RELOAD: case MAG: if(held<325)reload();break;","""            case RELOAD: if(held<325)reload();break;
            case MAG: if(held<325&&f.context==s[16])reload();break;""")
    return text

def source(dst):
    shutil.copytree(BASE/"src",dst)
    f=dst/"SomPad.java"
    f.write_text(sompad(f.read_text(encoding="utf-8")),encoding="utf-8")
    f=dst/"MainActivity.java"
    text=f.read_text(encoding="utf-8")
    old="Android   ·   0.2.56-zero-g-crashfix"
    assert text.count(old)==2
    f.write_text(text.replace(old,"Android   ·   "+VERSION),encoding="utf-8")

def build_tool(*args):
    if Path(args[0]).name.lower()=="d8.bat":
        classes=[Path(arg) for arg in args if str(arg).endswith(".class")]
        root=classes[0].parents[3]
        archive=root.with_suffix(".jar")
        with zipfile.ZipFile(archive,"x") as jar:
            for f in classes:
                jar.write(f,f.relative_to(root).as_posix())
        return run(*(arg for arg in args if not str(arg).endswith(".class")),archive)
    return run(*args)

if __name__=="__main__":
    run=v.run
    v.run=build_tool
    out=Path(sys.argv[1]).resolve()
    assemble("t1", BASE, out, PIN, VERSION, CODE, source, False)
