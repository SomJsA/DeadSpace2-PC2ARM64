"""Android 0.2.40 launcher/native settings ABI fix."""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d59c/t1"
OUT = R / "work/build/d60"
VERSION = "0.2.40-internal"
CODE = 42
PIN = "38e020ccd0bccf15fe3c429a1b29961888d7a048da229952e92e4128920b53a2"
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    for name in ("UiLang.java", "LauncherSettings.java", "MainActivity.java",
                 "GameJournal.java", "SomLayout.java", "SomProfiles.java",
                 "SomEditor.java", "SomPad.java", "TouchPad.java"):
        shutil.copyfile(P / name, src / name)
    f = src / "MainActivity.java"
    text = read(f)
    text = text.replace("Android   ·   0.2.39", "Android   ·   " + VERSION)
    text = text.replace("Android   /   ARM64   ·   0.2.39", "Android   /   ARM64   ·   " + VERSION)
    text = text.replace("Android   ·   0.2.38", "Android   ·   " + VERSION)
    text = text.replace("Android   /   ARM64   ·   0.2.38", "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)
    f = src / "Diagnostics.java"
    emit(f, read(f).replace('button.setText("导出闪退日志")',
                           'button.setText("导出诊断包（含 clflush 计数）")'))


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
