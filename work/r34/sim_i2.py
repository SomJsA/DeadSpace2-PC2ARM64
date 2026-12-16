"""Separate, disposable iOS Simulator build. Never alter device sources, flags, cache or IPA."""
import os,subprocess,sys,pathlib,shutil,plistlib
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
sim=root/'sim-i2'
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
    assert ui.count("    [super viewDidLoad];owner=self;")==1
    ui=ui.replace("    [super viewDidLoad];owner=self;","""    [super viewDidLoad];owner=self;
    extern void probe34(UIViewController *);
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,2*NSEC_PER_SEC),dispatch_get_main_queue(),^{probe34(self);});""")
    write(path,ui)
    pref=host/'DS2Preferences.m'
    write(pref,pref.read_text()+'\n'+r"""/* Simulator-only launcher flow with an empty Documents folder. Never starts the guest. */
static void later34(void (^f)(void)){
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,1100*NSEC_PER_MSEC),dispatch_get_main_queue(),f);
}
static void shot34(UIViewController *host,NSString *name){
    UIWindow *win=host.view.window?:((UIWindowScene*)UIApplication.sharedApplication.connectedScenes.anyObject).windows.firstObject;
    UIGraphicsImageRendererFormat *fmt=[UIGraphicsImageRendererFormat defaultFormat];fmt.scale=1;
    UIGraphicsImageRenderer *r=[[UIGraphicsImageRenderer alloc] initWithBounds:win.bounds format:fmt];
    NSData *j=[r JPEGDataWithCompressionQuality:.9 actions:^(UIGraphicsImageRendererContext *ctx){[win drawViewHierarchyInRect:win.bounds afterScreenUpdates:YES];}];
    NSString *dir=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
    [j writeToFile:[dir stringByAppendingPathComponent:[name stringByAppendingString:@".jpg"]] atomically:YES];
}
void probe34(UIViewController *host){
    [NSUserDefaults.standardUserDefaults removeObjectForKey:domain];
    shot34(host,@"home");
    DS2OpenPreferences(host,0,nil);
    later34(^{
        UINavigationController *nav=(id)host.presentedViewController;
        DS2Settings *quick=(id)nav.topViewController;
        if(![quick isKindOfClass:DS2Settings.class])return;
        shot34(quick,@"quick");
        [quick tableView:quick.tableView didSelectRowAtIndexPath:[NSIndexPath indexPathForRow:0 inSection:1]];
        later34(^{
            DS2Settings *all=(id)nav.topViewController;
            shot34(all,@"all");
            if(all.page!=3)return;
            all.state[@"fxaa"]=@0;all.state[@"fps"]=@60;all.state[@"resolution"]=@0;
            [all done];
            later34(^{
                DS2OpenPreferences(host,1,nil);
                later34(^{
                    DS2Settings *marker=(id)((UINavigationController*)host.presentedViewController).topViewController;
                    shot34(marker,@"patch");
                    if(marker.page!=1||[marker.state[@"fxaa"] intValue]!=0||[marker.state[@"fps"] intValue]!=60)return;
                    marker.state[@"fxaa"]=@1;[marker cancel];
                    later34(^{
                        if([preferences(NO)[@"fxaa"] intValue]!=0)return;
                        DS2OpenPreferences(host,2,nil);
                        later34(^{
                            DS2Settings *about=(id)((UINavigationController*)host.presentedViewController).topViewController;
                            shot34(about,@"about");
                            if(about.page!=2)return;
                            DS2Packs p={0};
                            if(!DS2Prepare(&p)||r34_get(R34_fxaa)!=0||r34_get(R34_fps)!=60||r34_get(R34_resolution)!=0)return;
                            NSString *dir=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
                            [@"PASS quick/all, save, patch, cancel, about, snapshot" writeToFile:[dir stringByAppendingPathComponent:@"status.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
                        });
                    });
                });
            });
        });
    });
}""")
    path=host/'build_ipa.py'
    build=sdk_switch(path.read_text()).replace("'-I../runtime','-I../generated','-Ihost'","'-I../runtime','-I../generated','-Ihost'")
    build=build[:build.index("ipa=out/")]+"""print('SIM_READY',app,flush=True)\n"""
    write(path,build)
    path=host/'Info.plist'
    info=plistlib.loads(path.read_bytes())
    info['CFBundleIdentifier']='io.github.ds2port.ios.settings.i2probe'
    info['DS2LCSharedData']=False
    info['CFBundleDisplayName']='DS2 Probe'
    path.write_bytes(plistlib.dumps(info))
    call(host/'build_ipa.py')
if __name__=='__main__':
    if sys.argv[1]=='aot':aot()
    elif sys.argv[1]=='bundle':bundle()
    else:raise SystemExit('aot or bundle')

