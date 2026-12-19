"""dev-050. Put every common game option in the launcher and keep SomJs/DV scheme editing touch-only."""
import shutil, sys
from build49 import R, P, v, assemble, read, emit

BASE = R/'work/build/dev-049/t2'
OUT = R/'work/build/dev-050'
VERSION = '0.2.30-internal'
CODE = 32
PIN = '522afba5fb175d12f16118677fc9d8ca7f2de67ca5251fdd8a7c19bfcd8faf03'
JAVA_FILES = ('SomPad.java','LauncherSettings.java','SomEditor.java','SomProfiles.java','SomLayout.java')
# The two default control profiles are unchanged from dev-049 and remain in the
# base APK. Only the launcher schema is a new payload in this release.
ASSETS = {'assets/ds2-settings.json': P/'ds2-settings.json'}

def source(src):
    shutil.copytree(BASE/'src', src)
    for file in JAVA_FILES:
        shutil.copyfile(P/file, src/file)
    f = src/'MainActivity.java'
    emit(f, v.change(read(f), 'Android   ·   0.2.29', 'Android   ·   '+VERSION.split('-')[0]))
    f = src/'GameActivity.java'
    anchor = '        pad.configure(config.value("mode"),config.value("sensitivity"),config.value("opacity"));'
    replacement = anchor + '''
        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));'''
    emit(f, v.change(read(f), anchor, replacement))

if __name__ == '__main__':
    assemble(sys.argv[1], BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
