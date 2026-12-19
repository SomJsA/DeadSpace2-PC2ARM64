"""Android 0.2.47 contextual controls, optional diagnostics and RIG layout."""
import json,shutil,sys
from build48 import R,P,v,assemble,read,emit
BASE0=R/"work/build/d66/t1"
BASE=R/"work/build/d66-base/t1"
OUT=R/"work/build/d67"
VERSION="0.2.47-contextual-controls"
CODE=49
PIN="cd6f80d9619fc67563c721d3764f2d2555617762b31f0de6401800749f3b3c42"
ASSETS={"assets/ds2-settings.json":P/"ds2-settings.json"}
def prepare_base():
    if not BASE.exists():
        shutil.copytree(BASE0,BASE)
        meta=json.loads(read(BASE/"package.json"));meta["sha256"]=PIN
        emit(BASE/"package.json",json.dumps(meta,ensure_ascii=False,indent=2)+"\n")
    srcapk=BASE0/"DS2Game-arm64-0.2.46-zero-rig-layout.apk"
    dst=R/"deliverables"/srcapk.name
    if not dst.exists():shutil.copyfile(srcapk,dst)
def source(src):
    shutil.copytree(BASE/"src",src)
    for name in ("SomPad.java","SomLayout.java","SomProfiles.java","SomEditor.java","UiLang.java","LauncherSettings.java"):
        shutil.copyfile(P/name,src/name)
    f=src/"GameActivity.java";text=read(f)
    anchor='''        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherSensitivities(config.value("sensitivity"),
                    config.value("aimSensitivity"), config.value("zeroSensitivity"));'''
    addition=anchor+'''\n        if (pad instanceof SomPad)
            ((SomPad)pad).setDiagnosticOverlay(config.value("stateOverlay") == 1);'''
    if anchor not in text: raise RuntimeError("GameActivity sensitivity anchor missing")
    emit(f,text.replace(anchor,addition))
    f=src/"MainActivity.java";emit(f,read(f).replace("0.2.46-zero-rig-layout",VERSION).replace("0.2.45-zero-rig-aim",VERSION).replace("0.2.44-state-diag",VERSION))
if __name__=="__main__":
    prepare_base();assemble(sys.argv[1] if len(sys.argv)>1 else "t1",BASE,OUT,PIN,VERSION,CODE,source,False,ASSETS)
