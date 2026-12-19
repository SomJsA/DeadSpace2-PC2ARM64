"""Formal Android release with clflush compatibility and diagnostic export.

This release is based on the verified contextual-controls build. It keeps the
existing SomJs/DV layouts, the three sensitivity settings, contextual zero-G
controls, short interaction feedback, save manager, and launcher settings. The
only functional additions are the production clflush no-op and the bounded
diagnostic export with per-site counters.
"""
import shutil
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d54/t1"
OUT = R / "work/build/d57"
VERSION = "0.2.37-internal"
CODE = 39
PIN = "7be8811a0c2001cbb167ed6148b76eb66262a93d465af25236e8a0dfdaaf8838"
NATIVE = R / "work/build/clfix/native/libds2.so"
ASSETS = {"lib/arm64-v8a/libds2.so": NATIVE}


def source(src):
    shutil.copytree(BASE / "src", src)

    # Launcher text and the system-locale instruction page are explicit
    # source inputs so the release is reproducible without the generated tree.
    shutil.copyfile(P / "UiLang.java", src / "UiLang.java")
    shutil.copyfile(P / "LauncherSettings.java", src / "LauncherSettings.java")
    shutil.copyfile(P / "MainActivity.java", src / "MainActivity.java")

    # Replace the native title while keeping the verified contextual-controls
    # source tree intact.
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("Android   ·   0.2.34", "Android   ·   0.2.34-context"):
        if old in text:
            text = v.change(text, old, "Android   ·   " + VERSION)
            break

    # Keep the launcher export and add the bounded clflush counter report.
    shutil.copyfile(P / "GameJournal.java", src / "GameJournal.java")
    text = text.replace("导出闪退日志", "导出诊断包（含 clflush 计数）")
    emit(f, text)

    f = src / "Diagnostics.java"
    text = read(f).replace('button.setText("导出闪退日志")',
                           'button.setText("导出诊断包（含 clflush 计数）")')
    emit(f, text)


if __name__ == "__main__":
    assemble("t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
