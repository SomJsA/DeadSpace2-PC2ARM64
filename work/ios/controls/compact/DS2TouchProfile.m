#import "DS2TouchProfile.h"
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <CoreFoundation/CoreFoundation.h>
#include <math.h>

static NSString *T(NSString *zh,NSString *en){
    return [NSLocale.preferredLanguages.firstObject.lowercaseString hasPrefix:@"zh"]?zh:en;
}
static NSString *profileKey(BOOL dv){return dv?@"DS2.Touch.DV.1":@"DS2.Touch.SomJs.1";}
static NSString *const sensitivityKey=@"DS2.Touch.Sensitivity.1";
static NSArray<NSString *> *buttonIDs(void){
    return @[@"rig",@"strike",@"use",@"tk",@"alt",@"exitAim",@"gauge",@"ammo",@"heal",@"bag",@"nav",@"pause",@"fire",@"stasis",@"reload"];
}
static NSArray<NSString *> *switches(void){
    return @[@"rigLocator",@"navAlways",@"pauseAlways",@"edge",@"haptic",@"swipes",@"autoDisarm",@"interactionDisarm",@"kinesisDisarm"];
}
static BOOL numeric(id value){return [value isKindOfClass:NSNumber.class]&&CFGetTypeID((__bridge CFTypeRef)value)!=CFBooleanGetTypeID();}
static BOOL integer(id value,int min,int max){
    if(!numeric(value))return NO;
    double n=[value doubleValue];
    return isfinite(n)&&n>=min&&n<=max&&floor(n)==n;
}
static BOOL fraction(id v){return numeric(v)&&isfinite([v doubleValue])&&[v doubleValue]>=0&&[v doubleValue]<=1;}
static NSDictionary *defaults(BOOL dv){
    return @{@"format":@1,@"profile":dv?@"dv":@"somjs",@"aimSpeed":@100,@"holdMs":@215,
             @"compactTop":@YES,@"rigLocator":@NO,@"navAlways":@(dv),@"pauseAlways":@(dv),@"edge":@(dv),@"haptic":@YES,
             @"swipes":@YES,@"autoDisarm":@YES,@"interactionDisarm":@YES,@"kinesisDisarm":@YES,
             dv?@"project":@"somThrow":@(!dv),@"actions":@[@1,@2,@3,@4,@5,@11],
             @"buttons":@{@"ammo":@{@"area":@122},@"tk":@{@"hidden":@(dv)},@"exitAim":@{@"hidden":@(dv)},
                           @"fire":@{@"hidden":@YES},@"stasis":@{@"hidden":@YES},@"reload":@{@"hidden":@YES}}};
}
static NSDictionary *normalise(id raw,BOOL dv){
    if(![raw isKindOfClass:NSDictionary.class])return nil;
    NSDictionary *input=raw;
    NSDictionary *base=defaults(dv);
    if(![input[@"format"] isEqual:@1]||![input[@"profile"] isEqual:base[@"profile"]])return nil;
    id actions=input[@"actions"],buttons=input[@"buttons"];
    if(![actions isKindOfClass:NSArray.class]||[actions count]!=6||![buttons isKindOfClass:NSDictionary.class])return nil;
    for(id item in actions)if(!integer(item,0,11))return nil;
    NSMutableDictionary *result=[base mutableCopy];
    result[@"actions"]=actions;
    for(NSString *key in [switches() arrayByAddingObjectsFromArray:@[@"compactTop",dv?@"project":@"somThrow"]]){
        id value=input[key];
        if(value){
            if(![value isKindOfClass:NSNumber.class] || CFGetTypeID((__bridge CFTypeRef)value)!=CFBooleanGetTypeID())return nil;
            result[key]=value;
        }
    }
    if(integer(input[@"aimSpeed"],40,2500))result[@"aimSpeed"]=input[@"aimSpeed"];
    if([@[@100,@140,@180,@215,@260,@320] containsObject:input[@"holdMs"]?:@0])result[@"holdMs"]=input[@"holdMs"];
    NSMutableDictionary *validated=[base[@"buttons"] mutableCopy];
    for(NSString *key in buttonIDs()){
        id b=buttons[key];if(!b)continue;
        if(![b isKindOfClass:NSDictionary.class])return nil;
        NSMutableDictionary *v=[validated[key] mutableCopy]?:[NSMutableDictionary dictionary];
        if(b[@"x"]||b[@"y"]){
            if(!fraction(b[@"x"])||!fraction(b[@"y"]))return nil;
            v[@"x"]=b[@"x"];v[@"y"]=b[@"y"];
        }
        for(NSString *num in @[@"size",@"area",@"alpha"]){
            id a=b[num];if(!a)continue;
            if(!integer(a,25,150)||([num isEqual:@"alpha"]&&[a intValue]>100))return nil;
            v[num]=a;
        }
        id hidden=b[@"hidden"];
        if(hidden&&![key isEqual:@"rig"]){
            if(![hidden isKindOfClass:NSNumber.class]||CFGetTypeID((__bridge CFTypeRef)hidden)!=CFBooleanGetTypeID())return nil;
            v[@"hidden"]=hidden;
        }
        validated[key]=v;
    }
    result[@"buttons"]=validated;
    return result;
}

