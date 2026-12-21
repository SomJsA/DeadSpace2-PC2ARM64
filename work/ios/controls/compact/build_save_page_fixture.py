"""Exercise the R0.85 UIKit touch view and actual save state policy in a simulator."""
import plistlib
from pathlib import Path
import shutil
import subprocess
import sys


CHECKS = r'''
-(void)fixtureDraw{
    [self layoutSubviews];
    UIGraphicsImageRenderer *renderer=[[UIGraphicsImageRenderer alloc] initWithBounds:self.bounds];
    [renderer imageWithActions:^(UIGraphicsImageRendererContext *render){[self drawRect:self.bounds];}];
}
-(TouchTarget)fixtureTarget:(TouchControl)control{
    for(NSUInteger i=0;i<_targetCount;i++)if(_targets[i].control==control)return _targets[i];
    return (TouchTarget){.control=TouchNone};
}
-(BOOL)fixtureTap:(TouchControl)control{
    TouchTarget target=[self fixtureTarget:control];
    if(!target.control)return NO;
    FixtureFinger *finger=[FixtureFinger new];
    finger.point=CGPointMake(CGRectGetMidX(target.hit),CGRectGetMidY(target.hit));
    NSSet *touches=[NSSet setWithObject:finger];
    [self touchesBegan:touches withEvent:nil];
    BOOL accepted=[_contacts objectForKey:(UITouch *)finger]!=nil;
    [self touchesEnded:touches withEvent:nil];
    return accepted;
}
-(void)fixtureClearPulse{
    memset(_buttonUntil,0,sizeof _buttonUntil);
    [self publishCompact:tickTime()];
}
-(BOOL)fixtureExercise{
    #define REQUIRE(x) do { if(!(x)){fixtureFailure(__LINE__,_dv,#x);return NO;} }while(0)
    memset(fixtureState,0,sizeof fixtureState);
    fixtureState[0]=1;fixtureState[16]=3;fixtureState[12]=5;fixtureState[13]=8;
    fixtureLogic=2;ds2_game_menu_tick();
    [self sample];[self fixtureDraw];
    REQUIRE(_pane==0&&_savePhase==0&&[self fixtureTarget:TouchRig].control);
    FixtureFinger *walker=[FixtureFinger new];walker.point=CGPointMake(10,100);
    DS2GestureContact *movement=[DS2GestureContact new];movement.control=TouchMove;movement.context=0;
    [_contacts setObject:movement forKey:(UITouch *)walker];_move=(DS2Motion){12000,22000,0};
    [self publishCompact:tickTime()];REQUIRE(fixtureLX==12000);

    // Native events measured on Android: intro=0x17, menu=0x19. No player sample.
    ds2_game_save_page_event(0x130000,0x17);fixtureState[0]=0;
    fixtureLogic=1;ds2_game_menu_tick();[self sample];[self fixtureDraw];
    REQUIRE(_pane==DS2SavePane&&_savePhase==DS2SaveOpening&&_contacts.count==0&&fixtureLX==0);
    REQUIRE([self fixtureTarget:TouchPanelDelete].command==DS2Y);
    TouchTarget openingA=[self fixtureTarget:TouchPanelConfirm];
    FixtureFinger *early=[FixtureFinger new];early.point=CGPointMake(CGRectGetMidX(openingA.hit),CGRectGetMidY(openingA.hit));
    NSSet *held=[NSSet setWithObject:early];[self touchesBegan:held withEvent:nil];
    REQUIRE(!_contacts.count&&fixtureButtons==0);
    REQUIRE(![self fixtureTap:TouchPanelDown]&&![self fixtureTap:TouchPanelDelete]&&![self fixtureTap:TouchPanelCancel]);
    ds2_game_save_page_event(0x130000,0x1e);ds2_game_save_page_event(0x130000,0x19);
    [self sample];[self fixtureDraw];[self touchesEnded:held withEvent:nil];
    REQUIRE(_savePhase==DS2SaveReady&&_pane==DS2SavePane&&!fixtureButtons);
    REQUIRE([self target:CGPointMake(CGRectGetMidX(self.bounds),CGRectGetMidY(self.bounds))].control==TouchNone);
    const TouchControl controls[]={TouchPanelUp,TouchPanelDown,TouchPanelLeft,TouchPanelRight,TouchPanelConfirm,TouchPanelDelete,TouchPanelCancel};
    const unsigned commands[]={DS2Up,DS2Down,DS2Left,DS2Right,DS2A,DS2Y,DS2B};
    for(unsigned i=0;i<7;i++){
        REQUIRE([self fixtureTarget:controls[i]].command==commands[i]);
        [self fixtureClearPulse];REQUIRE([self fixtureTap:controls[i]]);REQUIRE(fixtureButtons==commands[i]);
    }
    [self fixtureClearPulse];REQUIRE([self fixtureTap:TouchPanelDelete]&&fixtureButtons==DS2Y);
    [self fixtureClearPulse];REQUIRE([self fixtureTap:TouchPanelCancel]&&fixtureButtons==DS2B);
    [self fixtureClearPulse];REQUIRE([self fixtureTap:TouchPanelDelete]&&fixtureButtons==DS2Y);
    [self fixtureClearPulse];REQUIRE([self fixtureTap:TouchPanelConfirm]&&fixtureButtons==DS2A);
    [self fixtureClearPulse];REQUIRE([self fixtureTap:TouchSaveHide]);[self fixtureDraw];
    REQUIRE(_saveHidden&&![self fixtureTarget:TouchPanelConfirm].control&&fixtureButtons==0);
    REQUIRE([self fixtureTap:TouchSaveHide]);[self fixtureDraw];REQUIRE(!_saveHidden);

    // The actual native close first blocks action, then logic resumes while
    // the actor sample is still absent. The next view must be gameplay.
    REQUIRE([self fixtureTap:TouchPanelCancel]&&fixtureButtons==DS2B);
    ds2_game_save_page_event(0x130000,0x1f);[self sample];[self fixtureDraw];
    REQUIRE(_savePhase==DS2SaveOpening&&!fixtureButtons&&![self fixtureTap:TouchPanelConfirm]);
    fixtureLogic=2;ds2_game_menu_tick();[self sample];[self fixtureDraw];
    REQUIRE(_savePhase==0&&_pane==0&&![self fixtureTarget:TouchPanelDelete].control);
    REQUIRE([self target:CGPointMake(10,100)].control==TouchMove);
    _move=(DS2Motion){12000,22000,0};[self publishCompact:tickTime()];REQUIRE(fixtureLX==12000);
    ds2_game_save_page_event(0x130000,0x100);

    // Manual controller restoration, then real inventory/bench/shop layouts.
    fixtureState[0]=1;[self sample];[self reset];_manual=YES;
    ds2_game_save_page_event(0x130000,0x17);fixtureState[0]=0;
    fixtureLogic=1;ds2_game_menu_tick();[self sample];
    REQUIRE(!_manual&&_manualBeforeSave&&_savePhase==DS2SaveOpening);
    ds2_game_save_page_event(0x130000,0x19);[self sample];[self fixtureDraw];
    REQUIRE([self fixtureTap:TouchPanelCancel]);
    fixtureLogic=2;ds2_game_menu_tick();[self sample];REQUIRE(_manual&&!_manualBeforeSave&&!_savePhase);
    ds2_game_save_page_event(0x130000,0x100);_manual=NO;[self reset];
    fixtureState[0]=1;fixtureState[4]=1;fixtureState[22]=3;fixtureState[30]=1;fixtureState[23]=2;
    [self sample];[self fixtureDraw];REQUIRE(_pane==1&&[self fixtureTarget:TouchPanelConfirm].command==DS2A);
    REQUIRE(![self fixtureTarget:TouchPanelDelete].control);
    fixtureState[4]=2;fixtureState[32]=4;fixtureState[39]=1;fixtureState[33]=1;fixtureState[34]=6;
    [self sample];[self fixtureDraw];REQUIRE(_pane==2&&[self fixtureTarget:TouchPanelConfirm].command==DS2A);
    REQUIRE(![self fixtureTarget:TouchPanelDelete].control);
    fixtureState[4]=3;fixtureState[32]=51;fixtureState[33]=0;
    [self sample];[self fixtureDraw];REQUIRE(_pane==3&&[self fixtureTarget:TouchPanelShop].control);
    REQUIRE(![self fixtureTarget:TouchPanelDelete].control);
    [self reset];
    NSLog(@"PASS %@ opening, contact isolation, directions, A/B/Y, delete-confirm/cancel, hide, exit, manual, inventory/bench/shop",_dv?@"DV":@"SomJs");
    return YES;
    #undef REQUIRE
}
'''

