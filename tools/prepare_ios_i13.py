"""Stage iOS I13 compact controls and the verified GLES zero-mask fallback."""
from pathlib import Path
import hashlib
import json
import zipfile

from patch_ds2_clflush import replace_once as replace
from prepare_ios_mrt_ab import patch as patch_mrt

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch"
FILES = ("Info.plist", "ios_main.m", "build_ipa.py", "DS2Preferences.m", "DS2TouchProfile.m",
         "DS2CompactPad.m", "ds2-help.zh.txt", "ds2-help.en.txt", "host/d3d9_gl.c")


def changes(source, edits):
    for old, new in edits:
        source = replace(source, old, new)
    return source


def profile(source):
    return changes(source, [
        ('@"swipes",@"autoDisarm",@"interactionDisarm",@"kinesisDisarm"];',
         '@"swipes",@"autoDisarm",@"interactionDisarm",@"kinesisDisarm",'
         '@"recenterButton",@"gravityButton",@"flightVertical"];'),
        ('@"rigLocator":@NO', '@"rigLocator":(dv?@YES:@NO)'),
        ('             dv?@"project":@"somThrow":',
         '             @"standbyReload":@0,@"recenterButton":@YES,@"gravityButton":@YES,@"flightVertical":@NO,\n'
         '             dv?@"project":@"somThrow":'),
        ('    result[@"buttons"]=validated;',
         '    id standby=input[@"standbyReload"];\n'
         '    if(standby&&!integer(standby,0,2))return nil;\n'
         '    result[@"standbyReload"]=standby?:([validated[@"ammo"][@"hidden"] boolValue]?@2:@0);\n'
         '    result[@"buttons"]=validated;'),
        ('T(@"暂停",@"Pause"),T(@"出拳",@"Melee"),T(@"起飞／降落",@"Take off / Land")];',
         'T(@"暂停",@"Pause"),T(@"出拳",@"Melee"),T(@"起飞／降落",@"Take off / Land"),\n'
         '        T(@"回正",@"Recenter"),T(@"着地",@"Land")];'),
        ('static NSArray<NSString *> *buttonNames(void){',
         '''static NSString *standbyReloadLabel(NSInteger mode){
    return @[T(@"显示",@"Visible"),T(@"隐藏（仍可点）",@"Invisible (still tappable)"),
             T(@"关闭",@"Disabled")][mode>=0&&mode<=2?mode:0];
}
static NSArray<NSString *> *buttonNames(void){'''),
        ('section==2?switches().count+2:', 'section==2?switches().count+3:'),
        ('T(@"RIG 长按指路",@"RIG hold for locator")', 'T(@"RIG 原地长按指路",@"Stationary RIG hold for Locator")'),
        ('''            T(@"交互后退瞄",@"Lower aim on interact"),T(@"念力收取后退瞄",@"Lower aim after pickup"),
            T(@"持物轻点投射",@"Tap to throw a held object"),T(@"连发延时",@"Hold-to-fire delay")][i];
        NSString *key=i<switches().count?switches()[i]:i==switches().count?(_dv?@"project":@"somThrow"):@"holdMs";
        cell.detailTextLabel.text=[key isEqual:@"holdMs"]?[NSString stringWithFormat:@"%@ ms",_profile[key]]:
             ([_profile[key] boolValue]?T(@"开",@"On"):T(@"关",@"Off"));''',
         '''            T(@"交互后退瞄",@"Lower aim on interact"),T(@"念力收取后退瞄",@"Lower aim after pickup"),
            T(@"独立回正键",@"Separate Recenter button"),T(@"独立起飞／降落键",@"Separate Take off / Land button"),
            T(@"飞行上下滑回正／着地",@"Flight vertical swipes recenter / land"),
            T(@"持物轻点投射",@"Tap to throw a held object"),T(@"连发延时",@"Hold-to-fire delay"),
            T(@"待机换弹",@"Standby reload")][i];
        cell.textLabel.numberOfLines=0;
        if(i==switches().count+2){
            cell.detailTextLabel.text=standbyReloadLabel([_profile[@"standbyReload"] integerValue]);
        }else{
            NSString *key=i<switches().count?switches()[i]:i==switches().count?(_dv?@"project":@"somThrow"):@"holdMs";
            cell.detailTextLabel.text=[key isEqual:@"holdMs"]?[NSString stringWithFormat:@"%@ ms",_profile[key]]:
                ([_profile[key] boolValue]?T(@"开",@"On"):T(@"关",@"Off"));
        }'''),
        ('''        if(i==switches().count+1){
            NSArray *choices=@[@100,@140,@180,@215,@260,@320];''',
         '''        if(i==switches().count+2){
            UIAlertController *options=[UIAlertController alertControllerWithTitle:T(@"待机换弹",@"Standby reload")
                message:nil preferredStyle:UIAlertControllerStyleActionSheet];
            for(NSInteger mode=0;mode<3;mode++){
                NSString *name=standbyReloadLabel(mode);
                if([_profile[@"standbyReload"] integerValue]==mode)name=[@"✓ " stringByAppendingString:name];
                [options addAction:[UIAlertAction actionWithTitle:name style:UIAlertActionStyleDefault handler:^(UIAlertAction *a){
                    self.profile[@"standbyReload"]=@(mode);
                    [table reloadData];
                }]];
            }
            [options addAction:[UIAlertAction actionWithTitle:T(@"取消",@"Cancel") style:UIAlertActionStyleCancel handler:nil]];
            UITableViewCell *cell=[table cellForRowAtIndexPath:path];
            options.popoverPresentationController.sourceView=cell;
            options.popoverPresentationController.sourceRect=cell.bounds;
            [self presentViewController:options animated:YES completion:nil];
            return;
        }
        if(i==switches().count+1){
            NSArray *choices=@[@100,@140,@180,@215,@260,@320];''')
    ])


