"""Android 0.2.46 candidate: RIG layout and zero-G two-action utility."""
import json,shutil,sys
from build48 import R,P,v,assemble,read,emit
BASE0=R/"work/build/d65/t3"
BASE=R/"work/build/d65-base/t3"
OUT=R/"work/build/d66"
VERSION="0.2.46-zero-rig-layout"
CODE=48
PIN="aac8f4154ff612d8b2e4af57c1353c56c23b7f5f43656acf28b83c2c4303f781"
ASSETS={}
def prepare_base():
    if not BASE.exists():
        shutil.copytree(BASE0,BASE)
        meta=json.loads(read(BASE/"package.json"))
        meta["sha256"]=PIN
        emit(BASE/"package.json",json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    srcapk=BASE0/"DS2Game-arm64-0.2.45-zero-rig-aim.apk"
    dst=R/"deliverables"/srcapk.name
    if not dst.exists(): shutil.copyfile(srcapk,dst)
def source(src):
    shutil.copytree(BASE/"src",src)
    shutil.copyfile(P/"SomPad.java",src/"SomPad.java")
    f=src/"MainActivity.java"
    emit(f,read(f).replace("0.2.44-state-diag",VERSION))
    f=src/"SomPad.java"
    emit(f,read(f).replace("DIAGNOSTIC_OVERLAY=false","DIAGNOSTIC_OVERLAY=true"))
if __name__=="__main__":
    prepare_base()
    assemble(sys.argv[1] if len(sys.argv)>1 else "t1",BASE,OUT,PIN,VERSION,CODE,source,False,ASSETS)
