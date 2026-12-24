"""Build an isolated UIKit fixture from the real D85 harness and Latter_Brilliant sources."""

import importlib.util
from pathlib import Path
import plistlib
import subprocess
import sys


CHECKS = r'''
-(BOOL)fixtureLatterBrilliant{
    #define CHECK(x) do { if(!(x)){fixtureFailure(__LINE__,NO,#x);return NO;} }while(0)
    CHECK(_latterBrilliant&&!_dv&&[_profile[@"profile"] isEqual:@"latter-brilliant"]);
    CHECK(![_profile[@"swipes"] boolValue]&&[_profile[@"rigLocator"] boolValue]);
    memset(fixtureState,0,sizeof fixtureState);
    fixtureSwipeX=0;fixtureKey=0;
    fixtureState[0]=1;fixtureState[6]=1;fixtureState[8]=1;fixtureState[9]=8;fixtureState[16]=1;fixtureLogic=2;
    ds2_game_menu_tick();[self sample];[self fixtureDraw];
    CHECK(_pane==0&&!_floating&&![self fixtureTarget:TouchFire].control);
    FixtureFinger *(^fingerAt)(CGPoint) = ^FixtureFinger *(CGPoint point){
        FixtureFinger *finger=[FixtureFinger new];finger.point=point;return finger;
    };
    CGPoint (^center)(TouchControl) = ^CGPoint(TouchControl control){
        CGRect hit=[self fixtureTarget:control].hit;
        return CGPointMake(CGRectGetMidX(hit),CGRectGetMidY(hit));
    };
    FixtureFinger *left=fingerAt(CGPointMake(130,175));
    NSSet *leftTouches=[NSSet setWithObject:left];
    [self touchesBegan:leftTouches withEvent:nil];
    left.point=CGPointMake(161,117);[self touchesMoved:leftTouches withEvent:nil];
    CHECK(fixtureLX>0&&fixtureLY>0);
    [self touchesEnded:leftTouches withEvent:nil];CHECK(fixtureLX==0&&fixtureLY==0);
    FixtureFinger *right=fingerAt(CGPointMake(445,146));
    NSSet *rightTouches=[NSSet setWithObject:right];
    [self touchesBegan:rightTouches withEvent:nil];
    right.point=CGPointMake(487,146);[self touchesMoved:rightTouches withEvent:nil];
    [self touchesEnded:rightTouches withEvent:nil];CHECK(fixtureSwipeX>0&&fixtureLT==0);
    CHECK([self fixtureTap:TouchStandbyAmmo]&&fixtureKey=='R');
    right.point=CGPointMake(445,146);
    [self touchesBegan:rightTouches withEvent:nil];[self touchesEnded:rightTouches withEvent:nil];
    CHECK(fixtureLT==255&&fixtureRT==0);
    fixtureState[2]=1;[self sample];[self fixtureDraw];
    [self touchesBegan:rightTouches withEvent:nil];[self touchesEnded:rightTouches withEvent:nil];
    CHECK(fixtureRT==255);

    fixtureState[2]=0;fixtureState[21]=42;fixtureState[22]=2;
    [self reset];[self sample];[self fixtureDraw];
    FixtureFinger *use=fingerAt(center(TouchUse));NSSet *useTouches=[NSSet setWithObject:use];
    [self touchesBegan:useTouches withEvent:nil];
    CHECK(fixtureButtons==DS2A&&[_contacts objectForKey:(UITouch *)use].holdSource==DS2HoldUse);
    [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==0);
    fixtureState[21]=0;fixtureState[22]=0;[self sample];[self fixtureDraw];
    [self touchesBegan:useTouches withEvent:nil];CHECK(fixtureButtons==DS2A);
    [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==0);

    fixtureState[0]=0;ds2_game_menu_tick();[self sample];[self fixtureDraw];
    CHECK(_actorGap&&_pane==0&&[self target:use.point].control==TouchUse);
    for(int i=0;i<3;i++){
        [self touchesBegan:useTouches withEvent:nil];
        DS2GestureContact *contact=[_contacts objectForKey:(UITouch *)use];
        CHECK(fixtureButtons==DS2A&&contact.holdSource==DS2HoldDirect&&contact.token==0);
        [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==0);
    }
    [self touchesBegan:useTouches withEvent:nil];use.point=CGPointMake(use.point.x-_unit,use.point.y);
    [self touchesMoved:useTouches withEvent:nil];CHECK(fixtureButtons==0);
    [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==0);
    use.point=center(TouchUse);[self touchesBegan:useTouches withEvent:nil];
    [self touchesCancelled:useTouches withEvent:nil];CHECK(fixtureButtons==0&&!_contacts.count);
    [self touchesBegan:useTouches withEvent:nil];CHECK(fixtureButtons==DS2A);
    ds2_game_save_page_event(0x130000,0x17);fixtureLogic=1;ds2_game_menu_tick();[self sample];[self fixtureDraw];
    CHECK(_savePhase==DS2SaveOpening&&fixtureButtons==0&&!_contacts.count);
    [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==0);
    ds2_game_save_page_event(0x130000,0x19);[self sample];[self fixtureDraw];
    CHECK(_savePhase==DS2SaveReady&&[self fixtureTap:TouchPanelCancel]&&fixtureButtons==DS2B);
    fixtureState[0]=1;fixtureState[5]=1;fixtureLogic=2;ds2_game_menu_tick();[self sample];[self fixtureDraw];
    CHECK(_floating&&!_savePhase&&_pane==0);
    use.point=center(TouchUse);
    [self touchesBegan:useTouches withEvent:nil];
    DS2GestureContact *floating=[_contacts objectForKey:(UITouch *)use];
    CHECK(floating&&floating.control==TouchUse&&fixtureButtons==0);
    floating.pressed-=.50;
    [self touchesEnded:useTouches withEvent:nil];CHECK(fixtureButtons==DS2Takeoff);
    [self reset];
    NSLog(@"PASS Latter_Brilliant free drag, aim/fire/reload, grounded hold, three fresh actor-gap A edges, slip/cancel, save handoff and zero-G");
    return YES;
    #undef CHECK
}
'''