FIXTURE_PREFIX = r'''
extern int32_t fixtureState[DS2TouchWords];
extern unsigned fixtureLogic,fixtureButtons;
extern int fixtureLX;
extern void ds2_game_menu_tick(void);
extern void ds2_game_save_page_event(uint32_t,unsigned);
void fixtureFailure(int line,BOOL dv,const char *condition);
@interface FixtureFinger : NSObject
@property(nonatomic) CGPoint point;
-(CGPoint)locationInView:(UIView *)view;
@end
@implementation FixtureFinger
-(CGPoint)locationInView:(UIView *)view{(void)view;return self.point;}
@end
'''

MAIN = r'''
#import "ios_ui.h"
#import "DS2TouchPolicy.h"
#import "DS2TouchProfile.h"
#import "DS2UILanguage.h"
#include <string.h>
extern DS2Pad *DS2CreateCompactPad(CGRect,BOOL);
int32_t fixtureState[DS2TouchWords];
unsigned fixtureLogic,fixtureButtons;
int fixtureLX;
static BOOL languageEnglish;
NSString *DS2Text(NSString *zh,NSString *en){return languageEnglish?en:zh;}
void ios_trace(const char *fmt,...){(void)fmt;}
void ios_swipe(float x,float y){(void)x;(void)y;}
void ds2_touch_meter_enable(unsigned mask){(void)mask;}
bool ds2_touch_meter_get(bool energy,float *x,float *y){return false;}
void som_read(unsigned *out){memcpy(out,fixtureState,sizeof fixtureState);}
int som_focus(unsigned *out,unsigned goal,unsigned top){return 0;}
void void_input_key(uint32_t vk,int down){(void)vk;(void)down;}
void void_input_mouse_wheel(int delta){(void)delta;}
int void_input_touchpad_set(int active,uint32_t b,uint32_t lt,uint32_t rt,int lx,int ly,int rx,int ry){fixtureButtons=b;fixtureLX=lx;return 1;}

uint32_t word(uint32_t at){
    switch(at){case 0x204d414:return fixtureLogic;case 0x201c0e4:case 0x2089c3c:return 0;
        case 0x130000:return 0x01b5c9e0;default:return 0;}
}
uint8_t byte(uint32_t at){return 0;}
int void_vm_readable(uint32_t at,uint32_t bytes){return at==0x130000&&bytes==4;}
void void_log(const char *fmt,...){(void)fmt;}
@implementation DS2Pad
-(void)reset{void_input_touchpad_set(0,0,0,0,0,0,0,0);}
@end
@interface DS2Pad (Fixture)
-(BOOL)fixtureExercise;
@end
static NSString *documents(void){return NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;}
void fixtureFailure(int line,BOOL dv,const char *condition){
    NSString *s=[NSString stringWithFormat:@"FAIL %@ line %d %s",dv?@"DV":@"SomJs",line,condition];
    NSLog(@"%@",s);[s writeToFile:[documents() stringByAppendingPathComponent:@"failure.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}
@interface FixtureApp : UIResponder<UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation FixtureApp
-(BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options{
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *host=[UIViewController new];self.window.rootViewController=host;[self.window makeKeyAndVisible];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
        BOOL passed=YES;CGRect frame=CGRectMake(0,0,667,375);
        for(int i=0;i<2;i++){
            languageEnglish=i==1;
            DS2Pad *pad=DS2CreateCompactPad(frame,i!=0);[host.view addSubview:pad];
            [pad setNeedsLayout];[pad layoutIfNeeded];
            passed=[pad fixtureExercise]&&passed;[pad removeFromSuperview];
        }
        NSString *s=passed?@"PASS R0.85_SAVE_PAGE_SOMJS_DV":@"FAIL R0.85_SAVE_PAGE_SOMJS_DV";
        NSLog(@"%@",s);[s writeToFile:[documents() stringByAppendingPathComponent:@"result.txt"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    });return YES;
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(FixtureApp.class));}}
'''