def pad(source):
    return changes(source, [
        ('TouchPanelPacks, TouchPanelSafe, TouchReload, TouchStasisKey',
         'TouchPanelPacks, TouchPanelSafe, TouchReload, TouchStasisKey, TouchStandbyAmmo'),
        ('@property(nonatomic) int direction,slot,button,token,context;', '@property(nonatomic) int direction,slot,button,token,context,shopTop,shopCount;'),
        ('@property(nonatomic) BOOL moved,aimed,expanded,linked;', '@property(nonatomic) BOOL moved,aimed,linked,pointPending;'),
        ('f.linked=_state[3]!=0;f.expanded=_expanded;f.token=', 'f.linked=_state[3]!=0;f.token='),
        ('CFTimeInterval _lastLook,_castEnds;', 'CFTimeInterval _lastLook,_castEnds,_meleeUntil;'),
        ('    int _focusGoal,_focusPage,_focusTab,_focusTop,_focusTicket,_buyItem,_buyTicket,_buyTop;',
         '''    int _focusGoal,_focusPage,_focusTab,_focusTop,_focusTicket,_focusCount;
    int _buyItem,_buyTicket,_buyTop,_buyCount,_meleeAction;
    CGPoint _buyPoint;
    CFTimeInterval _buyBlocked;'''),
        ('static int weaponClass', '''enum { DS2StandbyVisible=0, DS2StandbyInvisible=1, DS2StandbyDisabled=2 };

static int weaponClass'''),
        ('    _recenter=_pendingAction=0;_fireUntil=_zeroUntil=_aimUntil=_routeUntil=_routeNext=_castEnds=_lastLook=0;',
         '''    _recenter=_pendingAction=_meleeAction=0;
    _fireUntil=_zeroUntil=_aimUntil=_routeUntil=_routeNext=_castEnds=_lastLook=_meleeUntil=_buyBlocked=0;'''),
        ('    [self updateFocus:now];\n    [self publishCompact:now];',
         '    [self updateMelee:now];\n    [self updateFocus:now];\n    [self publishCompact:now];'),
        ('        case TouchAmmo:key=@"ammo";break;', '        case TouchStandbyAmmo:case TouchAmmo:key=@"ammo";break;'),
        ('    if([adjust[@"hidden"] boolValue]||_targetCount>=sizeof(_targets)/sizeof(_targets[0])||_unit<1)return;',
         '''    BOOL standby=control==TouchStandbyAmmo;
    if((!standby&&[adjust[@"hidden"] boolValue])||_targetCount>=sizeof(_targets)/sizeof(_targets[0])||_unit<1)return;'''),
        ('    _targets[_targetCount++]=(TouchTarget){control,rect,mask,hit};\n    CGContextRef context=',
         '''    _targets[_targetCount++]=(TouchTarget){control,rect,mask,hit};
    if(control==TouchNone){
        NSNumber *parentAlpha=_profile[@"buttons"][@"use"][@"alpha"];
        if(parentAlpha)opacity=parentAlpha.doubleValue*.01;
    }
    if(opacity<=0||(standby&&[_profile[@"standbyReload"] integerValue]==DS2StandbyInvisible))return;
    CGContextRef context=''' ),
        ('-(void)paintMenu{', '''-(int)interactionAction:(int)index{
    if(_floating)switch(index){
        case 1:return [_profile[@"flightVertical"] boolValue]?12:10;
        case 2:return [_profile[@"flightVertical"] boolValue]?13:3;
        case 3:return 6;
        case 4:return 5;
    }
    return [_profile[@"actions"][index] intValue];
}
-(void)paintGravityButtons{
    if((_expanded||_floating)&&[_profile[@"gravityButton"] boolValue])
        [self button:TouchTakeoff text:label(@"起飞／降落",@"Take off / Land") x:.61 y:.92 w:2.15];
    if(_floating&&[_profile[@"recenterButton"] boolValue])
        [self button:TouchRecenter text:label(@"回正",@"Recenter") x:.43 y:.92 w:1.55];
}
-(void)paintMenu{'''),
        ('''        [self button:TouchTakeoff text:label(@"起飞 / 降落",@"Take off / Land") x:.61 y:.92 w:2.15];
        if(_floating)[self button:TouchRecenter text:label(@"回正",@"Recenter") x:.43 y:.92 w:1.55];''',
         '        [self paintGravityButtons];'),
        ('''    if(_floating){
        [self button:TouchTakeoff text:label(@"降落",@"Land") x:.58 y:.92 w:1.46];
        [self button:TouchRecenter text:label(@"回正",@"Recenter") x:.43 y:.92 w:1.46];
    }''','    [self paintGravityButtons];'),
        ('''    if(_state[16]>=1&&_state[16]<=4&&!_state[3]&&(_aim||(!_floating&&!_state[2]))){
        NSString *ammo=[NSString stringWithFormat:@"%@ %d",label(@"换弹",@"Reload"),_state[9+2*(_state[16]-1)]];
        [self button:TouchAmmo text:ammo x:.46 y:.73 w:1.42];
    }''','''    if(_state[16]>=1&&_state[16]<=4&&!_state[3]){
        BOOL standby=!_aim&&!_floating&&!_state[2]&&[_profile[@"standbyReload"] integerValue]!=DS2StandbyDisabled;
        if(_aim||standby){
            NSString *ammo=[NSString stringWithFormat:@"%@ %d",label(@"换弹",@"Reload"),_state[9+2*(_state[16]-1)]];
            [self button:(_aim?TouchAmmo:TouchStandbyAmmo) text:ammo x:.46 y:.73 w:1.42];
        }
    }'''),
        ('''            CGFloat x=(f.start.x-CGRectGetMinX(_safe))/w,y=(f.start.y-CGRectGetMinY(_safe))/h;
            CGFloat dx=1.23*_unit/w,dy=1.01*_unit/h;
            NSArray *map=_profile[@"actions"];
            for(int i=1;i<=(_floating?2:4);i++){
                NSString *title=_floating?(i==1?label(@"回正",@"Recenter"):label(@"着地",@"Land")):DS2TouchActionName([map[i] integerValue]);
                if(f.direction==i)title=[@"› " stringByAppendingString:title];
                [self button:TouchNone text:title x:x+(i==3?-dx:i==4?dx:0) y:y+(i==1?-dy:i==2?dy:0) w:1.24];
            }''',
         '''            CGPoint center=f.start;
            for(NSUInteger i=0;i<_targetCount;i++)if(_targets[i].control==TouchUse){
                center=CGPointMake(CGRectGetMidX(_targets[i].rect),CGRectGetMidY(_targets[i].rect));break;
            }
            CGFloat x=(center.x-CGRectGetMinX(_safe))/w,y=(center.y-CGRectGetMinY(_safe))/h;
            CGFloat dx=1.32*_unit/w,dy=1.01*_unit/h;
            // Keep all four arms inside the safe area, even with a custom right-edge anchor.
            x=bound(x,dx+.7*_unit/w,1-dx-.7*_unit/w);
            y=bound(y,dy+.48*_unit/h,1-dy-.48*_unit/h);
            for(int i=1;i<=4;i++){
                NSString *title=DS2TouchActionName([self interactionAction:i]);
                if(f.direction==i)title=[@"› " stringByAppendingString:title];
                [self button:TouchNone text:title x:x+(i==3?-dx:i==4?dx:0) y:y+(i==1?-dy:i==2?dy:0) w:1.24];
            }
            [self button:TouchNone text:f.moved?label(@"取消",@"Cancel"):DS2TouchActionName([self interactionAction:5])
                         x:x y:y w:1.34];
'''),
        ('-(void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{',
         '''-(void)cancelPointSelection{
    if(_focusGoal)som_focus(NULL,0,0);
    _buyItem=_focusGoal=0;_takeConfirm=NO;
    for(unsigned i=0;i<4;i++)_buttonUntil[i]=0;
}
-(BOOL)repeatsShopItem:(int)goal top:(int)top at:(CFTimeInterval)now point:(CGPoint)p{
    return goal>0&&goal==_buyItem&&ds2_touch_page(_state)==DS2ShopPage&&_state[33]==0&&now>=_buyBlocked&&
        now>=_buyTime&&now-_buyTime<=.4&&_state[20]==_buyTicket&&top==_buyTop&&_state[40]==_buyCount&&
        hypot(p.x-_buyPoint.x,p.y-_buyPoint.y)<.70*_unit;
}
-(void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{'''),
        ('        f.context=_pane;',
         '''        f.context=_pane;
        if(_pane>=2){
            f.shopTop=_state[34];f.shopCount=_state[40];f.pointPending=_focusGoal!=0;
            int item=key.control==TouchPanel?ds2_touch_station_hit(_state,p.x,p.y,self.bounds.size.width,self.bounds.size.height):0;
            if(![self repeatsShopItem:item top:f.shopTop at:f.pressed point:p])[self cancelPointSelection];
        }'''),
        ('    if(hypot(x,y)>_unit*(f.control==TouchLook?.035:.18))f.moved=YES;',
         '''    if(hypot(x,y)>_unit*(f.control==TouchLook?.035:f.control==TouchRig?.24:.18))f.moved=YES;
    if(f.control==TouchPanel&&f.moved&&!previous)[self cancelPointSelection];'''),
        ('f.control==TouchOut||f.control==TouchAmmo||f.control==TouchHeal', 'f.control==TouchOut||f.control==TouchAmmo||f.control==TouchStandbyAmmo||f.control==TouchHeal'),
        ('        if(f.control==TouchMove)_move=(DS2Motion){0};\n        [_contacts removeObjectForKey:t];',
         '        if(f.control==TouchMove)_move=(DS2Motion){0};\n        if(f.control==TouchPanel)[self cancelPointSelection];\n        [_contacts removeObjectForKey:t];'),
        ('    _actUntil=now+.52;_aim=NO;_pendingAction=0;', '    _actUntil=now+.52;_aim=NO;_pendingAction=_meleeAction=0;'),
        ('    _aim=_expanded=NO;_pendingAction=0;_move=(DS2Motion){0};', '    _aim=_expanded=NO;_pendingAction=_meleeAction=0;_move=(DS2Motion){0};'),
        ('-(void)finish:(DS2GestureContact *)f at:(CFTimeInterval)now{',
         '''-(void)updateMelee:(CFTimeInterval)now{
    if(!_meleeAction)return;
    if(_pane!=0||_aim||_state[3]||now>_meleeUntil){_meleeAction=0;return;}
    if(_state[2])return;
    if(_meleeAction==3)[self pulse:DS2RB duration:.105];else _fireUntil=now+.105;
    _meleeAction=0;
}
-(void)finish:(DS2GestureContact *)f at:(CFTimeInterval)now{'''),
        ('        }else if(f.control==TouchPanel)[self panelTap:f now:now];',
         '''        }else if(f.control==TouchPanel){
            if(ds2_touch_page(state)==DS2ShopPage&&(state[34]!=f.shopTop||state[40]!=f.shopCount||
                                                    state[34]!=_state[34]||state[40]!=_state[40])){
                [self cancelPointSelection];return;
            }
            [self panelTap:f now:now];
        }'''),
        ('case TouchPanelConfirm: if(!_focusGoal&&!_gridGoal) command=DS2A;', 'case TouchPanelConfirm: if(!f.pointPending&&!_focusGoal&&!_gridGoal) command=DS2A;'),
        ('''        }else if(hold>=.46&&_floating)[self takeoff:now];
        else if(hold>=.46&&f.expanded&&[_profile[@"rigLocator"] boolValue])[self locator:0 now:now];''',
         '''        }else if(hold>=.46&&[_profile[@"rigLocator"] boolValue])[self locator:0 now:now];
        else if(hold>=.46&&_floating)[self takeoff:now];'''),
        ('''        if(f.moved&&_floating){
            if(f.direction==1)[self recenter:now];if(f.direction==2)[self zeroVertical:32767 now:now];
        }else if(!f.moved||f.direction){
            BOOL map=[_profile[@"swipes"] boolValue];
            int index=f.moved?f.direction:hold>=.33?5:0;
            [self performAction:map?[_profile[@"actions"][index] intValue]:(!f.moved?1:0) now:now];
        }''',
         '''        if(!f.moved||f.direction){
            BOOL map=_floating||[_profile[@"swipes"] boolValue];
            int index=f.moved?f.direction:hold>=.33?5:0;
            [self performAction:map?[self interactionAction:index]:(!f.moved?1:0) now:now];
        }'''),
        ('        case TouchAmmo:case TouchReload:if(_state[16]==f.slot&&!_state[3])[self key:\'R\' duration:.108];break;',
         '''        case TouchStandbyAmmo:
            if(_aim||_floating||state[2]||[_profile[@"standbyReload"] integerValue]==DS2StandbyDisabled)break;
            // Fall through to the same slot and kinesis checks as aimed reload.
        case TouchAmmo:case TouchReload:if(state[16]==f.slot&&!state[3])[self key:'R' duration:.108];break;'''),
        ('        case 3: if(!_floating&&!_state[3]){_aim=NO;[self pulse:DS2RB duration:.105];}break;',
         '''        case 3:case 10:
            if(!_state[3]){_aim=NO;_pendingAction=0;_fireUntil=0;_meleeAction=action;_meleeUntil=now+.59;[self updateMelee:now];}
            break;'''),
        ('        case 10: if(!_floating&&!_state[3]){_aim=NO;_fireUntil=now+.105;}break;\n        case 11: [self takeoff:now];break;',
         '''        case 11: [self takeoff:now];break;
        case 12: [self recenter:now];break;
        case 13: [self zeroVertical:32767 now:now];break;'''),
        ('    if(f.moved){\n        if(fabs(dx)', '    if(f.moved){\n        [self cancelPointSelection];\n        if(fabs(dx)'),
        ('[self select:goal top:top at:now buy:NO]', '[self select:goal top:top at:now buy:NO point:CGPointZero]'),
        ('    if(!target){_buyItem=0;return;}','    if(!target){[self cancelPointSelection];return;}'),
        ('    [self select:target top:page==DS2ShopPage?_state[34]:0 at:now buy:page==DS2ShopPage&&_state[33]==0];',
         '    [self select:target top:page==DS2ShopPage?_state[34]:0 at:now buy:page==DS2ShopPage&&_state[33]==0 point:f.last];'),
        ('''-(void)select:(int)goal top:(int)top at:(CFTimeInterval)now buy:(BOOL)buy{
    int page=ds2_touch_page(_state),ticket=_state[20];
    if(!ticket||goal<=0||!(page==DS2ListPage||page==DS2TreePage||page==DS2ShopPage))return;
    _takeConfirm=buy&&goal==_buyItem&&ticket==_buyTicket&&top==_buyTop&&now-_buyTime>=.045&&now-_buyTime<=.385;
    _buyItem=buy&&!_takeConfirm?goal:0;_buyTicket=ticket;_buyTop=top;_buyTime=now;
    _focusGoal=goal;_focusPage=page;_focusTop=top;_focusTab=_state[33];_focusTicket=ticket;_focusUntil=now+.325;
    unsigned edge=ds2_touch_focus_edge(_state,page,goal,top);
    if(!edge)return;
    unsigned raw[DS2TouchWords];memcpy(raw,_state,sizeof raw);
    if(som_focus(raw,(unsigned)goal,(unsigned)top))[self pulse:edge duration:.075];
    else{_focusGoal=0;_takeConfirm=NO;}
}''',
         '''-(void)select:(int)goal top:(int)top at:(CFTimeInterval)now buy:(BOOL)buy point:(CGPoint)p{
    int page=ds2_touch_page(_state),ticket=_state[20];
    if(!ticket||goal<=0||!(page==DS2ListPage||page==DS2TreePage||page==DS2ShopPage))return;
    BOOL repeat=buy&&[self repeatsShopItem:goal top:top at:now point:p];
    BOOL reuse=repeat&&_focusGoal==goal&&_focusPage==page&&_focusTicket==ticket&&_focusTop==top&&now<_focusUntil;
    if(!reuse&&_focusGoal)som_focus(NULL,0,0);
    _takeConfirm=repeat;_buyItem=buy&&!repeat&&now>=_buyBlocked?goal:0;
    _buyTicket=ticket;_buyTop=top;_buyTime=now;_buyCount=_state[40];_buyPoint=p;
    _focusGoal=goal;_focusPage=page;_focusTop=top;_focusTab=_state[33];_focusTicket=ticket;
    _focusCount=_state[40];_focusUntil=now+.325;
    if(reuse)return;
    unsigned edge=ds2_touch_focus_edge(_state,page,goal,top);
    if(!edge)return;
    unsigned raw[DS2TouchWords];memcpy(raw,_state,sizeof raw);
    if(som_focus(raw,(unsigned)goal,(unsigned)top))[self pulse:edge duration:.075];
    else [self cancelPointSelection];
}'''),
        ('''           (_focusPage!=DS2ListPage&&_focusTab!=_state[33])){
            som_focus(NULL,0,0);_focusGoal=0;_takeConfirm=NO;
        }else if(_focusGoal==ds2_touch_focus(_state,_focusPage)&&(_focusPage!=DS2ShopPage||_focusTop==_state[34])){
            _focusGoal=0;
            if(_takeConfirm&&_focusPage==DS2ShopPage&&_focusTab==0)[self pulse:DS2A duration:.094];
            _takeConfirm=NO;
        }''',
         '''           (_focusPage!=DS2ListPage&&_focusTab!=_state[33])||
           (_focusPage==DS2ShopPage&&_focusCount!=_state[40])){
            [self cancelPointSelection];
        }else if(!_contacts.count&&_focusGoal==ds2_touch_focus(_state,_focusPage)&&
                 (_focusPage!=DS2ShopPage||_focusTop==_state[34])){
            _focusGoal=0;
            if(_takeConfirm&&_focusPage==DS2ShopPage&&_focusTab==0&&now>=_buyBlocked){
                _buyBlocked=now+.48;
                for(unsigned i=0;i<4;i++)_buttonUntil[i]=0;
                [self pulse:DS2A duration:.094];
            }
            _takeConfirm=NO;
        }'''),
    ])


