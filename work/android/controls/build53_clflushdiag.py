"""Diagnostic Android candidate for the guest CLFLUSH trap at 0x00853E70."""
import shutil
from build49 import R, P, v, assemble, read, emit

BASE = R/'work/build/dev-052/t1'
OUT = R/'work/build/dev-053-clflush'
VERSION = '0.2.33-clflushdiag'
CODE = 35
PIN = '2cc4622ede8567c39fa18b2930bf898a60e3b1b4dcc7f400e27481dc783ef961'
NATIVE = R/'work/build/diagnostic-clflush/native/libds2.so'
ASSETS = {'lib/arm64-v8a/libds2.so': NATIVE}

def source(src):
    shutil.copytree(BASE/'src', src)
    f = src/'MainActivity.java'
    text = read(f)
    for old in ('Android   ·   0.2.32', 'Android   ·   0.2.31'):
        if old in text:
            text = v.change(text, old, 'Android   ·   '+VERSION)
            break
    emit(f, text)

if __name__ == '__main__':
    assemble('t1', BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
