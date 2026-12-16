#import "DS2Preferences.h"
static NSString *const domain=@"DS2.Launcher.34";
static NSDictionary *spec(void) {
    static NSDictionary *doc;
    static dispatch_once_t once;
    dispatch_once(&once,^{
        NSURL *url=[NSBundle.mainBundle URLForResource:@"ds2-settings" withExtension:@"json"];
        NSData *data=url?[NSData dataWithContentsOfURL:url]:nil;
        if(data)doc=[NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
    });
    return doc;
}
static NSMutableDictionary *preferences(BOOL reset) {
    NSMutableDictionary *out=[NSMutableDictionary dictionary];
    NSDictionary *saved=reset?nil:[NSUserDefaults.standardUserDefaults dictionaryForKey:domain];
    for(NSDictionary *f in spec()[@"items"]){
        NSString *k=f[@"id"]; id v=saved[k];
        out[k]=v&&[f[@"values"] containsObject:v]?v:f[@"default"];
    }
    return out;
}
static NSString *display(NSDictionary *f,NSDictionary *state){
    NSUInteger ix=[f[@"values"] indexOfObject:state[f[@"id"]]];
    return f[@"labels"][ix];
}
NSString *DS2Summary(void){
    NSDictionary *s=preferences(NO);
    NSMutableArray *a=[NSMutableArray array];
    for(NSDictionary *f in spec()[@"items"])if([f[@"quick"] boolValue])[a addObject:display(f,s)];
    return [a componentsJoinedByString:@"  ·  "];
}
BOOL DS2Prepare(DS2Packs *p){
    NSArray *items=spec()[@"items"];if(items.count!=R34_N)return NO;
    NSDictionary *s=preferences(NO);int v[R34_N];int n=0;
    for(NSDictionary *f in items)v[n++]=[s[f[@"id"]] intValue];
    if(!r34_apply(v,n))return NO;
    p->skip=v[R34_skip]; p->history=v[R34_history]; p->invert=v[R34_abxy]; p->anisotropy=v[R34_af];
    return YES;
}
static UIColor *aqua(void){return [UIColor colorWithRed:.39 green:.88 blue:.91 alpha:1];}
static UIColor *navy(void){return [UIColor colorWithRed:.032 green:.071 blue:.099 alpha:1];}
static UIColor *slate(void){return [UIColor colorWithRed:.068 green:.127 blue:.164 alpha:1];}
@interface DS2Settings : UITableViewController
@property(nonatomic) NSInteger page;
@property(nonatomic,strong) NSMutableDictionary *state;
@property(nonatomic,strong) NSArray *rows,*headers;
@property(nonatomic,copy) void (^close)(void);
@end
@implementation DS2Settings
-(void)viewDidLoad{
    [super viewDidLoad];
    self.title=@[@"游戏设置",@"Marker Patch",@"关于",@"全部设置项"][self.page];
    self.tableView.backgroundColor=navy();self.tableView.tintColor=aqua();
    self.tableView.rowHeight=UITableViewAutomaticDimension;self.tableView.estimatedRowHeight=60;
    self.tableView.separatorColor=[UIColor colorWithWhite:1 alpha:.1];
    self.tableView.cellLayoutMarginsFollowReadableWidth=YES;
    self.navigationController.navigationBar.tintColor=aqua();
    if(self.page!=3)self.navigationItem.leftBarButtonItem=[[UIBarButtonItem alloc] initWithTitle:self.page==2?@"关闭":@"取消" style:UIBarButtonItemStylePlain target:self action:@selector(cancel)];
    if(self.page!=2)self.navigationItem.rightBarButtonItem=[[UIBarButtonItem alloc] initWithTitle:@"保存" style:UIBarButtonItemStyleDone target:self action:@selector(done)];
    NSMutableArray *rows=[NSMutableArray array],*titles=[NSMutableArray array];
    NSDictionary *doc=spec();
    if(self.page==1 || self.page==2){
        NSArray *lines=self.page==1?@[doc[@"patch"],doc[@"intro"],doc[@"ios"]]:@[doc[@"intro"],doc[@"ios"],doc[@"patch"]];
        [rows addObject:lines];[titles addObject:self.page==1?@"集成与依赖":@"DS2 LC   /   0.2.14 · I2"];
    }
    if(self.page==2){
        [rows addObject:doc[@"parts"]];[titles addObject:@"软件依赖与致谢"];
        [rows addObject:@[@"许可文本"]];[titles addObject:@""];
    }else if(self.page==0){
        NSMutableArray *a=[NSMutableArray array];
        for(NSDictionary *f in doc[@"items"])if([f[@"quick"] boolValue])[a addObject:f];
        [rows addObject:a];[titles addObject:@"常用设置"];
        [rows addObject:@[@"全部设置项"]];[titles addObject:@""];
    }else{
        for(NSString *key in doc[@"groups"]){
            NSMutableArray *a=[NSMutableArray array];
            for(NSDictionary *f in doc[@"items"])if([key isEqual:f[@"section"]]&&(self.page==3||[f[@"marker"] boolValue]))[a addObject:f];
            if(a.count){[rows addObject:a];[titles addObject:key];}
        }
        [rows addObject:@[self.page==1?@"恢复补丁默认值":@"恢复全部默认值"]];[titles addObject:@""];
    }
    _rows=rows;_headers=titles;
}
-(void)viewWillAppear:(BOOL)a{[super viewWillAppear:a];[self.tableView reloadData];}
-(void)cancel{[self dismissViewControllerAnimated:YES completion:nil];}
-(void)done{
    [NSUserDefaults.standardUserDefaults setObject:_state.copy forKey:domain];
    [self dismissViewControllerAnimated:YES completion:_close];
}
-(NSInteger)numberOfSectionsInTableView:(UITableView*)t{return _rows.count;}
-(NSInteger)tableView:(UITableView*)t numberOfRowsInSection:(NSInteger)i{return [_rows[i] count];}
-(NSString*)tableView:(UITableView*)t titleForHeaderInSection:(NSInteger)i{return _headers[i];}
-(NSString*)tableView:(UITableView*)t titleForFooterInSection:(NSInteger)i{
    if((_page==0 && i==1)||(_page!=0&&_page!=2&&i==0))return @"保存后在下次启动游戏时应用。游戏内设置不会保存到启动器。";
    return nil;
}
-(CGFloat)tableView:(UITableView *)t heightForHeaderInSection:(NSInteger)i{
    return _page==0?(i==0?29:9):UITableViewAutomaticDimension;
}
-(CGFloat)tableView:(UITableView *)t heightForFooterInSection:(NSInteger)i{
    return (_page==0 && !i) ? .01 : UITableViewAutomaticDimension;
}
-(void)viewDidLayoutSubviews{
    [super viewDidLayoutSubviews];
    if(_page!=1&&_page!=2)return;
    CGFloat h=MIN(102,self.view.bounds.size.height*.23);
    if(fabs(self.tableView.tableHeaderView.frame.size.height-h)<.5)return;
    UIView *wrap=[[UIView alloc] initWithFrame:CGRectMake(0,0,self.view.bounds.size.width,h)];
    UIImage *img=[UIImage imageWithContentsOfFile:[NSBundle.mainBundle pathForResource:@"MarkerPatch_Logo" ofType:@"png"]];
    UIImageView *logo=[[UIImageView alloc] initWithImage:img];logo.frame=CGRectInset(wrap.bounds,20,2);
    logo.contentMode=UIViewContentModeScaleAspectFit;logo.autoresizingMask=UIViewAutoresizingFlexibleWidth;
    logo.isAccessibilityElement=YES;logo.accessibilityLabel=@"Marker Patch";
    [wrap addSubview:logo];self.tableView.tableHeaderView=wrap;
}
-(UITableViewCell*)tableView:(UITableView*)t cellForRowAtIndexPath:(NSIndexPath*)path{
    UITableViewCell *cell=[[UITableViewCell alloc] initWithStyle:UITableViewCellStyleSubtitle reuseIdentifier:nil];
    cell.backgroundColor=slate();cell.textLabel.numberOfLines=0;cell.detailTextLabel.numberOfLines=0;
    cell.textLabel.textColor=UIColor.whiteColor;cell.detailTextLabel.textColor=[UIColor colorWithRed:.66 green:.77 blue:.82 alpha:1];
    cell.detailTextLabel.font=[UIFont systemFontOfSize:13];cell.selectionStyle=UITableViewCellSelectionStyleDefault;
    id f=_rows[path.section][path.row];
    if([f isKindOfClass:NSString.class]){
        BOOL action=path.section==_rows.count-1;
        cell.textLabel.text=f;cell.textLabel.font=[UIFont systemFontOfSize:action?16:14 weight:action?UIFontWeightSemibold:UIFontWeightRegular];
        cell.textLabel.textColor=action?aqua():[UIColor colorWithWhite:.85 alpha:1];
        if(action)cell.accessoryType=UITableViewCellAccessoryDisclosureIndicator;
        else cell.selectionStyle=UITableViewCellSelectionStyleNone;
        return cell;
    }
    cell.textLabel.text=f[@"title"];cell.detailTextLabel.text=_page==0?nil:f[@"note"];
    cell.accessibilityIdentifier=[@"r34." stringByAppendingString:f[@"id"]];
    cell.textLabel.font=[UIFont systemFontOfSize:16 weight:UIFontWeightMedium];
    if([f[@"labels"] isEqual:@[@"关",@"开"]]){
        UISwitch *sw=[UISwitch new];sw.on=[_state[f[@"id"]] boolValue];sw.accessibilityLabel=f[@"title"];
        sw.onTintColor=[UIColor colorWithRed:.06 green:.55 blue:.59 alpha:1];
        sw.accessibilityIdentifier=f[@"id"];
        [sw addTarget:self action:@selector(flip:) forControlEvents:UIControlEventValueChanged];cell.accessoryView=sw;
    }else{
        UILabel *val=[UILabel new];val.text=[display(f,_state) stringByAppendingString:@"  ›"];val.textColor=aqua();
        val.font=[UIFont systemFontOfSize:15 weight:UIFontWeightSemibold];[val sizeToFit];cell.accessoryView=val;
    }
    return cell;
}
-(CGFloat)tableView:(UITableView*)t heightForRowAtIndexPath:(NSIndexPath*)path{
    id f=_rows[path.section][path.row];
    if(_page==0)return 44;
    if([f isKindOfClass:NSString.class])return path.section==_rows.count-1?52:UITableViewAutomaticDimension;
    if(![f[@"note"] length])return 52;
    CGFloat w=MAX(105,MIN(520,t.bounds.size.width-220));
    CGFloat h=[f[@"note"] boundingRectWithSize:CGSizeMake(w,CGFLOAT_MAX) options:NSStringDrawingUsesLineFragmentOrigin attributes:@{NSFontAttributeName:[UIFont systemFontOfSize:13]} context:nil].size.height;
    return 50+ceil(h);
}
-(void)flip:(UISwitch*)sw{_state[sw.accessibilityIdentifier]=@(sw.on);}
-(void)tableView:(UITableView*)t didSelectRowAtIndexPath:(NSIndexPath*)p{
    [t deselectRowAtIndexPath:p animated:YES];id f=_rows[p.section][p.row];
    if([f isKindOfClass:NSString.class]){
        if(p.section!=_rows.count-1)return;
        if(_page==0){
            DS2Settings *all=[[DS2Settings alloc] initWithStyle:UITableViewStyleInsetGrouped];
            all.state=_state;all.page=3;all.close=_close;[self.navigationController pushViewController:all animated:YES];
        }else if(_page==2){
            UIViewController *vc=[UIViewController new];vc.title=@"许可文本";
            UITextView *text=[UITextView new];text.backgroundColor=navy();text.textColor=UIColor.whiteColor;
            text.textContainerInset=UIEdgeInsetsMake(14,20,22,20);text.editable=NO;text.font=[UIFont systemFontOfSize:13];
            text.text=[NSString stringWithContentsOfFile:[NSBundle.mainBundle pathForResource:@"Notices" ofType:@"txt"] encoding:NSUTF8StringEncoding error:NULL];
            vc.view=text;[self.navigationController pushViewController:vc animated:YES];
        }else{
            for(NSDictionary *it in spec()[@"items"])if(_page==3||[it[@"marker"] boolValue])_state[it[@"id"]]=it[@"default"];
            [t reloadData];
        }
        return;
    }
    UITableViewCell *cell=[t cellForRowAtIndexPath:p];
    if([cell.accessoryView isKindOfClass:UISwitch.class]){
        UISwitch *sw=(UISwitch*)cell.accessoryView;[sw setOn:!sw.on animated:YES];[self flip:sw];return;
    }
    UIAlertController *sheet=[UIAlertController alertControllerWithTitle:f[@"title"] message:f[@"note"] preferredStyle:UIAlertControllerStyleActionSheet];
    for(NSUInteger k=0;k<[f[@"values"] count];k++){
        NSNumber *v=f[@"values"][k];NSString *name=f[@"labels"][k];
        if([_state[f[@"id"]] isEqual:v])name=[@"✓  " stringByAppendingString:name];
        [sheet addAction:[UIAlertAction actionWithTitle:name style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){
            self.state[f[@"id"]]=v;[t reloadRowsAtIndexPaths:@[p] withRowAnimation:UITableViewRowAnimationNone];
        }]];
    }
    [sheet addAction:[UIAlertAction actionWithTitle:@"取消" style:UIAlertActionStyleCancel handler:nil]];
    sheet.popoverPresentationController.sourceView=cell;sheet.popoverPresentationController.sourceRect=cell.bounds;
    [self presentViewController:sheet animated:YES completion:nil];
}
@end
void DS2OpenPreferences(UIViewController *owner,NSInteger page,void (^close)(void)){
    if(owner.presentedViewController||[spec()[@"items"] count]!=R34_N)return;
    DS2Settings *vc=[[DS2Settings alloc] initWithStyle:UITableViewStyleInsetGrouped];
    vc.page=page;vc.state=preferences(NO);vc.close=close;
    UINavigationController *nav=[[UINavigationController alloc] initWithRootViewController:vc];
    nav.modalPresentationStyle=UIModalPresentationFullScreen;
    nav.overrideUserInterfaceStyle=UIUserInterfaceStyleDark;
    [owner presentViewController:nav animated:YES completion:nil];
}