NSDictionary *DS2ReadTouchProfile(BOOL dv){
    NSDictionary *stored=[NSUserDefaults.standardUserDefaults dictionaryForKey:profileKey(dv)];
    return normalise(stored,dv)?:defaults(dv);
}
NSDictionary *DS2ReadTouchSensitivity(void){
    NSDictionary *stored=[NSUserDefaults.standardUserDefaults dictionaryForKey:sensitivityKey];
    return @{@"normal":integer(stored[@"normal"],50,1500)?stored[@"normal"]:@100,
             @"aim":integer(stored[@"aim"],40,2500)?stored[@"aim"]:@100};
}
NSString *DS2TouchActionName(NSInteger value){
    NSArray *items=@[T(@"取消",@"Cancel"),T(@"交互",@"Interact"),T(@"背包",@"Inventory"),T(@"踩踏",@"Stomp"),
        T(@"补血",@"Heal"),T(@"静滞",@"Stasis"),T(@"换弹",@"Reload"),T(@"念力",@"Kinesis"),T(@"指路",@"Locator"),
        T(@"暂停",@"Pause"),T(@"出拳",@"Melee"),T(@"起飞／降落",@"Take off / Land")];
    return value>=0&&value<items.count?items[value]:items[0];
}

static NSArray<NSString *> *buttonNames(void){
    return @[@"RIG",T(@"近战／开火",@"Melee / Fire"),T(@"交互",@"Interact"),T(@"念力",@"Kinesis"),T(@"副模式",@"Alt fire"),
        T(@"退瞄",@"Lower aim"),T(@"背部静滞",@"Stasis on suit"),T(@"弹药",@"Ammo"),T(@"补血",@"Heal"),T(@"背包",@"Inventory"),
        T(@"指路",@"Locator"),T(@"暂停",@"Pause"),T(@"开火",@"Fire"),T(@"静滞键",@"Stasis"),T(@"换弹键",@"Reload")];
}
static const CGPoint xyDefaults[]={{.934,.12},{.085,.16},{.90,.86},{.77,.80},{.94,.61},
    {.87,.66},{.335,.72},{.46,.73},{.32,.56},{.20,.13},{.34,.13},{.47,.13},{.73,.66},{.63,.76},{.84,.74}};

@interface DS2TouchEdit : UITableViewController <UIDocumentPickerDelegate>
@property(nonatomic) BOOL dv;
@property(nonatomic,strong) NSMutableDictionary *profile,*sensitivity;
@property(nonatomic,strong) NSURL *exportURL;
@end

