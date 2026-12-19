"""dev-052. Align the aim multiplier with the launcher labels: 200% equals no-aim."""
import shutil, sys
from build49 import R, P, v, assemble, read, emit

BASE = R/'work/build/dev-051/t1'
OUT = R/'work/build/dev-052'
VERSION = '0.2.32-internal'
CODE = 34
PIN = '8f336ab9603dcdbc70f9230f2ba4051ed9a11f8656162a0c8a17c91d495ffc40'
JAVA_FILES = ('SomPad.java','LauncherSettings.java','SomEditor.java','SomProfiles.java','SomLayout.java')
ASSETS = {}

def source(src):
    shutil.copytree(BASE/'src', src)
    for file in JAVA_FILES:
        shutil.copyfile(P/file, src/file)
    f = src/'MainActivity.java'
    emit(f, v.change(read(f), 'Android   ·   0.2.31', 'Android   ·   '+VERSION.split('-')[0]))
    f = src/'GameActivity.java'
    anchor = '        pad.configure(config.value("mode"),config.value("sensitivity"),config.value("opacity"));'
    replacement = anchor + '''
        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));'''
    emit(f, v.change(read(f), anchor, replacement))

if __name__ == '__main__':
    assemble(sys.argv[1], BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
