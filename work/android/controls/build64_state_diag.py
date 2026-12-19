"""Android 0.2.44 state readout candidate for zero-G transition analysis."""
import shutil
import sys
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d63/t1"
OUT = R / "work/build/d64"
VERSION = "0.2.44-state-diag"
CODE = 46
PIN = "4d8ac625e58e1178016f86e22797109ab0478c7d338aaf762906c323345cfc05"
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    shutil.copyfile(P / "SomPad.java", src / "SomPad.java")
    f = src / "SomPad.java"
    emit(f, read(f).replace("DIAGNOSTIC_OVERLAY=false", "DIAGNOSTIC_OVERLAY=true"))
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("Android   ·   0.2.43-internal-internal", "Android   ·   0.2.43-internal"):
        if old in text:
            text = text.replace(old, "Android   ·   " + VERSION)
    for old in ("Android   /   ARM64   ·   0.2.43-internal-internal", "Android   /   ARM64   ·   0.2.43-internal"):
        if old in text:
            text = text.replace(old, "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)


if __name__ == "__main__":
    assemble(sys.argv[1] if len(sys.argv)>1 else "t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
