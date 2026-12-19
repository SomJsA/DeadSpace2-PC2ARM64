"""Build a standalone UIKit fixture for the I6 touch code on an arm64 simulator."""
import json
import plistlib
from pathlib import Path
import shutil
import subprocess
import sys

def put(out,name,text):
    (out/name).write_text(text,encoding="utf-8")

def main(source, target):
    target.mkdir(parents=True)
    for name in ("DS2TouchPolicy.h","DS2TouchProfile.h","DS2TouchProfile.m","ios_motion.h","DS2TouchMeter.h"):
        shutil.copyfile(source/name,target/name)
    put(target,"ios_ui.h",'''#pragma once
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
void ios_swipe(float,float);
@interface DS2Pad : UIView
@property(nonatomic) BOOL invert;
-(void)reset;
@end
''')
    test=(source/"DS2CompactPad.m").read_text(encoding="utf-8")
    point="\n@end\n\nDS2Pad *DS2CreateCompactPad"
    assert test.count(point)==1
    test=test.replace(point,r'''
-(void)fixtureDraw{
    [self layoutSubviews];
    UIGraphicsImageRenderer *renderer=[[UIGraphicsImageRenderer alloc] initWithBounds:self.bounds];
    [renderer imageWithActions:^(UIGraphicsImageRendererContext *render){[self drawRect:self.bounds];}];
}
-(BOOL)fixtureHas:(TouchControl)control{
    for(NSUInteger i=0;i<_targetCount;i++)if(_targets[i].control==control)return YES;
    return NO;
}
-(BOOL)fixtureExercise{
    extern int32_t fixtureState[DS2TouchWords];
    extern unsigned fixtureButtons,fixtureKey;
    extern int fixtureLX,fixtureRY;
    memset(fixtureState,0,sizeof(int32_t)*DS2TouchWords);
    fixtureState[0]=1;fixtureState[16]=3;fixtureState[12]=5;fixtureState[13]=8;
    [self sample];[self fixtureDraw];
    if(![self fixtureHas:TouchRig]||![self fixtureHas:TouchAmmo]||[self fixtureHas:TouchRecenter])return NO;

    DS2GestureContact *ammo=[DS2GestureContact new];
    ammo.control=TouchAmmo;ammo.slot=3;ammo.context=0;ammo.pressed=tickTime();
    [self finish:ammo at:tickTime()];if(fixtureKey!='R')return NO;

    UITouch *synthetic=(UITouch *)[NSObject new];
    DS2GestureContact *walker=[DS2GestureContact new];
    walker.control=TouchMove;[_contacts setObject:walker forKey:synthetic];
    _move=(DS2Motion){12000,22000,0};
    [self publishCompact:tickTime()];if(fixtureLX!=12000)return NO;

    fixtureState[5]=1;
    [self sample];[self fixtureDraw];
    if(fixtureLX||_contacts.count||![self fixtureHas:TouchRecenter]||![self fixtureHas:TouchTakeoff])return NO;
    if([self fixtureHas:TouchAmmo])return NO;
    DS2GestureContact *rig=[DS2GestureContact new];
    rig.control=TouchRig;rig.context=0;rig.pressed=tickTime();
    [self finish:rig at:tickTime()];[self publishCompact:tickTime()];
    if(!_expanded||(fixtureButtons&DS2Takeoff))return NO;
    [self finish:rig at:tickTime()];[self publishCompact:tickTime()];
    if(_expanded||(fixtureButtons&DS2Takeoff))return NO;
    [self recenter:tickTime()];[self publishCompact:tickTime()];
    if(fixtureRY!=-32767)return NO;
    [self publishCompact:tickTime()+1];if(fixtureRY)return NO;

    fixtureState[5]=0;fixtureState[4]=2;fixtureState[32]=11;fixtureState[20]=7;
    fixtureState[33]=0;fixtureState[34]=5;fixtureState[35]=1;fixtureState[36]=2;
    fixtureState[37]=1;fixtureState[39]=1;fixtureState[40]=2;fixtureState[41]=2;fixtureState[44]=2;
    [self sample];[self fixtureDraw];if([self fixtureHas:TouchPanelConfirm])return NO;
    fixtureState[37]=4;fixtureState[38]=1;
    [self sample];[self fixtureDraw];if(![self fixtureHas:TouchPanelConfirm])return NO;
    [self reset];return YES;
}
'''+point)
    put(target,"DS2CompactPad.m",test)
    put(target,"main.m",r'''#import "ios_ui.h"
#import "DS2TouchPolicy.h"
#import "DS2TouchProfile.h"
#import <string.h>
extern DS2Pad *DS2CreateCompactPad(CGRect,BOOL);

int32_t fixtureState[DS2TouchWords];
unsigned fixtureButtons,fixtureKey;
int fixtureLX,fixtureRY;
void ios_swipe(float x,float y){(void)x;(void)y;}
void ds2_touch_meter_enable(unsigned mask){}
bool ds2_touch_meter_get(bool energy,float *x,float *y){return false;}
void som_read(unsigned *out){memcpy(out,fixtureState,sizeof fixtureState);}
int som_focus(unsigned *out,unsigned goal,unsigned top){return out&&goal!=0;}
void void_input_key(uint32_t vk,int down){if(down)fixtureKey=vk;}
void void_input_mouse_wheel(int delta){(void)delta;}
int void_input_touchpad_set(int active,uint32_t b,uint32_t lt,uint32_t rt,int lx,int ly,int rx,int ry){
    fixtureButtons=b;fixtureLX=lx;fixtureRY=ry;return 1;
}
@implementation DS2Pad
-(void)reset{void_input_touchpad_set(0,0,0,0,0,0,0,0);}
@end
@interface DS2Pad (Fixture)
-(BOOL)fixtureExercise;
@end
@interface FixtureApp : UIResponder<UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation FixtureApp
-(BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options{
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *host=[UIViewController new];
    host.view.backgroundColor=[UIColor colorWithRed:.05 green:.09 blue:.13 alpha:1];
    self.window.rootViewController=host;[self.window makeKeyAndVisible];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
        BOOL passed=YES;
        for(int dv=0;dv<2;dv++){
            DS2Pad *pad=DS2CreateCompactPad(host.view.bounds,dv);
            [host.view addSubview:pad];
            passed=[pad fixtureExercise]&&passed;
            [pad removeFromSuperview];
        }
        NSDictionary *som=DS2ReadTouchProfile(NO),*dv=DS2ReadTouchProfile(YES);
        passed=passed&&[som[@"profile"] isEqual:@"somjs"]&&[dv[@"profile"] isEqual:@"dv"]&&
            ![som[@"rigLocator"] boolValue]&&![dv[@"rigLocator"] boolValue];
        NSString *result=passed?@"PASS I6 SomJs/DV standby reload, zero-G cancellation, RIG tap, recenter axis release, workbench disabled action, profile defaults":@"FAIL I6 touch fixture";
        UILabel *view=[[UILabel alloc] initWithFrame:CGRectInset(host.view.bounds,30,30)];view.numberOfLines=0;view.textColor=UIColor.whiteColor;view.text=result;
        [host.view addSubview:view];
        NSString *folder=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
        [result writeToFile:[folder stringByAppendingPathComponent:@"result.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
        NSLog(@"%@",result);
    });
    return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(FixtureApp.class));}}
''')
    payload=target/"TouchFixture.app"
    payload.mkdir()
    info={"CFBundleIdentifier":"io.github.ds2port.ios.touch.i6probe","CFBundleExecutable":"TouchFixture",
          "CFBundleName":"DS2 Touch Fixture","CFBundleDisplayName":"DS2 Touch Fixture","CFBundleVersion":"1",
          "CFBundleShortVersionString":"1.0","CFBundlePackageType":"APPL","MinimumOSVersion":"15.0",
          "LSRequiresIPhoneOS":True,"UILaunchScreen":{},
          "UISupportedInterfaceOrientations":["UIInterfaceOrientationLandscapeLeft","UIInterfaceOrientationLandscapeRight"]}
    (payload/"Info.plist").write_bytes(plistlib.dumps(info))
    sdk=subprocess.check_output(["xcrun","--sdk","iphonesimulator","--show-sdk-path"],text=True).strip()
    args=["xcrun","--sdk","iphonesimulator","clang","-target","arm64-apple-ios15.0-simulator",
          "-isysroot",sdk,"-fobjc-arc","-O1","-I",str(target)]
    for fw in ("UIKit","Foundation","QuartzCore","CoreGraphics","UniformTypeIdentifiers"):args.extend(("-framework",fw))
    args.extend(("-o",str(payload/"TouchFixture"),str(target/"main.m"),str(target/"DS2CompactPad.m"),str(target/"DS2TouchProfile.m")))
    subprocess.run(args,check=True)
    subprocess.run(["codesign","-f","-s","-","--timestamp=none",str(payload)],check=True)
    print(payload,flush=True)

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
