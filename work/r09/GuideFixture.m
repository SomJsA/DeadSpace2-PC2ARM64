#import <UIKit/UIKit.h>
#import "DS2TouchProfile.m"
#include <stdio.h>
#include <stdlib.h>

extern void DS2OpenSaveManager(UIViewController *owner,NSURL *root);

static void check(BOOL ok,const char *name){
    if(!ok){fprintf(stderr,"FAIL %s\n",name);exit(2);}
    fprintf(stderr,"PASS %s\n",name);
}

static void testProfiles(void){
    NSUserDefaults *prefs=NSUserDefaults.standardUserDefaults;
    for(NSNumber *scheme in @[@NO,@YES]){
        BOOL dv=scheme.boolValue;
        NSMutableDictionary *file=[defaults(dv) mutableCopy];
        check([file[@"flightMode"] isEqual:@"follow"],"factory profile follows ground");
        [file removeObjectForKey:@"flightMode"];
        [file removeObjectForKey:@"flightActions"];
        NSDictionary *legacy=normalise(file,dv);
        check([legacy[@"flightMode"] isEqual:@"independent"]&&[legacy[@"flightActions"] isEqual:@[@10,@3,@6,@5]],
              "legacy profile retains the original cross");
        file[@"flightVertical"]=@YES;
        check([normalise(file,dv)[@"flightActions"] isEqual:@[@12,@13,@6,@5]],"legacy vertical setting migrates");
        file[@"flightMode"]=dv?@"independent":@"follow";
        file[@"flightActions"]=dv?@[@12,@13,@6,@5]:@[@10,@3,@4,@5];
        NSData *data=[NSJSONSerialization dataWithJSONObject:file options:0 error:NULL];
        id imported=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
        NSDictionary *valid=normalise(imported,dv);
        check(valid!=nil&&normalise(imported,!dv)==nil,"JSON round trip and wrong scheme rejection");
        [prefs setObject:valid forKey:profileKey(dv)];
        NSDictionary *stored=DS2ReadTouchProfile(dv);
        check([stored[@"flightMode"] isEqual:file[@"flightMode"]]&&[stored[@"flightActions"] isEqual:file[@"flightActions"]],
              "saved flight map reads back unchanged");
        DS2TouchEdit *editor=[[DS2TouchEdit alloc] initWithStyle:UITableViewStyleInsetGrouped];
        editor.dv=dv;editor.profile=[stored mutableCopy];editor.sensitivity=[DS2ReadTouchSensitivity() mutableCopy];
        NSInteger rows=[editor tableView:editor.tableView numberOfRowsInSection:1];
        check(rows==(dv?11:7),"independent mode alone exposes four flight directions");
        UITableViewCell *mode=[editor tableView:editor.tableView cellForRowAtIndexPath:[NSIndexPath indexPathForRow:6 inSection:1]];
        check([mode.detailTextLabel.text isEqual:flightModeName(!dv)],"current mode shown in the editor");
        file[@"flightActions"]=@[@1,@2,@YES,@4];
        check(normalise(file,dv)==nil,"Boolean action rejected");
        file[@"flightActions"]=@[@1,@2,@14,@4];
        check(normalise(file,dv)==nil,"out-of-range action rejected");
    }
    check([DS2ReadTouchProfile(NO)[@"flightMode"] isEqual:@"follow"]&&
          [DS2ReadTouchProfile(YES)[@"flightMode"] isEqual:@"independent"],"profiles stay independent");
    for(NSNumber *scheme in @[@NO,@YES])[prefs removeObjectForKey:profileKey(scheme.boolValue)];
    fprintf(stderr,"R09_FIXTURE_PASS\n");
}

@interface R09Guide : UIViewController
@property(nonatomic,strong) NSURL *saveRoot;
@end
@implementation R09Guide
-(void)viewDidLoad{
    [super viewDidLoad];
    self.title=@"DS2 iOS · R0.9";
    self.view.backgroundColor=UIColor.systemBackgroundColor;
    UIStackView *group=[UIStackView new];
    group.axis=UILayoutConstraintAxisVertical;group.spacing=18;
    group.translatesAutoresizingMaskIntoConstraints=NO;
    [self.view addSubview:group];
    [NSLayoutConstraint activateConstraints:@[
        [group.centerXAnchor constraintEqualToAnchor:self.view.safeAreaLayoutGuide.centerXAnchor],
        [group.centerYAnchor constraintEqualToAnchor:self.view.safeAreaLayoutGuide.centerYAnchor],
        [group.widthAnchor constraintLessThanOrEqualToAnchor:self.view.safeAreaLayoutGuide.widthAnchor multiplier:.9]]];
    for(NSArray *item in @[@[@"SomJs Compact Settings",NSStringFromSelector(@selector(som))],
                            @[@"DV Compact Settings",NSStringFromSelector(@selector(dv))],
                            @[@"Saves",NSStringFromSelector(@selector(saves))]]){
        UIButton *button=[UIButton buttonWithType:UIButtonTypeSystem];
        [button setTitle:item[0] forState:UIControlStateNormal];
        button.titleLabel.font=[UIFont preferredFontForTextStyle:UIFontTextStyleTitle3];
        [button addTarget:self action:NSSelectorFromString(item[1]) forControlEvents:UIControlEventTouchUpInside];
        [group addArrangedSubview:button];
    }
}
-(void)som{DS2OpenTouchEditor(self,NO);}
-(void)dv{DS2OpenTouchEditor(self,YES);}
-(void)saves{DS2OpenSaveManager(self,self.saveRoot);}
@end

@interface R09Fixture : UIResponder <UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@end
@implementation R09Fixture
-(BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options{
    [NSUserDefaults.standardUserDefaults setInteger:DS2UILanguageEnglish forKey:DS2UILanguageKey];
    testProfiles();
    NSURL *documents=[NSFileManager.defaultManager URLsForDirectory:NSDocumentDirectory inDomains:NSUserDomainMask].firstObject;
    NSURL *demo=[documents URLByAppendingPathComponent:@"R09 Demo" isDirectory:YES];
    [NSFileManager.defaultManager createDirectoryAtURL:demo withIntermediateDirectories:YES attributes:nil error:NULL];
    NSURL *sample=[NSBundle.mainBundle URLForResource:@"Example" withExtension:@"deadspace2saved"];
    if(sample)[NSFileManager.defaultManager copyItemAtURL:sample
        toURL:[demo URLByAppendingPathComponent:@"Example.deadspace2saved"] error:NULL];
    R09Guide *guide=[R09Guide new];
    guide.saveRoot=[NSURL fileURLWithPath:[NSTemporaryDirectory() stringByAppendingPathComponent:@"R09 Guide Saves"]
                          isDirectory:YES];
    [NSFileManager.defaultManager createDirectoryAtURL:guide.saveRoot withIntermediateDirectories:YES attributes:nil error:NULL];
    self.window=[[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController=[[UINavigationController alloc] initWithRootViewController:guide];
    self.window.overrideUserInterfaceStyle=UIUserInterfaceStyleDark;
    [self.window makeKeyAndVisible];
    return YES;
}
@end

int main(int argc,char **argv){
    @autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass(R09Fixture.class));}
}
