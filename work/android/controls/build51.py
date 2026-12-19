"""dev-051. Expand the common aim-sensitivity range to the no-aim baseline and 300%."""
import shutil, sys
from build49 import R, P, v, assemble, read, emit

BASE = R/'work/build/dev-050/t1'
OUT = R/'work/build/dev-051'
VERSION = '0.2.31-internal'
CODE = 33
PIN = '986219325e98d8a0afe77db76d61173656423718cc75d127db323bdd8ebbb5b5'
JAVA_FILES = ('SomPad.java','LauncherSettings.java','SomEditor.java','SomProfiles.java','SomLayout.java')
ASSETS = {'assets/ds2-settings.json': P/'ds2-settings.json'}

def source(src):
    shutil.copytree(BASE/'src', src)
    for file in JAVA_FILES:
        shutil.copyfile(P/file, src/file)
    f = src/'MainActivity.java'
    emit(f, v.change(read(f), 'Android   ·   0.2.30', 'Android   ·   '+VERSION.split('-')[0]))
    f = src/'GameActivity.java'
    anchor = '        pad.configure(config.value("mode"),config.value("sensitivity"),config.value("opacity"));'
    replacement = anchor + '''
        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));'''
    emit(f, v.change(read(f), anchor, replacement))

if __name__ == '__main__':
    assemble(sys.argv[1], BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