def bump(name, source):
    if name == "Info.plist":
        return changes(source, [
            ("<string>0.2.33</string>", "<string>0.2.34</string>"),
            ("<key>CFBundleVersion</key>\n\t<string>15</string>", "<key>CFBundleVersion</key>\n\t<string>16</string>"),
        ])
    if name == "ios_main.m":
        main_label = '    _tag=label([NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue]?@"iOS   /   I12 LC   ·   0.2.33":@"iOS    /    I12     ·     0.2.33",12,UIFontWeightMedium,cyan());'
        return changes(source, [(main_label, main_label.replace("I12","I13").replace("0.2.33","0.2.34")),
                                ("DS2 I12 launch","DS2 I13 launch")])
    if name == "build_ipa.py":
        return changes(source, [("SomJs-DS2-arm64-iOS-0.2.33-I12","SomJs-DS2-arm64-iOS-0.2.34-I13"),
                                ("SomJs-DS2-iOS-I12","SomJs-DS2-iOS-I13")])
    if name == "DS2Preferences.m":
        return replace(source,"0.2.33 · I12","0.2.34 · I13")
    if name == "DS2TouchProfile.m":
        return profile(source)
    if name == "DS2CompactPad.m":
        return pad(source)
    if name == "ds2-help.en.txt":
        return changes(source, [
            ("Tap the ammo display to reload when it is shown, or use the standby reload area over the weapon.",
             "Tap the ammo display to reload. Standby reload defaults to Visible. Its other modes are Invisible (still tappable) and Disabled."),
            ("Tap RIG for quick actions and weapon slots. Drag from RIG towards a slot to switch weapons. Open Locator to choose a destination. During zero-G flight, look for Land and Recenter.",
             "Tap RIG for quick actions. Drag from RIG to switch weapons, even after holding. With stationary RIG hold enabled, hold without moving and release for Locator. DV enables this by default and SomJs leaves it off.\n\n"
             "In flight, the Interact cross maps up to Melee, left to Reload, right to Stasis and down to Stomp. Hold and release its center to take off or land. Turn the bottom buttons off separately, or restore Recenter and Land to vertical swipes in preferences."),
            ("Use the D-pad to change focus and the labelled buttons to confirm or go back.",
             "Use the D-pad to change focus and the labelled buttons to confirm or go back. In the shop, quickly double-tap the same item to open the game's purchase confirmation after the correct item gets focus."),
        ])
    if name == "ds2-help.zh.txt":
        return changes(source, [
            ("弹药数字出现时可点击换弹，也可点待机枪械上方的换弹区域。",
             "点弹药数字可换弹。待机换弹有显示、隐藏但仍可点、关闭三档，默认显示。"),
            ("轻点 RIG 展开快捷操作和武器槽，从 RIG 向对应枪械槽拖动换枪。指路可以选择导航目标。无重力飞行时可使用降落和回正。",
             "轻点 RIG 展开快捷操作，拖动可扇形换枪。开启「RIG 原地长按指路」后，按住不动再松手指路，按住后拖动仍是换枪。DV 默认开启，SomJs 默认关闭。\n\n"
             "无重力交互为十字布局，上出拳、左换弹、右静滞、下踩踏，长按中心再松手起飞／降落。底部回正和起降键可分别关闭，也可以恢复上滑回正、下滑着地。"),
            ("十字键可以移动高亮，按界面显示的操作键确认或返回。",
             "十字键可以移动高亮，按界面显示的操作键确认或返回。商店快速双击同一商品，焦点到位后会打开原生购买确认。"),
        ])
    # The EAGL-verified routing is identical apart from diagnostic rate limiting.
    source = patch_mrt(source)
    return changes(source, [
        ("    static unsigned disabled_reports;", "    static unsigned char reported_mask_pairs[16][16];"),
        ('''        if (disabled && disabled_reports < 8) {
            ++disabled_reports;
            void_log("[ios-mrt] frame=%u disabled=0x%x shared=0x%x",frame,disabled,shared);
        }
    }
    return shared;''',
         '''    }
    if (disabled && !reported_mask_pairs[disabled][shared]) {
        reported_mask_pairs[disabled][shared]=1;
        void_log("[ios-mrt] frame=%u disabled=0x%x shared=0x%x",frame,disabled,shared);
    }
    return shared;'''),
    ])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare():
    out = BUILD / "i13"
    out.mkdir(parents=True, exist_ok=True)
    manifest, payload = {}, {}
    with zipfile.ZipFile(BUILD / "i12/i12-touch-booleans.zip") as parent:
        proof = json.loads(parent.read("manifest.json"))
        for name in FILES:
            path = "ios/" + name
            if path in proof:
                original = parent.read(path)
                assert sha(original) == proof[path]["after"]
            else:
                original = (BUILD / "i9/delta" / path).read_bytes()
            data = bump(name, original.decode("utf-8").replace("\r\n","\n")).encode("utf-8")
            assert data != original, name
            payload[path] = data
            manifest[path] = {"before":sha(original),"after":sha(data)}
    package = out / "i13-controls-mrt.zip"
    with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json",json.dumps(manifest,indent=2)+"\n")
        for name,data in payload.items():
            archive.writestr(name,data)
    print(package,sha(package.read_bytes()))


if __name__ == "__main__":
    prepare()
