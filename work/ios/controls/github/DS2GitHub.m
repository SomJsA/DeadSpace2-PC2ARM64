#import "DS2GitHub.h"
#import "DS2UILanguage.h"

static NSString *const Project=@"https://github.com/SomJsA/DeadSpace2-PC2ARM64";
static NSString *const Raw=@"https://raw.githubusercontent.com/SomJsA/DeadSpace2-PC2ARM64/main/";
static NSString *const Index=@"community-controls/index.json";
static NSString *const ReleaseAPI=@"https://api.github.com/repos/SomJsA/DeadSpace2-PC2ARM64/releases/latest";
static NSString *const UpdateSkipPrefix=@"DS2.update.skip.";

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
static long long revision(NSString *version){
    NSArray<NSString *> *parts=[version componentsSeparatedByString:@"."];
    long long value=0;
    for(NSUInteger i=0;i<3;i++)value=value*10000+(i<parts.count?parts[i].intValue:0);
    return value;
}

static NSDictionary *normalizeRelease(id value){
    NSDictionary *doc=object(value,NSDictionary.class);
    if(!doc)return nil;
    NSDictionary *legacy=object(catalog(value)[@"ios"],NSDictionary.class);
    if(legacy){
        NSString *version=object(legacy[@"version"],NSString.class);
        NSString *tag=object(legacy[@"tag"],NSString.class);
        NSString *asset=object(legacy[@"asset"],NSString.class);
        if(!version.length&&tag.length&&[tag hasPrefix:@"R"])version=[tag substringFromIndex:1];
        NSString *url=tag.length?[Project stringByAppendingFormat:@"/releases/tag/%@",tag]:[Project stringByAppendingString:@"/releases"];
        return @{@"version":version?:@"",@"tag":tag?:@"",@"asset":asset?:@"",@"url":url,@"body":@""};
    }
    NSString *tag=object(doc[@"tag_name"],NSString.class);
    NSString *version=object(doc[@"version"],NSString.class);
    NSString *assetName=@"";
    NSArray *assets=object(doc[@"assets"],NSArray.class);
    NSString *suffix=tag.length?[NSString stringWithFormat:@"-%@-LC.ipa",tag]:@"";
    for(id item in assets){
        NSString *name=object(object(item,NSDictionary.class)[@"name"],NSString.class);
        NSString *prefix=@"SomJs-DS2-arm64-iOS-";
        if(name.length&&suffix.length&&[name hasPrefix:prefix]&&[name hasSuffix:suffix]){
            NSString *candidate=[name substringWithRange:NSMakeRange(prefix.length,name.length-prefix.length-suffix.length)];
            if(matches(candidate,@"[0-9]{1,4}\\.[0-9]{1,4}(\\.[0-9]{1,4})?")){version=candidate;assetName=name;break;}
        }
    }
    NSString *url=object(doc[@"html_url"],NSString.class);
    NSString *body=object(doc[@"body"],NSString.class);
    NSString *name=object(doc[@"name"],NSString.class);
    if(!version.length&&body.length){
        NSRegularExpression *rx=[NSRegularExpression regularExpressionWithPattern:@"0\\.85(?:\\.[0-9]{1,4})?" options:0 error:NULL];
        NSTextCheckingResult *m=[rx firstMatchInString:body options:0 range:NSMakeRange(0,body.length)];
        if(m)version=[body substringWithRange:[m range]];
    }
    if(!version.length&&tag.length&&[tag hasPrefix:@"R"]){
        NSArray *parts=[[tag substringFromIndex:1] componentsSeparatedByString:@"."];
        if(parts.count==3&&[parts[0] intValue]==0&&[parts[1] intValue]==9)
            version=[NSString stringWithFormat:@"0.85.%@",parts[2]];
    }
    if(!tag.length||!version.length)return nil;
    return @{@"version":version?:@"",@"tag":tag?:@"",@"asset":assetName?:@"",@"url":url.length?url:[Project stringByAppendingFormat:@"/releases/tag/%@",tag],@"body":body.length?body:(name?:@"")};
}
static void fetchJSON(NSURL *url,void (^result)(id)){
    NSMutableURLRequest *request=[NSMutableURLRequest requestWithURL:url cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:8];
    [request setValue:@"application/vnd.github+json" forHTTPHeaderField:@"Accept"];
    [request setValue:@"DeadSpace2Port-iOS" forHTTPHeaderField:@"User-Agent"];
    NSURLSessionDataTask *task=[NSURLSession.sharedSession dataTaskWithRequest:request completionHandler:^(NSData *data,NSURLResponse *response,NSError *error){
        id value=nil; NSHTTPURLResponse *http=object(response,NSHTTPURLResponse.class);
        if(!error&&http.statusCode==200&&data.length<=262144)value=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
        dispatch_async(dispatch_get_main_queue(),^{result(value);});
    }];
    [task resume];
}
static void fetchLatestRelease(void (^result)(NSDictionary *)){
    NSURL *api=[NSURL URLWithString:ReleaseAPI];
    fetchJSON(api,^(id value){
        NSDictionary *release=normalizeRelease(value);
        if(release){result(release);return;}
        NSURL *legacy=[NSURL URLWithString:[Raw stringByAppendingString:Index]];
        fetchJSON(legacy,^(id fallback){result(normalizeRelease(fallback));});
    });
}
static NSString *releaseSkipKey(NSDictionary *release){
    return [UpdateSkipPrefix stringByAppendingFormat:@"%@|%@",release[@"tag"],release[@"version"]];
}
static BOOL validRelease(NSDictionary *release){
    NSString *version=release[@"version"],*tag=release[@"tag"];
    return matches(version,@"[0-9]{1,4}\\.[0-9]{1,4}(\\.[0-9]{1,4})?")&&
        (matches(tag,@"R[0-9]{1,4}(\\.[0-9]{1,4}){0,2}")||matches(tag,@"v[0-9]{1,4}(\\.[0-9]{1,4}){0,2}"));
}
static void showRelease(UIViewController *owner,NSDictionary *release,BOOL manual){
    NSString *current=NSBundle.mainBundle.infoDictionary[@"CFBundleShortVersionString"];
    if(!validRelease(release)||!matches(current,@"[0-9]{1,4}\\.[0-9]{1,4}(\\.[0-9]{1,4})?")){
        if(manual)respond(owner,text(@"查看 iOS 更新",@"Check iOS releases"),text(@"暂时无法读取 GitHub Release。",@"GitHub Release could not be read."),@"GitHub",^{openGitHub(@"/releases");});
        return;
    }
    NSString *version=release[@"version"],*tag=release[@"tag"];
    NSString *body=release[@"body"]?:@"";
    if(body.length>1200)body=[[body substringToIndex:1200]stringByAppendingString:@"…"];
    NSString *url=release[@"url"]?:[Project stringByAppendingString:@"/releases"];
    if(revision(version)<=revision(current)){
        if(manual)respond(owner,text(@"已是最新版本",@"You have the latest version"),url,@"GitHub",^{[[UIApplication sharedApplication]openURL:[NSURL URLWithString:url] options:@{} completionHandler:nil];});
        return;
    }
    if(!manual&&[NSUserDefaults.standardUserDefaults boolForKey:releaseSkipKey(release)])return;
    NSString *message=[NSString stringWithFormat:@"%@\\n\\n%@\\n%@",body.length?body:text(@"有新的 iOS 版本。",@"A new iOS version is available."),tag,url];
    UIAlertController *view=[UIAlertController alertControllerWithTitle:[@"DeadSpace2Port " stringByAppendingString:version] message:message preferredStyle:UIAlertControllerStyleAlert];
    [view addAction:[UIAlertAction actionWithTitle:text(@"稍后",@"Later") style:UIAlertActionStyleCancel handler:nil]];
    [view addAction:[UIAlertAction actionWithTitle:text(@"本版本不再提示",@"Don't remind me for this version") style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){[NSUserDefaults.standardUserDefaults setBool:YES forKey:releaseSkipKey(release)];}]];
    [view addAction:[UIAlertAction actionWithTitle:text(@"打开 Release",@"Open Release") style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){[[UIApplication sharedApplication]openURL:[NSURL URLWithString:url] options:@{} completionHandler:nil];}]];
    if(!owner.presentedViewController)[owner presentViewController:view animated:YES completion:nil];
}
void DS2CheckGitHubUpdate(UIViewController *owner){
    fetchLatestRelease(^(NSDictionary *release){showRelease(owner,release,YES);});
}
void DS2AutoCheckGitHubUpdate(UIViewController *owner){
    static BOOL running=NO;
    if(running||owner.presentedViewController)return;
    NSDate *last=[NSUserDefaults.standardUserDefaults objectForKey:@"DS2.update.lastCheck"];
    if(last&&-[last timeIntervalSinceNow]<86400)return;
    [NSUserDefaults.standardUserDefaults setObject:[NSDate date] forKey:@"DS2.update.lastCheck"];
    running=YES;
    fetchLatestRelease(^(NSDictionary *release){running=NO;if(release)showRelease(owner,release,NO);});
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
