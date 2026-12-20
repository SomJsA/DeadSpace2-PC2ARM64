#import <UIKit/UIKit.h>

extern NSURL *DS2CreateDiagnostics(NSURL *data, NSError **error);
extern void DS2ArchiveDiagnostics(NSURL *data);

@interface DS2DiagnosticFixture : UIResponder<UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@property(nonatomic,strong) NSURL *sandbox;
@end

@implementation DS2DiagnosticFixture
-(void)result:(NSString *)status {
    NSURL *file=[self.sandbox URLByAppendingPathComponent:@"diagnostic-test.txt"];
    [status writeToURL:file atomically:YES encoding:NSUTF8StringEncoding error:nil];
    NSLog(@"%@",status);
}
-(void)exercise:(UIViewController *)root {
    NSFileManager *fs=NSFileManager.defaultManager;
    NSURL *data=[self.sandbox URLByAppendingPathComponent:@"fixture" isDirectory:YES];
    if(![fs createDirectoryAtURL:data withIntermediateDirectories:YES attributes:nil error:nil]){
        [self result:@"FAIL fixture directory"];
        return;
    }
    NSURL *guest=[data URLByAppendingPathComponent:@"ds2.log"];
    NSURL *host=[data URLByAppendingPathComponent:@"host-log.txt"];
    [@"[gl] previous-scene-marker\n" writeToURL:guest atomically:YES encoding:NSUTF8StringEncoding error:nil];
    [@"[ios] before-next-run\n" writeToURL:host atomically:YES encoding:NSUTF8StringEncoding error:nil];
    DS2ArchiveDiagnostics(data);
    [@"[gl] current-scene-marker\n[network] 10.0.0.33 fixture-network\n"
       @"[guest] /private/var/mobile/fixture-personal\n"
       @"[guest] token=fixture-secret\n[guest] alpha@example.org\n"
       @"[crash] exception-code=-1\n"
       writeToURL:guest atomically:YES encoding:NSUTF8StringEncoding error:nil];
    [@"[DSaudio] short=104 shortAfterSignal=3 missingAfterSignal=1440\n"
       writeToURL:host atomically:YES encoding:NSUTF8StringEncoding error:nil];
    [@"fixture-save-must-not-export" writeToURL:[data URLByAppendingPathComponent:@"save.txt"]
       atomically:YES encoding:NSUTF8StringEncoding error:nil];

    NSError *error=nil;
    NSURL *report=DS2CreateDiagnostics(data,&error);
    NSString *text=report?[NSString stringWithContentsOfURL:report encoding:NSUTF8StringEncoding error:nil]:nil;
    for(NSString *required in @[@"previous-scene-marker",@"current-scene-marker",@"shortAfterSignal=3",
        @"missingAfterSignal=1440",@"Previous run snapshot",@"exception-code=-1",@"DS2 iOS diagnostics"]){
        if(![text containsString:required]){
            [self result:[@"FAIL missing " stringByAppendingString:required]];
            return;
        }
    }
    for(NSString *excluded in @[@"fixture-network",@"fixture-personal",@"fixture-secret",@"alpha@example.org",
        @"fixture-save-must-not-export",@"10.0.0.33"]){
        if([text containsString:excluded]){
            [self result:[@"FAIL disclosure " stringByAppendingString:excluded]];
            return;
        }
    }
    [text writeToURL:[self.sandbox URLByAppendingPathComponent:@"report-fixture.txt"]
        atomically:YES encoding:NSUTF8StringEncoding error:nil];
    UIActivityViewController *sheet=[[UIActivityViewController alloc] initWithActivityItems:@[report] applicationActivities:nil];
    sheet.popoverPresentationController.sourceView=root.view;
    sheet.popoverPresentationController.sourceRect=CGRectMake(24,24,1,1);
    [root presentViewController:sheet animated:NO completion:^{
        if(root.presentedViewController!=sheet || !sheet.view.window){
            [self result:@"FAIL share sheet not visible"];
            return;
        }
        [root dismissViewControllerAnimated:NO completion:^{
            [fs removeItemAtURL:report error:nil];
            [self result:@"PASS diagnostic export, previous-run snapshot, privacy filter and UIKit Share sheet"];
        }];
    }];
}
-(BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    self.sandbox=[NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    UIViewController *root=[UIViewController new];
    root.view.backgroundColor=UIColor.blackColor;
    self.window.rootViewController=root;
    [self.window makeKeyAndVisible];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,NSEC_PER_SEC),dispatch_get_main_queue(),^{[self exercise:root];});
    return YES;
}
@end

int main(int argc,char **argv) {
    @autoreleasepool {
        return UIApplicationMain(argc,argv,nil,NSStringFromClass(DS2DiagnosticFixture.class));
    }
}
