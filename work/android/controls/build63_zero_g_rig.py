"""Android 0.2.43 zero-G RIG long-press behavior."""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d62/t1"
OUT = R / "work/build/d63"
VERSION = "0.2.43-internal"
CODE = 45
PIN = "809c4b241a51195d5201a1af687c5473e3ca127b922b2fd37e93afa5db8424bc"
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    shutil.copyfile(P / "SomPad.java", src / "SomPad.java")
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("Android   ·   0.2.42-internal-internal", "Android   ·   0.2.42-internal"):
        if old in text:
            text = text.replace(old, "Android   ·   " + VERSION)
    for old in ("Android   /   ARM64   ·   0.2.42-internal-internal", "Android   /   ARM64   ·   0.2.42-internal"):
        if old in text:
            text = text.replace(old, "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
