"""Separate, disposable iOS Simulator build. Never alter device sources, flags, cache or IPA."""
import os,subprocess,sys,pathlib,shutil,plistlib
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
sim=root/'sim-i1'
sim.mkdir(exist_ok=True)
def sdk_switch(text):
    return text.replace('arm64-apple-ios15.0','arm64-apple-ios15.0-simulator').replace('iphoneos','iphonesimulator')
def write(path,text): path.write_text(text,encoding='utf8')
def call(script): subprocess.run([sys.executable,'-u',str(script)],check=True,cwd=sim)
def aot():
    # Read sources directly from the pinned AOT root without another 750 MB source tree.
    text=sdk_switch((root/'compile_aot.py').read_text())
    text=text.replace("Path('generated')","Path('../generated')").replace("Path('sources.json')","Path('../sources.json')")
    text=text.replace("Path('.').glob('runtime/*.h')","Path('..').glob('runtime/*.h')")
    text=text.replace("'-Iruntime','-Igenerated'","'-I../runtime','-I../generated'")
    write(sim/'compile_aot.py',text)
    call(sim/'compile_aot.py')
def bundle():
    host=sim/'ios'
    shutil.copytree(root/'ios',host,dirs_exist_ok=True)
    assert (sim/'objects.txt').is_file()
    shutil.copytree(root/'runtime',sim/'runtime',dirs_exist_ok=True)
    (sim/'generated').mkdir(exist_ok=True)
    shutil.copyfile(root/'generated/modules.inc',sim/'generated/modules.inc')
    path=host/'ios_main.m'
    ui=path.read_text()
    ui=ui.replace('void_host_main(gamePath,rootPath,0)','void_host_main(gamePath,rootPath,getenv("DS2_I1_SELFTEST")!=NULL)')
    spot='if(launch && self->_active) [self launch];'
    assert ui.count(spot)==1
    ui=ui.replace(spot,spot+'''
                if(!launch && getenv("DS2_I1_RUN") && !self->_launched){
                    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,4*NSEC_PER_SEC),dispatch_get_main_queue(),^{
                        if(self->_active && !self->_launched && !self->_checking)[self start];
                    });
                }''')
    write(path,ui)
    path=host/'build_ipa.py'
    build=sdk_switch(path.read_text()).replace("'-I../runtime','-I../generated','-Ihost'","'-I../runtime','-I../generated','-Ihost'")
    build=build[:build.index("ipa=out/")]+"""print('SIM_READY',app,flush=True)\n"""
    write(path,build)
    path=host/'Info.plist'
    info=plistlib.loads(path.read_bytes())
    info['CFBundleIdentifier']='io.github.ds2port.ios.probe'
    info['CFBundleDisplayName']='DS2 Probe'
    path.write_bytes(plistlib.dumps(info))
    call(host/'build_ipa.py')
if __name__=='__main__':
    if sys.argv[1]=='aot':aot()
    elif sys.argv[1]=='bundle':bundle()
    else:raise SystemExit('aot or bundle')
