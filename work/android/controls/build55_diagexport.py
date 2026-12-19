"""Diagnostic clflush candidate with robust launcher export and counters."""
import shutil
from build49 import R,P,v,assemble,read,emit
BASE=R/"work/build/dev-052/t1"
OUT=R/"work/build/d55"
VERSION="0.2.35-clflushdiag-export"
CODE=37
PIN="2cc4622ede8567c39fa18b2930bf898a60e3b1b4dcc7f400e27481dc783ef961"
NATIVE=R/"work/build/diagnostic-clflush/native/libds2.so"
ASSETS={"lib/arm64-v8a/libds2.so":NATIVE}

def source(src):
    shutil.copytree(BASE/"src",src)
    shutil.copyfile(P/"GameJournal.java",src/"GameJournal.java")
    f=src/"MainActivity.java"
    text=read(f)
    for old in ("Android   ·   0.2.32","Android   ·   0.2.31"):
        if old in text:
            text=v.change(text,old,"Android   ·   "+VERSION)
            break
    text=text.replace("导出闪退日志","导出诊断包（含 clflush 计数）")
    emit(f,text)
    f=src/"Diagnostics.java"
    text=read(f).replace('button.setText("导出闪退日志")','button.setText("导出诊断包（含 clflush 计数）")')
    emit(f,text)

if __name__=="__main__":
    assemble("t1",BASE,OUT,PIN,VERSION,CODE,source,False,ASSETS)
