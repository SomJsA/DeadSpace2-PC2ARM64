#import "ios_ui.h"
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import "ios_data.h"
#include "lc_folder.h"
#include <stdio.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <unistd.h>
#include <limits.h>

static char rootPath[1024],gamePath[1024];
static pthread_mutex_t logLock=PTHREAD_MUTEX_INITIALIZER;
static FILE *logFile;
void ios_trace(const char *fmt,...) {
    char line[1024];
    va_list ap;va_start(ap,fmt);vsnprintf(line,sizeof line,fmt,ap);va_end(ap);
    pthread_mutex_lock(&logLock);
    fprintf(stderr,"%s\n",line);
    if(logFile){fprintf(logFile,"%s\n",line);fflush(logFile);}
    pthread_mutex_unlock(&logLock);
}
static void *run(void *unused){
    @autoreleasepool{
        pthread_setname_np("DS2-AOT");
        pthread_set_qos_class_self_np(QOS_CLASS_USER_INITIATED,0);
        int result=void_host_main(gamePath,rootPath,0);
        ios_finished(result);
    }
}
static UIColor *cyan(void) {return [UIColor colorWithRed:.42 green:.91 blue:.97 alpha:1];}
static UILabel *label(NSString *s,CGFloat size,UIFontWeight weight,UIColor *color) {
    UILabel *l=[UILabel new]; l.text=s;l.font=[UIFont systemFontOfSize:size weight:weight];
    l.numberOfLines=0;l.textColor=color;return l;
}
static NSURL *child(NSURL *u,NSString *s) {return [u URLByAppendingPathComponent:s isDirectory:YES];}
static NSURL *sharedDS2(NSURL *docs){
    if(![NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue])return nil;
    char dir[1024];
    if(!ds2_lc_root(docs.fileSystemRepresentation,dir,sizeof dir)){
        // Some LC versions expose a guest-relative Documents URL. The guest
        // bundle itself must be the local DS2 LC install for this fallback.
        NSURL *app=NSBundle.mainBundle.bundleURL;
        NSURL *apps=app.URLByDeletingLastPathComponent;
        NSURL *hostDocs=apps.URLByDeletingLastPathComponent;
        if(![app.lastPathComponent isEqual:@"io.github.ds2port.ios.lc.app"]||
           ![apps.lastPathComponent isEqual:@"Applications"]||
           ![hostDocs.lastPathComponent isEqual:@"Documents"])return nil;
        if(![child(hostDocs,@"DS2").path getFileSystemRepresentation:dir maxLength:sizeof dir])return nil;
    }
    if(!ds2_lc_game(dir))return nil;
    return [NSURL fileURLWithFileSystemRepresentation:dir isDirectory:YES relativeToURL:nil];
}
static NSString *const bookKey=@"DS2.selected.game.v1";

@interface DS2Launcher:UIViewController<UIDocumentPickerDelegate>
-(void)didFinish:(int)code;
-(void)firstFrame;
@end
static __weak DS2Launcher *owner;
void ios_did_finish(int code){[owner didFinish:code];}
void ios_first_frame(void){[owner firstFrame];}

