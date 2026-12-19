"""dev-049. Reuse the signed dev-048 save manager, controls and runtime."""
import shutil,sys
from build48 import P,R,v,assemble,read,emit
BASE=R/'work/build/dev-048/t1'
OUT=R/'work/build/dev-049'
VERSION='0.2.29-internal'
CODE=31
ASSETS={'assets/controls/'+k+'.json':P/(k+'.json') for k in ('somjs','dv')}
PIN='ba8b9f1528408318217e3a2caaf68590fb598decc12cd153ace8cca50978e9e8'

def source(src):
    shutil.copytree(BASE/'src',src)
    for file in ('SomPad.java','LauncherSettings.java','SomEditor.java','SomProfiles.java','SomLayout.java'):
        shutil.copyfile(P/file,src/file)
    f=src/'MainActivity.java'
    emit(f,v.change(read(f),'Android   ·   0.2.27','Android   ·   '+VERSION.split('-')[0]))

if __name__=='__main__':
    assemble(sys.argv[1],BASE,OUT,PIN,VERSION,CODE,source,False,ASSETS)
