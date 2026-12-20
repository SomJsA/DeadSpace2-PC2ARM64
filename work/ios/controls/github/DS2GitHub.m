#import "DS2GitHub.h"
#import "DS2UILanguage.h"

static NSString *const Project=@"https://github.com/SomJsA/DeadSpace2-PC2ARM64";
static NSString *const Raw=@"https://raw.githubusercontent.com/SomJsA/DeadSpace2-PC2ARM64/main/";
static NSString *const Index=@"community-controls/index.json";

static NSString *text(NSString *zh,NSString *en){return DS2Text(zh,en);}
static id object(id value,Class cls){return [value isKindOfClass:cls]?value:nil;}
static BOOL matches(id value,NSString *pattern){
    return object(value,NSString.class)&&[[NSPredicate predicateWithFormat:@"SELF MATCHES %@",pattern] evaluateWithObject:value];
}
static void openGitHub(NSString *path){
    [UIApplication.sharedApplication openURL:[NSURL URLWithString:[Project stringByAppendingString:path]] options:@{} completionHandler:nil];
}
static void respond(UIViewController *owner,NSString *title,NSString *message,NSString *label,void (^action)(void)){
    UIAlertController *view=[UIAlertController alertControllerWithTitle:title message:message preferredStyle:UIAlertControllerStyleAlert];
    [view addAction:[UIAlertAction actionWithTitle:action?text(@"取消",@"Cancel"):@"OK" style:UIAlertActionStyleCancel handler:nil]];
    if(action)[view addAction:[UIAlertAction actionWithTitle:label style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){action();}]];
    [owner presentViewController:view animated:YES completion:nil];
}
static void fetch(UIViewController *owner,NSString *path,void (^result)(id)){
    if(owner.presentedViewController)return;
    NSURL *url=[NSURL URLWithString:[Raw stringByAppendingString:path]];
    NSMutableURLRequest *request=[NSMutableURLRequest requestWithURL:url
        cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:8];
    UIAlertController *wait=[UIAlertController alertControllerWithTitle:text(@"正在读取 GitHub…",@"Reading GitHub…")
        message:nil preferredStyle:UIAlertControllerStyleAlert];
    __weak UIViewController *weakOwner=owner;
    NSURLSessionDownloadTask *task=[NSURLSession.sharedSession downloadTaskWithRequest:request
        completionHandler:^(NSURL *location,NSURLResponse *response,NSError *error){
        id value=nil;
        NSNumber *length=nil;
        NSHTTPURLResponse *http=object(response,NSHTTPURLResponse.class);
        if(!error&&http.statusCode==200&&[http.URL.absoluteString isEqual:url.absoluteString]&&
            [location getResourceValue:&length forKey:NSURLFileSizeKey error:NULL]&&length.unsignedIntegerValue<=32768){
            NSData *data=[NSData dataWithContentsOfURL:location];
            if(data)value=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
        }
        dispatch_async(dispatch_get_main_queue(),^{
            UIViewController *strongOwner=weakOwner;
            if(strongOwner&&strongOwner.presentedViewController==wait)
                [wait dismissViewControllerAnimated:YES completion:^{result(value);}];
        });
    }];
    [wait addAction:[UIAlertAction actionWithTitle:text(@"取消",@"Cancel") style:UIAlertActionStyleCancel handler:^(UIAlertAction *a){[task cancel];}]];
    [owner presentViewController:wait animated:YES completion:^{[task resume];}];
}
static NSDictionary *catalog(id value){
    NSDictionary *doc=object(value,NSDictionary.class);
    return [doc[@"format"] isEqual:@1]?doc:nil;
}