@implementation DS2Launcher {
    UIView *_panel;
    CAGradientLayer *_gradient;
    UILabel *_title,*_summary,*_path,*_sub,*_hint,*_tag,*_logo,*_loading;
    UISwitch *_extra;
    UIButton *_play,*_pick,*_local;
    NSURL *_data,*_selected,*_game;
    BOOL _testRun;
    BOOL _scope,_playing,_active,_checking,_ended,_launched,_oldIdle;
    NSTimer *_metrics;
    DS2Pad *_pad;
    DS2Surface *_screen;
    CGRect _lastScreen;
    DS2Packs _packs;
    NSUInteger _generation;
}
-(BOOL)prefersStatusBarHidden{return YES;}
-(BOOL)prefersHomeIndicatorAutoHidden{return _playing;}
-(UIInterfaceOrientationMask)supportedInterfaceOrientations{return UIInterfaceOrientationMaskLandscape;}
-(UIRectEdge)preferredScreenEdgesDeferringSystemGestures{return _playing?UIRectEdgeAll:UIRectEdgeNone;}
-(UIButton *)button:(NSString*)text action:(SEL)action strong:(BOOL)strong {
    UIButton *b=[UIButton buttonWithType:UIButtonTypeSystem];
    [b setTitle:text forState:UIControlStateNormal];
    b.titleLabel.font=[UIFont systemFontOfSize:16 weight:UIFontWeightSemibold];
    b.titleLabel.adjustsFontSizeToFitWidth=YES;
    b.layer.cornerRadius=9;b.layer.cornerCurve=kCACornerCurveContinuous;
    b.backgroundColor=strong?cyan():[UIColor colorWithWhite:1 alpha:.07];
    [b setTitleColor:strong?[UIColor colorWithRed:.02 green:.13 blue:.16 alpha:1]:cyan() forState:UIControlStateNormal];
    [b addTarget:self action:action forControlEvents:UIControlEventTouchUpInside];
    return b;
}
-(void)viewDidLoad {
    [super viewDidLoad];owner=self;
    self.view.backgroundColor=UIColor.blackColor;
    self.view.overrideUserInterfaceStyle=UIUserInterfaceStyleDark;
    _gradient=[CAGradientLayer layer];
    _gradient.colors=@[(id)[UIColor colorWithRed:.055 green:.148 blue:.19 alpha:1].CGColor,
        (id)[UIColor colorWithRed:.016 green:.037 blue:.058 alpha:1].CGColor];
    _gradient.startPoint=CGPointZero;_gradient.endPoint=CGPointMake(1,.88);
    [self.view.layer addSublayer:_gradient];
    _panel=[UIView new];[self.view addSubview:_panel];
    UIColor *muted=[UIColor colorWithRed:.64 green:.75 blue:.79 alpha:1];
    _tag=label([NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue]?@"iOS   /   I1 LC   ·   0.2.12":@"iOS    /    I1     ·     0.2.12",12,UIFontWeightMedium,cyan());
    _tag.font=[UIFont monospacedSystemFontOfSize:12 weight:UIFontWeightMedium];
    _logo=label(@"DEAD\nSPACE 2",45,UIFontWeightHeavy,UIColor.whiteColor);
    _logo.numberOfLines=2;_logo.adjustsFontSizeToFitWidth=YES;_logo.minimumScaleFactor=.55;
    _hint=label(@"左侧轻推慢走，推远疾跑\n右侧滑动调整视角",14,UIFontWeightRegular,muted);
    _title=label(@"游戏数据",23,UIFontWeightBold,UIColor.whiteColor);
    _summary=label(@"正在检查…",15,UIFontWeightMedium,cyan());
    _path=label(@"",12,UIFontWeightRegular,muted);
    _path.lineBreakMode=NSLineBreakByTruncatingMiddle;_path.numberOfLines=1;
    _sub=label(@"加载独立 Addons",14,UIFontWeightMedium,UIColor.whiteColor);
    _extra=[UISwitch new];
    _extra.on=![NSUserDefaults.standardUserDefaults boolForKey:@"DS2.no.extra"];
    _extra.onTintColor=[UIColor colorWithRed:.03 green:.5 blue:.54 alpha:1];
    [_extra addTarget:self action:@selector(changed) forControlEvents:UIControlEventValueChanged];
    _play=[self button:@"启动游戏" action:@selector(start) strong:YES];
    _pick=[self button:@"选择 game 文件夹" action:@selector(choose) strong:NO];
    _local=[self button:@"用本机目录" action:@selector(useLocal) strong:NO];
    for(UIView *v in @[_tag,_logo,_hint,_title,_summary,_path,_sub,_extra,_pick,_local,_play])[_panel addSubview:v];
    UIDevice.currentDevice.batteryMonitoringEnabled=YES;
    _data=[NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    [NSFileManager.defaultManager createDirectoryAtURL:_data withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *file=[_data.path stringByAppendingPathComponent:@"host-log.txt"];
    if([NSFileManager.defaultManager attributesOfItemAtPath:file error:NULL].fileSize>(1u<<20))
        logFile=fopen(file.fileSystemRepresentation,"w");
    else logFile=fopen(file.fileSystemRepresentation,"a");
    ios_trace("[ios] DS2 I1 launch %lld arm64 AOT",(long long)time(NULL));
    NSNotificationCenter *nc=NSNotificationCenter.defaultCenter;
    [nc addObserver:self selector:@selector(background:) name:UIApplicationWillResignActiveNotification object:nil];
    [nc addObserver:self selector:@selector(background:) name:UIApplicationDidEnterBackgroundNotification object:nil];
    [nc addObserver:self selector:@selector(active:) name:UIApplicationDidBecomeActiveNotification object:nil];
    [nc addObserver:self selector:@selector(power:) name:UIDeviceBatteryLevelDidChangeNotification object:nil];
    [nc addObserver:self selector:@selector(power:) name:NSProcessInfoThermalStateDidChangeNotification object:nil];
    _active=UIApplication.sharedApplication.applicationState==UIApplicationStateActive;
    NSData *bookmark=[NSUserDefaults.standardUserDefaults dataForKey:bookKey];
    if(bookmark){
        BOOL stale=NO;
        NSURL *u=[NSURL URLByResolvingBookmarkData:bookmark options:NSURLBookmarkResolutionWithoutUI relativeToURL:nil bookmarkDataIsStale:&stale error:nil];
        if(u){ [self selectFolder:u remember:stale];return; }
    }
    [self inspect:NO];
}
-(void)viewDidLayoutSubviews{
    [super viewDidLayoutSubviews];
    CGRect b=self.view.bounds; _gradient.frame=b;
    CGRect area=UIEdgeInsetsInsetRect(b,self.view.safeAreaInsets);
    CGFloat w=MIN(940,area.size.width-38),h=MIN(355,area.size.height-18);
    _panel.frame=CGRectMake(CGRectGetMidX(area)-w/2,CGRectGetMidY(area)-h/2,w,h);
    CGFloat x=round(w*.43),cw=w-x,step=MIN(50,round(h*.15));
    _tag.frame=CGRectMake(0,0,x-12,26);
    _logo.frame=CGRectMake(0,h*.14,x-12,h*.46);
    _hint.frame=CGRectMake(0,h-84,x-12,80);
    _title.frame=CGRectMake(x,0,cw,30);
    _path.frame=CGRectMake(x,32,cw,21);
    CGFloat third=h-step*3-12;
    _summary.frame=CGRectMake(x,54,cw,MAX(42,third-56));
    _sub.frame=CGRectMake(x,third,cw-60,step);
    _extra.frame=CGRectMake(x+cw-51,third+(step-31)/2,51,31);
    CGFloat k=floor((cw-9)*.6);
    _pick.frame=CGRectMake(x,h-step*2-6,k,step);
    _local.frame=CGRectMake(x+k+9,h-step*2-6,cw-k-9,step);
    _play.frame=CGRectMake(x,h-step,cw,step);
    _screen.frame=b;_pad.frame=b;_loading.frame=CGRectInset(b,40,40);
}
-(void)choose{
    UIDocumentPickerViewController *picker=[[UIDocumentPickerViewController alloc] initForOpeningContentTypes:@[UTTypeFolder] asCopy:NO];
    picker.delegate=self;
    picker.allowsMultipleSelection=NO;
    [self presentViewController:picker animated:YES completion:nil];
}
-(void)documentPicker:(UIDocumentPickerViewController*)picker didPickDocumentsAtURLs:(NSArray<NSURL*>*)urls{
    if(urls.firstObject)[self selectFolder:urls.firstObject remember:YES];
}
-(void)useLocal {
    [NSUserDefaults.standardUserDefaults removeObjectForKey:bookKey];
    [self selectFolder:nil remember:NO];
}
-(void)selectFolder:(NSURL*)u remember:(BOOL)remember {
    if(_scope)[_selected stopAccessingSecurityScopedResource];
    _selected=u;_scope=[u startAccessingSecurityScopedResource];
    if(remember && u){
        NSData *book=[u bookmarkDataWithOptions:NSURLBookmarkCreationMinimalBookmark includingResourceValuesForKeys:nil relativeToURL:nil error:nil];
        if(book)[NSUserDefaults.standardUserDefaults setObject:book forKey:bookKey];
        else [NSUserDefaults.standardUserDefaults removeObjectForKey:bookKey];
    }
    [self inspect:NO];
}
-(void)changed{
    [NSUserDefaults.standardUserDefaults setBool:!_extra.on forKey:@"DS2.no.extra"];
    [self inspect:NO];
}
-(void)inspect:(BOOL)launch {
    if(_launched||_playing||_ended)return;
    NSUInteger ticket=++_generation;
    _checking=YES;_play.enabled=NO;_play.alpha=.4;
    _pick.enabled=_local.enabled=_extra.enabled=NO;
    _summary.textColor=cyan();_summary.text=@"正在检查数据包…";
    NSURL *selected=_selected,*base=_data;BOOL useExtra=_extra.on;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0),^{
        NSURL *shared=selected?nil:sharedDS2(base);
        NSArray<NSURL*> *choices=selected?@[selected,child(selected,@"game")]:
            @[child(base,@"game"),child(base,@"DS2/game"),child(base,@"DS2"),base];
        NSURL *sharedGame=shared?child(shared,@"game"):nil;
        if(sharedGame)choices=[choices arrayByAddingObject:sharedGame];
        NSURL *folder=choices.firstObject;
        for(NSURL *u in choices){
            if([NSFileManager.defaultManager fileExistsAtPath:[u.path stringByAppendingPathComponent:@"DS2DAT1.DAT"]]){
                folder=u;break;
            }
        }
        BOOL isShared=(sharedGame && [folder isEqual:sharedGame]);
        if(!selected)ios_trace("[data] LC shared folder=%d selected=%d",shared!=nil,isShared);
        DS2Packs packs={0};
        const char *problem=ds2_check_data(folder.fileSystemRepresentation,useExtra?child(base,@"Addons").fileSystemRepresentation:NULL,&packs);
        NSString *issue=problem?[NSString stringWithUTF8String:problem]:nil;
        dispatch_async(dispatch_get_main_queue(),^{
            if(ticket!=self->_generation)return;
            self->_checking=NO; self->_game=folder; self->_packs=packs;
            self->_pick.enabled=self->_local.enabled=self->_extra.enabled=YES;
            self->_path.text=selected?[NSString stringWithFormat:@"文件  /  %@  /  %@",folder.URLByDeletingLastPathComponent.lastPathComponent,folder.lastPathComponent]:@"本机  /  文稿  /  game";
            if(isShared)self->_path.text=@"LiveContainer  /  DS2  /  game";
            if(issue){
                self->_summary.textColor=[UIColor colorWithRed:1 green:.72 blue:.43 alpha:1];
                self->_summary.text=[NSString stringWithFormat:@"%@ 缺失或无效\n请选择包含 DAT 和 movies 的目录",issue];
            }else{
                self->_summary.text=[NSString stringWithFormat:@"本体%@%@\n%@",
                    packs.severed?@"  ·  Severed（实验）":@"",packs.overlay?@"  ·  Addons":@"",
                    packs.marker?@"Marker Patch 配置（部分支持）":@"游戏目录已就绪"];
                self->_play.enabled=YES;self->_play.alpha=1;
                if(launch && self->_active) [self launch];
                if(!launch && self->_active && isShared && !self->_testRun){
                    NSUserDefaults *prefs=NSUserDefaults.standardUserDefaults;
                    NSString *key=@"DS2.I1LC.lastSmoke";
                    int64_t stamp=ds2_lc_start(shared.fileSystemRepresentation,[prefs integerForKey:key],time(NULL));
                    if(stamp){
                        [prefs setInteger:(NSInteger)stamp forKey:key];
                        self->_testRun=YES;
                        ios_trace("[data] one-shot test accepted after full pack validation");
                        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,2*NSEC_PER_SEC),dispatch_get_main_queue(),^{
                            if(self->_active&&!self->_checking&&!self->_launched&&!self->_ended&&
                               [self->_game isEqual:sharedGame]&&self->_generation==ticket)[self start];
                        });
                    }
                }
            }
        });
    });
}
-(NSString *)powerIssue{
    UIDevice *d=UIDevice.currentDevice;
    float level=d.batteryLevel;
    BOOL ext=d.batteryState==UIDeviceBatteryStateCharging||d.batteryState==UIDeviceBatteryStateFull;
    void_power_android_snapshot(ext,1,level<0?-1:(int)lroundf(level*100),100,ext?2:3);
    if(level>=0&&level<=.05f)return @"电量过低";
    if(NSProcessInfo.processInfo.thermalState>=NSProcessInfoThermalStateSerious)return @"设备过热";
    return nil;
}
-(void)power:(NSNotification *)note{
    if(_playing&&[self powerIssue])[self didFinish:75];
}
-(void)start{ if(!_checking)[self inspect:YES]; }
-(void)launch{
    NSString *reason=[self powerIssue];
    if(reason){_summary.text=reason;return;}
    if(_launched||!_active||_ended)return;
    if(![_game.path getFileSystemRepresentation:gamePath maxLength:sizeof gamePath]||
       ![_data.path getFileSystemRepresentation:rootPath maxLength:sizeof rootPath]){
        _summary.text=@"文件夹路径过长，请换一个目录";return;
    }
    _launched=_playing=YES;_panel.hidden=YES;_gradient.hidden=YES;
    _oldIdle=UIApplication.sharedApplication.idleTimerDisabled;
    UIApplication.sharedApplication.idleTimerDisabled=YES;
    _screen=[[DS2Surface alloc] initWithFrame:self.view.bounds];
    [self.view addSubview:_screen];ios_set_layer((CAEAGLLayer*)_screen.layer);
    _pad=[[DS2Pad alloc] initWithFrame:self.view.bounds];_pad.invert=_packs.invert;
    [self.view addSubview:_pad];
    _loading=label(@"正在启动游戏…",17,UIFontWeightMedium,cyan());
    _loading.textAlignment=NSTextAlignmentCenter;_loading.userInteractionEnabled=NO;
    [self.view addSubview:_loading];[self.view setNeedsLayout];[self.view layoutIfNeeded];
    [self setNeedsUpdateOfHomeIndicatorAutoHidden];[self setNeedsUpdateOfScreenEdgesDeferringSystemGestures];
    ds2_severed_content=_packs.severed;ds2_use_addons=_packs.overlay;ds2_anisotropy=_packs.anisotropy;
    ds2_skip_intro=_packs.skip;ds2_fix_input_history=_packs.history;
    ios_trace("[ios] game checked severed=%d icons=%d marker=%d overlay=%d AF=%d skip=%d history=%d invert=%d",
        _packs.severed,_packs.icons,_packs.marker,_packs.overlay,_packs.anisotropy,_packs.skip,_packs.history,_packs.invert);
    setenv("VOID_RENDERER","gles",1);setenv("VOID_RENDER_THREAD","1",1);
    setenv("VOID_RENDER_WIDTH","1280",1);setenv("VOID_RENDER_HEIGHT","720",1);
    setenv("VOID_FPS_LIMIT","30",1);setenv("VOID_NO_RING","1",1);setenv("VOID_EXECUTION_MODE","exact",1);
    setenv("VOID_COMMAND_LINE","\"C:\\Games\\Dead Space 2\\deadspace2.exe\" -nostartupmovies",1);
    NSURL *cache=child([NSFileManager.defaultManager URLsForDirectory:NSCachesDirectory inDomains:NSUserDomainMask].firstObject,@"DS2-I1");
    if([NSFileManager.defaultManager createDirectoryAtURL:cache withIntermediateDirectories:YES attributes:nil error:nil])
        void_files_set_cache(cache.fileSystemRepresentation);
    [self power:nil];
    if(!_playing)return;
    ios_audio_start();
    ios_running(1);
    pthread_attr_t attr;
    pthread_attr_init(&attr);pthread_attr_setdetachstate(&attr,PTHREAD_CREATE_DETACHED);
    int e=pthread_attr_setstacksize(&attr,32u<<20);
    pthread_t worker;
    if(!e)e=pthread_create(&worker,&attr,run,NULL);
    pthread_attr_destroy(&attr);
    if(e){ios_trace("[ios] worker error=%d",e);[self didFinish:76];return;}
    if(_testRun){
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,60*NSEC_PER_SEC),dispatch_get_main_queue(),^{
            if(self->_playing&&self->_testRun)[self didFinish:0];
        });
    }
    _metrics=[NSTimer scheduledTimerWithTimeInterval:15 repeats:YES block:^(NSTimer *timer){ios_audio_metrics();[owner power:nil];}];
}
-(void)firstFrame {[_loading removeFromSuperview];_loading=nil;}
-(void)background:(NSNotification*)n{
    if(!_active)return;
    _active=NO;
    if(_playing){
        [_pad reset];ios_running(0);ios_audio_foreground(NO);
        UIApplication.sharedApplication.idleTimerDisabled=_oldIdle;
        ios_trace("[ios] background, rendering and audio paused");
    }
}
-(void)active:(NSNotification*)n{
    _active=YES;
    if(_playing){
        [self power:nil];if(!_playing)return;
        UIApplication.sharedApplication.idleTimerDisabled=YES;
        ios_audio_foreground(YES);[_pad setNeedsLayout];ios_running(1);
    }else if(!_checking&&!_ended&&!_testRun)[self inspect:NO];
}
-(void)didFinish:(int)code{
    if(_ended)return;
    _ended=YES;_playing=NO;
    [_metrics invalidate];_metrics=nil;
    ios_running(0);ios_audio_end();
    UIApplication.sharedApplication.idleTimerDisabled=_oldIdle;
    [_pad removeFromSuperview];[_screen removeFromSuperview];[self firstFrame];
    if(_scope){[_selected stopAccessingSecurityScopedResource];_scope=NO;}
    _panel.hidden=NO;_gradient.hidden=NO;
    _play.enabled=_pick.enabled=_local.enabled=_extra.enabled=NO;
    _play.alpha=.4;[_play setTitle:@"请重新打开应用" forState:UIControlStateNormal];
    _title.text=@"游戏已结束";
    _summary.text=code==75?@"电量过低或设备过热，已停止运行":code?[NSString stringWithFormat:@"启动或运行中止（%d）\n请查看文稿中的 ds2.log",code]:@"本次运行结束";
    ios_trace("[ios] stopped code=%d",code);
}
@end
@interface DS2Scene:UIResponder<UIWindowSceneDelegate>
@property(nonatomic,strong)UIWindow *window;
@end
@implementation DS2Scene
-(void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options{
    self.window=[[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    self.window.rootViewController=[DS2Launcher new];[self.window makeKeyAndVisible];
}
-(void)sceneWillResignActive:(UIScene *)scene{[owner background:nil];}
-(void)sceneDidBecomeActive:(UIScene *)scene{[owner active:nil];}
-(void)sceneDidDisconnect:(UIScene *)scene{[owner background:nil];}
@end
@interface DS2Delegate:UIResponder<UIApplicationDelegate>
@end
@implementation DS2Delegate
-(BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options{return YES;}
-(void)applicationWillTerminate:(UIApplication*)app {ios_audio_end();}
@end
int main(int argc,char **argv){
    @autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(DS2Delegate.class));}
}