def main(source, target):
    target.mkdir(parents=True)
    # Use actual production policy, profiles and repository integration.
    for name in ("DS2TouchPolicy.h", "DS2TouchProfile.h", "DS2TouchProfile.m", "DS2GitHub.h", "DS2GitHub.m", "ios_motion.h", "DS2TouchMeter.h"):
        shutil.copyfile(source/name,target/name)
    shutil.copyfile(source/"host/ds2_menu_context.c",target/"ds2_menu_context.c")
    (target/"host.h").write_text('''#pragma once
#include <stdint.h>
uint32_t word(uint32_t);
uint8_t byte(uint32_t);
#define MEM32 word
#define MEM8 byte
int void_vm_readable(uint32_t,uint32_t);
void void_log(const char *,...);
''')
    (target/"ios_ui.h").write_text('''#pragma once
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
void ios_swipe(float,float);
void ios_trace(const char *,...);
@interface DS2Pad : UIView
@property(nonatomic) BOOL invert;
-(void)reset;
@end
''')
    (target/"DS2UILanguage.h").write_text('''#pragma once
#import <Foundation/Foundation.h>
NSString *DS2Text(NSString *,NSString *);
''')
    code=(source/"DS2CompactPad.m").read_text()
    anchor="@interface DS2GestureContact : NSObject"
    assert code.count(anchor)==1
    code=code.replace(anchor,FIXTURE_PREFIX+anchor)
    anchor="\n@end\n\nDS2Pad *DS2CreateCompactPad"
    assert code.count(anchor)==1
    (target/"DS2CompactPad.m").write_text(code.replace(anchor,CHECKS+anchor))
    (target/"main.m").write_text(MAIN)
    app=target/"SavePageFixture.app";app.mkdir()
    (app/"Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier":"com.somjs.ds2.ios.savepagefixture",
        "CFBundleExecutable":"SavePageFixture","CFBundleName":"DS2 Save Fixture","CFBundleVersion":"1",
        "CFBundleShortVersionString":"1.0","CFBundlePackageType":"APPL","MinimumOSVersion":"15.0",
        "LSRequiresIPhoneOS":True,"UILaunchScreen":{},"UISupportedInterfaceOrientations":["UIInterfaceOrientationLandscapeLeft","UIInterfaceOrientationLandscapeRight"]}))
    sdk=subprocess.check_output(["xcrun","--sdk","iphonesimulator","--show-sdk-path"],text=True).strip()
    common=["xcrun","--sdk","iphonesimulator","clang","-target","arm64-apple-ios15.0-simulator","-isysroot",sdk,"-O1","-I",str(target),"-I",str(source)]
    obj=target/"menu.o"
    subprocess.run(common+["-std=gnu11","-c",str(target/"ds2_menu_context.c"),"-o",str(obj)],check=True)
    command=common+["-fobjc-arc"]
    for fw in ("UIKit","Foundation","QuartzCore","CoreGraphics","UniformTypeIdentifiers"):
        command.extend(["-framework",fw])
    command.extend(["-o",str(app/"SavePageFixture"),str(obj)] + [str(target/n) for n in ("main.m","DS2CompactPad.m","DS2TouchProfile.m","DS2GitHub.m")])
    subprocess.run(command,check=True)
    subprocess.run(["codesign","-f","-s","-","--timestamp=none",str(app)],check=True)
    print(app)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
