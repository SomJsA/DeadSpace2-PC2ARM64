"""Android 0.2.42 opening-menu XInput D-pad mapping."""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d61/t1"
OUT = R / "work/build/d62"
VERSION = "0.2.42-internal"
CODE = 44
PIN = "cd49f0a06d16651c953f3ab93d179a68c41ab62a5e39e7e8e4279e4dd00ad3a8"
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    shutil.copyfile(P / "TouchPad.java", src / "TouchPad.java")
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("Android   ·   0.2.41-internal-internal", "Android   ·   0.2.41-internal"):
        if old in text:
            text = text.replace(old, "Android   ·   " + VERSION)
    for old in ("Android   /   ARM64   ·   0.2.41-internal-internal", "Android   /   ARM64   ·   0.2.41-internal"):
        if old in text:
            text = text.replace(old, "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