void DS2CheckGitHubUpdate(UIViewController *owner){
    fetch(owner,Index,^(id value){
        NSDictionary *release=object(catalog(value)[@"ios"],NSDictionary.class);
        NSString *version=release[@"version"], *tag=release[@"tag"], *asset=release[@"asset"];
        NSString *current=NSBundle.mainBundle.infoDictionary[@"CFBundleShortVersionString"];
        NSString *fallback=text(@"在浏览器登录 GitHub（如需）。下载完整 IPA，再在 LiveContainer 中导入并选择现有 DS2 iOS。",@"Sign in to GitHub in your browser if needed. Download the full IPA, then import it in LiveContainer and select the existing DS2 iOS.");
        if(!matches(tag,@"dev-[0-9]{1,5}")||!matches(version,@"0\\.2\\.[0-9]{1,4}")||
            !matches(asset,[NSString stringWithFormat:@"SomJs-DS2-arm64-iOS-%@-I[0-9]{1,4}-LC\\.ipa",
                              [version stringByReplacingOccurrencesOfString:@"." withString:@"\\."]])){
            respond(owner,text(@"查看 iOS 更新",@"Check iOS releases"),fallback,@"GitHub",^{openGitHub(@"/releases?q=iOS");});
        }else if([version compare:current options:NSNumericSearch]!=NSOrderedDescending){
            respond(owner,text(@"已是最新版本",@"You have the latest version"),nil,nil,nil);
        }else{
            respond(owner,[@"DS2 iOS " stringByAppendingString:version],fallback,
                text(@"打开下载页",@"Open download page"),^{openGitHub([@"/releases/tag/" stringByAppendingString:tag]);});
        }
    });
}

void DS2BrowseGitHubControls(UIViewController *owner,BOOL dv,void (^preview)(id),void (^importFile)(void)){
    fetch(owner,Index,^(id value){
        NSArray *items=object(catalog(value)[@"profiles"],NSArray.class);
        UIAlertController *menu=[UIAlertController alertControllerWithTitle:text(@"社区按键方案",@"Community controls")
            message:nil preferredStyle:UIAlertControllerStyleAlert];
        __weak UIAlertController *weakMenu=menu;
        void (^afterMenu)(void (^)(void))=^(void (^action)(void)){
            UIAlertController *visible=weakMenu;
            if(visible&&owner.presentedViewController==visible)
                [owner dismissViewControllerAnimated:YES completion:action];
            else dispatch_async(dispatch_get_main_queue(),action);
        };
        NSUInteger added=0;
        if(items.count<=40)for(id item in items){
            NSDictionary *entry=object(item,NSDictionary.class);
            NSString *name=object(entry[@"name"],NSString.class), *file=entry[@"file"];
            if(![entry[@"profile"] isEqual:(dv?@"dv":@"somjs")]||!name.length||name.length>100||
                !matches(file,@"[a-z0-9][a-z0-9-]{0,62}\\.json"))continue;
            added++;
            [menu addAction:[UIAlertAction actionWithTitle:name style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){
                // UIKit dismisses the picker after invoking its action handler.
                afterMenu(^{fetch(owner,[@"community-controls/profiles/" stringByAppendingString:file],preview);});
            }]];
        }
        if(!added){
            menu.message=text(@"到 GitHub 下载与当前操作方式相同的 JSON，然后回来导入。私有仓库需要在浏览器登录。",@"Download a JSON for the current control scheme on GitHub, then return and import it. Sign in in your browser for private repositories.");
            [menu addAction:[UIAlertAction actionWithTitle:@"GitHub" style:UIAlertActionStyleDefault
                handler:^(UIAlertAction *a){openGitHub(@"/tree/main/community-controls/profiles");}]];
        }
        [menu addAction:[UIAlertAction actionWithTitle:text(@"导入已下载的 JSON",@"Import downloaded JSON") style:UIAlertActionStyleDefault
            handler:^(UIAlertAction *a){afterMenu(importFile);}]];
        [menu addAction:[UIAlertAction actionWithTitle:text(@"取消",@"Cancel") style:UIAlertActionStyleCancel handler:nil]];
        [owner presentViewController:menu animated:YES completion:nil];
    });
}