@implementation DS2TouchEdit
-(void)viewDidLoad{
    [super viewDidLoad];
    self.title=_dv?T(@"DV 小巧思",@"DV Compact"):T(@"SomJs 小巧思",@"SomJs Compact");
    self.navigationItem.leftBarButtonItem=[[UIBarButtonItem alloc] initWithTitle:T(@"取消",@"Cancel")
         style:UIBarButtonItemStylePlain target:self action:@selector(close)];
    self.navigationItem.rightBarButtonItem=[[UIBarButtonItem alloc] initWithTitle:T(@"保存",@"Save")
         style:UIBarButtonItemStyleDone target:self action:@selector(save)];
}
-(void)close{[self dismissViewControllerAnimated:YES completion:nil];}
-(void)save{
    NSDictionary *saved=normalise(_profile,_dv);
    if(!saved){[self alert:T(@"配置值有误",@"Invalid settings")];return;}
    [NSUserDefaults.standardUserDefaults setObject:saved forKey:profileKey(_dv)];
    [NSUserDefaults.standardUserDefaults setObject:_sensitivity forKey:sensitivityKey];
    [self close];
}
-(void)alert:(NSString *)text{
    UIAlertController *a=[UIAlertController alertControllerWithTitle:text message:nil preferredStyle:UIAlertControllerStyleAlert];
    [a addAction:[UIAlertAction actionWithTitle:@"OK" style:UIAlertActionStyleCancel handler:nil]];
    [self presentViewController:a animated:YES completion:nil];
}
-(NSInteger)numberOfSectionsInTableView:(UITableView *)table{return 5;}
-(NSInteger)tableView:(UITableView *)table numberOfRowsInSection:(NSInteger)section{
    return section==0?2:section==1?6:section==2?switches().count+2:section==3?buttonIDs().count:3;
}
-(NSString *)tableView:(UITableView *)table titleForHeaderInSection:(NSInteger)section{
    return @[T(@"灵敏度（两套共用）",@"Sensitivity (shared)"),T(@"交互键",@"Interaction gestures"),
             T(@"偏好",@"Preferences"),T(@"按键位置",@"Button placement"),T(@"配置文件",@"Profiles")][section];
}
-(UITableViewCell *)tableView:(UITableView *)table cellForRowAtIndexPath:(NSIndexPath *)path{
    UITableViewCell *cell=[[UITableViewCell alloc] initWithStyle:UITableViewCellStyleValue1 reuseIdentifier:nil];
    NSInteger i=path.row;
    if(path.section==0){
        cell.textLabel.text=i?T(@"瞄准",@"Aim"):T(@"普通／无重力",@"Look / zero gravity");
        cell.detailTextLabel.text=[NSString stringWithFormat:@"%@%%",_sensitivity[i?@"aim":@"normal"]];
    }else if(path.section==1){
        cell.textLabel.text=@[T(@"轻点",@"Tap"),T(@"上滑",@"Swipe up"),T(@"下滑",@"Swipe down"),
            T(@"左滑",@"Swipe left"),T(@"右滑",@"Swipe right"),T(@"长按松手",@"Hold, then release")][i];
        cell.detailTextLabel.text=DS2TouchActionName([_profile[@"actions"][i] integerValue]);
    }else if(path.section==2){
        cell.textLabel.text=@[T(@"RIG 长按指路",@"RIG hold for locator"),T(@"独立指路键",@"Show Locator"),
            T(@"独立暂停键",@"Show Pause"),T(@"右缘退瞄",@"Tap right edge to lower aim"),T(@"触感反馈",@"Haptics"),
            T(@"交互键滑动",@"Interaction swipes"),T(@"疾跑后退瞄",@"Lower aim on sprint"),
            T(@"交互后退瞄",@"Lower aim on interact"),T(@"念力收取后退瞄",@"Lower aim after pickup"),
            T(@"持物轻点投射",@"Tap to throw a held object"),T(@"连发延时",@"Hold-to-fire delay")][i];
        NSString *key=i<switches().count?switches()[i]:i==switches().count?(_dv?@"project":@"somThrow"):@"holdMs";
        cell.detailTextLabel.text=[key isEqual:@"holdMs"]?[NSString stringWithFormat:@"%@ ms",_profile[key]]:
             ([_profile[key] boolValue]?T(@"开",@"On"):T(@"关",@"Off"));
    }else if(path.section==3){
        cell.textLabel.text=buttonNames()[i];cell.accessoryType=UITableViewCellAccessoryDisclosureIndicator;
        NSDictionary *b=_profile[@"buttons"][buttonIDs()[i]];
        cell.detailTextLabel.text=b[@"x"]?T(@"自定义",@"Custom"):T(@"默认",@"Default");
    }else cell.textLabel.text=@[T(@"导入配置",@"Import profile"),T(@"导出当前配置",@"Export profile"),T(@"还原默认",@"Restore defaults")][i];
    return cell;
}
-(void)numbers:(NSString *)title values:(NSArray<NSString *> *)values placeholders:(NSArray<NSString *> *)names
       completion:(BOOL (^)(NSArray<NSNumber *> *))completion{
    UIAlertController *a=[UIAlertController alertControllerWithTitle:title message:nil preferredStyle:UIAlertControllerStyleAlert];
    for(NSUInteger i=0;i<values.count;i++)[a addTextFieldWithConfigurationHandler:^(UITextField *field){
        field.keyboardType=UIKeyboardTypeNumbersAndPunctuation;field.text=values[i];field.placeholder=names[i];
        field.accessibilityLabel=names[i];
    }];
    [a addAction:[UIAlertAction actionWithTitle:T(@"取消",@"Cancel") style:UIAlertActionStyleCancel handler:nil]];
    [a addAction:[UIAlertAction actionWithTitle:T(@"应用",@"Apply") style:UIAlertActionStyleDefault handler:^(UIAlertAction *action){
        NSMutableArray *picked=[NSMutableArray array];
        for(UITextField *field in a.textFields){
            NSScanner *scanner=[NSScanner scannerWithString:field.text?:@""];
            double value;if(![scanner scanDouble:&value]||!scanner.isAtEnd||!isfinite(value))return;
            [picked addObject:@(value)];
        }
        if(completion(picked))[self.tableView reloadData];
    }]];
    [self presentViewController:a animated:YES completion:nil];
}
-(void)chooseAction:(NSIndexPath *)path{
    UIAlertController *a=[UIAlertController alertControllerWithTitle:T(@"选择动作",@"Choose action") message:nil preferredStyle:UIAlertControllerStyleAlert];
    for(NSInteger i=0;i<12;i++)[a addAction:[UIAlertAction actionWithTitle:DS2TouchActionName(i) style:UIAlertActionStyleDefault
         handler:^(UIAlertAction *action){NSMutableArray *m=[self.profile[@"actions"] mutableCopy];m[path.row]=@(i);self.profile[@"actions"]=m;[self.tableView reloadData];}]];
    [a addAction:[UIAlertAction actionWithTitle:T(@"取消",@"Cancel") style:UIAlertActionStyleCancel handler:nil]];
    [self presentViewController:a animated:YES completion:nil];
}
-(void)editButton:(NSInteger)i{
    NSString *key=buttonIDs()[i];NSDictionary *b=_profile[@"buttons"][key];
    CGPoint def=xyDefaults[i];if(i==2&&_dv)def.y=.35;
    NSArray *values=@[[NSString stringWithFormat:@"%.1f",100*(b[@"x"]?[b[@"x"] doubleValue]:def.x)],
                      [NSString stringWithFormat:@"%.1f",100*(b[@"y"]?[b[@"y"] doubleValue]:def.y)],
                      [(b[@"size"]?:@100) stringValue],[(b[@"alpha"]?:@100) stringValue],
                      [(b[@"area"]?:@100) stringValue],[(b[@"hidden"]?:@NO) intValue]?@"1":@"0"];
    [self numbers:buttonNames()[i] values:values placeholders:@[T(@"横向位置 0–100",@"X 0–100"),T(@"纵向位置 0–100",@"Y 0–100"),
        T(@"大小 25–150",@"Size 25–150"),T(@"透明度 25–100",@"Opacity 25–100"),
        T(@"触控范围 25–150",@"Touch area 25–150"),T(@"隐藏 0 或 1",@"Hide 0 or 1")] completion:^BOOL(NSArray *v){
        for(int n=0;n<2;n++)if([v[n] doubleValue]<0||[v[n] doubleValue]>100)return NO;
        if(!integer(v[2],25,150)||!integer(v[3],25,100)||!integer(v[4],25,150)||!integer(v[5],0,1))return NO;
        NSMutableDictionary *all=[self.profile[@"buttons"] mutableCopy];
        all[key]=@{@"x":@([v[0] doubleValue]/100),@"y":@([v[1] doubleValue]/100),@"size":v[2],@"alpha":v[3],
                   @"area":v[4],@"hidden":@(![key isEqual:@"rig"]&&[v[5] boolValue])};
        self.profile[@"buttons"]=all;return YES;
    }];
}
-(void)importProfile{
    UIDocumentPickerViewController *picker=[[UIDocumentPickerViewController alloc] initForOpeningContentTypes:@[UTTypeJSON] asCopy:YES];
    picker.delegate=self;[self presentViewController:picker animated:YES completion:nil];
}
-(void)exportProfile{
    NSError *error=nil;
    NSData *data=[NSJSONSerialization dataWithJSONObject:_profile options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:&error];
    if(!data){[self alert:T(@"无法导出",@"Export failed")];return;}
    NSURL *temp=[NSURL fileURLWithPath:NSTemporaryDirectory() isDirectory:YES];
    NSURL *url=[temp URLByAppendingPathComponent:[NSString stringWithFormat:@"DS2-%@-%@.json",_profile[@"profile"],NSUUID.UUID.UUIDString]];
    if(![data writeToURL:url options:NSDataWritingAtomic error:&error])return;
    _exportURL=url;
    UIDocumentPickerViewController *picker=[[UIDocumentPickerViewController alloc] initForExportingURLs:@[url] asCopy:YES];
    picker.delegate=self;[self presentViewController:picker animated:YES completion:nil];
}
-(void)discardExport{
    if(_exportURL){[NSFileManager.defaultManager removeItemAtURL:_exportURL error:NULL];_exportURL=nil;}
}
-(void)documentPickerWasCancelled:(UIDocumentPickerViewController *)controller{[self discardExport];}
-(void)documentPicker:(UIDocumentPickerViewController *)controller didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls{
    if(_exportURL){[self discardExport];return;}
    NSURL *url=urls.firstObject;
    NSNumber *length=nil;
    BOOL accessed=[url startAccessingSecurityScopedResource];
    BOOL small=[url getResourceValue:&length forKey:NSURLFileSizeKey error:NULL]&&length.unsignedIntegerValue<=32768;
    NSData *data=small?[NSData dataWithContentsOfURL:url options:0 error:NULL]:nil;
    if(accessed)[url stopAccessingSecurityScopedResource];
    id obj=data?[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL]:nil;
    NSDictionary *valid=normalise(obj,_dv);
    if(valid){_profile=[valid mutableCopy];[self.tableView reloadData];}
    else [self alert:T(@"请选择同一方案的有效 JSON",@"Choose a valid JSON for this profile")];
}
-(void)tableView:(UITableView *)table didSelectRowAtIndexPath:(NSIndexPath *)path{
    [table deselectRowAtIndexPath:path animated:YES];
    NSInteger i=path.row;
    if(path.section==0){
        NSString *key=i?@"aim":@"normal";
        [self numbers:T(@"灵敏度",@"Sensitivity") values:@[[_sensitivity[key] stringValue]]
           placeholders:@[i?@"40–2500":@"50–1500"] completion:^BOOL(NSArray *v){
            if(!integer(v[0],i?40:50,i?2500:1500))return NO;self.sensitivity[key]=v[0];return YES;
        }];
    }else if(path.section==1)[self chooseAction:path];
    else if(path.section==2){
        if(i==switches().count+1){
            NSArray *choices=@[@100,@140,@180,@215,@260,@320];
            NSUInteger at=[choices indexOfObject:_profile[@"holdMs"]];
            _profile[@"holdMs"]=choices[at==NSNotFound?3:(at+1)%choices.count];
        }else{
            NSString *key=i<switches().count?switches()[i]:(_dv?@"project":@"somThrow");
            _profile[key]=@(![_profile[key] boolValue]);
        }
        [table reloadData];
    }else if(path.section==3)[self editButton:i];
    else if(i==0)[self importProfile];
    else if(i==1)[self exportProfile];
    else{_profile=[defaults(_dv) mutableCopy];[table reloadData];}
}
@end

void DS2OpenTouchEditor(UIViewController *owner,BOOL dv){
    DS2TouchEdit *editor=[[DS2TouchEdit alloc] initWithStyle:UITableViewStyleInsetGrouped];
    editor.dv=dv;editor.profile=[DS2ReadTouchProfile(dv) mutableCopy];editor.sensitivity=[DS2ReadTouchSensitivity() mutableCopy];
    UINavigationController *nav=[[UINavigationController alloc] initWithRootViewController:editor];
    nav.modalPresentationStyle=UIModalPresentationFullScreen;[owner presentViewController:nav animated:YES completion:nil];
}
