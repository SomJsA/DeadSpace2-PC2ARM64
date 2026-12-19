"""Android 0.2.41 opening-menu A/B mapping."""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d60/t1"
OUT = R / "work/build/d61"
VERSION = "0.2.41-internal"
CODE = 43
PIN = "371d0d15877bdf7a84717e2c3126d87e21eb05f6b4bf2f780a3edea1d5142173"
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    shutil.copyfile(P / "TouchPad.java", src / "TouchPad.java")
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("Android   ·   0.2.40-internal-internal", "Android   ·   0.2.40-internal"):
        if old in text:
            text = text.replace(old, "Android   ·   " + VERSION)
    for old in ("Android   /   ARM64   ·   0.2.40-internal-internal", "Android   /   ARM64   ·   0.2.40-internal"):
        if old in text:
            text = text.replace(old, "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