APP = r'''
@interface FixtureScene : UIResponder <UIWindowSceneDelegate>
@property(nonatomic,strong) UIWindow *window;
@property(nonatomic) BOOL hasRun;
@end
@implementation FixtureScene
-(void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options{
    (void)session;(void)options;
    self.window=[[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    self.window.rootViewController=[UIViewController new];
    [self.window makeKeyAndVisible];
}
-(void)sceneDidBecomeActive:(UIScene *)scene{
    (void)scene;
    if(self.hasRun)return;
    self.hasRun=YES;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,500*NSEC_PER_MSEC),dispatch_get_main_queue(),^{
        BOOL passed=YES;
        CGRect frame=CGRectMake(0,0,667,375);
        UIViewController *host=self.window.rootViewController;
        for(int i=0;i<2;i++){
            languageEnglish=i==1;
            DS2Pad *pad=DS2CreateCompactPad(frame,i!=0);
            [host.view addSubview:pad];[pad setNeedsLayout];[pad layoutIfNeeded];
            passed=[pad fixtureExercise]&&passed;[pad removeFromSuperview];
        }
        languageEnglish=YES;
        DS2Pad *mobile=DS2CreateLatterBrilliantPad(frame);
        [host.view addSubview:mobile];[mobile setNeedsLayout];[mobile layoutIfNeeded];
        passed=[mobile fixtureLatterBrilliant]&&passed;[mobile removeFromSuperview];
        NSString *s=passed?@"PASS LATTER_BRILLIANT_COMPAT_IOS":@"FAIL LATTER_BRILLIANT_COMPAT_IOS";
        NSLog(@"%@",s);
        [s writeToFile:[documents() stringByAppendingPathComponent:@"result.txt"] atomically:YES
              encoding:NSUTF8StringEncoding error:NULL];
    });
}
@end
@interface FixtureApp : UIResponder <UIApplicationDelegate>
@end
@implementation FixtureApp
-(UISceneConfiguration *)application:(UIApplication *)application configurationForConnectingSceneSession:(UISceneSession *)session options:(UISceneConnectionOptions *)options{
    (void)application;(void)options;
    UISceneConfiguration *configuration=[[UISceneConfiguration alloc] initWithName:@"Fixture" sessionRole:session.role];
    configuration.delegateClass=FixtureScene.class;
    return configuration;
}
@end
'''


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"D85 fixture anchor changed: {before}")
    return text.replace(before, after, 1)


def main(source, fixture_dir, base):
    spec = importlib.util.spec_from_file_location("save_fixture", base)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load fixture builder {base}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CHECKS += CHECKS
    module.FIXTURE_PREFIX = replace_once(module.FIXTURE_PREFIX, "extern int fixtureLX;",
        "extern int fixtureLX,fixtureLY;\nextern unsigned fixtureLT,fixtureRT,fixtureKey;\nextern float fixtureSwipeX;")
    main_source = module.MAIN
    for before, after in (
        ("extern DS2Pad *DS2CreateCompactPad(CGRect,BOOL);", "extern DS2Pad *DS2CreateCompactPad(CGRect,BOOL);\nextern DS2Pad *DS2CreateLatterBrilliantPad(CGRect);"),
        ("int fixtureLX;", "int fixtureLX,fixtureLY;\nunsigned fixtureLT,fixtureRT,fixtureKey;\nfloat fixtureSwipeX;"),
        ("void ios_swipe(float x,float y){(void)x;(void)y;}", "void ios_swipe(float x,float y){(void)y;fixtureSwipeX+=x;}"),
        ("void void_input_key(uint32_t vk,int down){(void)vk;(void)down;}", "void void_input_key(uint32_t vk,int down){if(down)fixtureKey=vk;}"),
        ("fixtureButtons=b;fixtureLX=lx;return 1;", "fixtureButtons=b;fixtureLX=lx;fixtureLY=ly;fixtureLT=lt;fixtureRT=rt;return 1;"),
        ("-(BOOL)fixtureExercise;\n@end", "-(BOOL)fixtureExercise;\n-(BOOL)fixtureLatterBrilliant;\n@end"),
    ):
        main_source = replace_once(main_source, before, after)
    app_start = main_source.index("@interface FixtureApp")
    app_end = main_source.index("int main(int argc", app_start)
    module.MAIN = main_source[:app_start] + APP + main_source[app_end:]
    module.main(source, fixture_dir)

    app = fixture_dir / "SavePageFixture.app"
    info = app / "Info.plist"
    plist = plistlib.loads(info.read_bytes())
    plist["CFBundleIdentifier"] = "com.somjs.ds2.ios.latterbrilliantfixture"
    plist["UIApplicationSceneManifest"] = {
        "UIApplicationSupportsMultipleScenes": False,
        "UISceneConfigurations": {
            "UIWindowSceneSessionRoleApplication": [{
                "UISceneConfigurationName": "Fixture",
                "UISceneDelegateClassName": "FixtureScene",
            }],
        },
    }
    info.write_bytes(plistlib.dumps(plist))
    subprocess.run(["codesign", "-f", "-s", "-", "--timestamp=none", str(app)], check=True)
    subprocess.run(["codesign", "--verify", "--strict", str(app)], check=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: build_latter_brilliant_fixture.py <production ios> <fixture dir> <D85 builder>")
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
