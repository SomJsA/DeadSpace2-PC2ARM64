"""Android 0.2.45 candidate: explicit RIG zero-G action and faster aim history."""
import json,shutil,sys
from build48 import R,P,v,assemble,read,emit
BASE0=R/"work/build/d64/t1"
BASE=R/"work/build/d64-base/t1"
OUT=R/"work/build/d65"
VERSION="0.2.45-zero-rig-aim"
CODE=47
PIN="f2be91f3621f3122bc95a9159df26a340d2da11cc37f0be9b2bd116935968f03"
ASSETS={}

def prepare_base():
    if not BASE.exists():
        shutil.copytree(BASE0,BASE)
        meta=json.loads(read(BASE/"package.json"))
        meta["sha256"]=PIN
        emit(BASE/"package.json",json.dumps(meta,ensure_ascii=False,indent=2)+"\n")

def source(src):
    shutil.copytree(BASE/"src",src)
    shutil.copyfile(P/"SomPad.java",src/"SomPad.java")
    f=src/"MainActivity.java"
    text=read(f)
    for old in ("Android   ·   0.2.44-state-diag","Android   /   ARM64   ·   0.2.44-state-diag"):
        text=text.replace(old,old.split("·")[-1].strip() if "·" in old else old)
    text=text.replace("0.2.44-state-diag",VERSION)
    emit(f,text)
    # Keep the floating state panels in this diagnostic candidate.
    f=src/"SomPad.java"
    emit(f,read(f).replace("DIAGNOSTIC_OVERLAY=false","DIAGNOSTIC_OVERLAY=true"))

if __name__=="__main__":
    prepare_base()
    assemble(sys.argv[1] if len(sys.argv)>1 else "t1",BASE,OUT,PIN,VERSION,CODE,source,False,ASSETS)
