"""dev-054. Contextual zero-G controls, short feedback and three camera sensitivities."""
import shutil
from build49 import R, P, v, assemble, read, emit

BASE = R/'work/build/dev-052/t1'
OUT = R/'work/build/d54'
VERSION = '0.2.34-context'
CODE = 36
PIN = '2cc4622ede8567c39fa18b2930bf898a60e3b1b4dcc7f400e27481dc783ef961'
JAVA_FILES = ('SomPad.java','TouchPad.java','LauncherSettings.java','SomEditor.java','SomProfiles.java','SomLayout.java')
ASSETS = {
    'assets/ds2-settings.json': P/'ds2-settings.json',
}

def source(src):
    shutil.copytree(BASE/'src', src)
    for file in JAVA_FILES:
        shutil.copyfile(P/file, src/file)
    f=src/'MainActivity.java'
    text=read(f)
    for old in ('Android   ·   0.2.32','Android   ·   0.2.31'):
        if old in text:
            text=v.change(text,old,'Android   ·   '+VERSION.split('-')[0])
            break
    emit(f,text)
    f=src/'GameActivity.java'
    text=read(f)
    old='''        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));
        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));
        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherAimSensitivity(config.value("aimSensitivity"));'''
    new='''        if (pad instanceof SomPad)
            ((SomPad)pad).setLauncherSensitivities(config.value("sensitivity"),
                    config.value("aimSensitivity"), config.value("zeroSensitivity"));'''
    if old not in text:
        raise SystemExit('GameActivity sensitivity block not found')
    emit(f,v.change(text,old,new))

if __name__ == '__main__':
    assemble('t1', BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)
