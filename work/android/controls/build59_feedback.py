"""Android 0.2.39 touch-feedback and swipe-responsiveness candidate."""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d58/t1"
OUT = R / "work/build/d59c"
VERSION = "0.2.39-internal"
CODE = 41
PIN = "34baead109f02a721ca298062e368d37bb7bee36f340fcb729b97560f8ab9ac8"
# d58 already contains the verified clflush-compatible native object. Keeping
# this empty avoids pretending the unchanged native entry is a delta.
ASSETS = {}


def source(src):
    shutil.copytree(BASE / "src", src)
    # Keep the current launcher, locale and diagnostics sources.
    for name in ("UiLang.java", "LauncherSettings.java", "MainActivity.java",
                 "GameJournal.java", "SomLayout.java", "SomProfiles.java",
                 "SomEditor.java", "SomPad.java", "TouchPad.java"):
        shutil.copyfile(P / name, src / name)
    f = src / "MainActivity.java"
    text = read(f)
    text = text.replace("Android   ·   0.2.38", "Android   ·   " + VERSION)
    text = text.replace("Android   /   ARM64   ·   0.2.38", "Android   /   ARM64   ·   " + VERSION)
    emit(f, text)
    f = src / "Diagnostics.java"
    emit(f, read(f).replace('button.setText("导出闪退日志")',
                           'button.setText("导出诊断包（含 clflush 计数）")'))


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
