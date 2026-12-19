#import "ios_ui.h"
#import "ios_motion.h"
#import "DS2TouchPolicy.h"
#import "DS2TouchProfile.h"
#import "DS2TouchMeter.h"

extern void som_read(unsigned out[DS2TouchWords]);
extern int som_focus(unsigned *snapshot,unsigned goal,unsigned top);
extern void void_input_key(uint32_t vk,int down);
extern void void_input_mouse_wheel(int delta);
extern int void_input_touchpad_set(int active,uint32_t buttons,uint32_t lt,uint32_t rt,int lx,int ly,int rx,int ry);

typedef NS_ENUM(NSInteger, TouchControl) {
    TouchNone, TouchMove, TouchLook, TouchRig, TouchUse, TouchStrike, TouchFire,
    TouchKinesis, TouchDropAim, TouchAlt, TouchAmmo, TouchStasis, TouchHeal,
    TouchInventory, TouchLocator, TouchPause, TouchPad, TouchTakeoff,
    TouchRecenter, TouchPanel, TouchWorld, TouchOut, TouchSlot0=32, TouchSlot1, TouchSlot2, TouchSlot3,
    TouchPanelUp=48, TouchPanelDown, TouchPanelLeft, TouchPanelRight, TouchPanelConfirm,
    TouchPanelCancel, TouchPanelPrev, TouchPanelNext, TouchPanelShop, TouchPanelPacks, TouchPanelSafe, TouchReload, TouchStasisKey
};
typedef struct {
    TouchControl control;
    CGRect rect;
    unsigned command;
    CGRect hit;
} TouchTarget;

@interface DS2GestureContact : NSObject
@property(nonatomic) TouchControl control;
@property(nonatomic) CGPoint start,last;
@property(nonatomic) CFTimeInterval pressed;
@property(nonatomic) int direction,slot,button,token,context;
@property(nonatomic) BOOL moved,aimed,expanded,linked;
@end
@implementation DS2GestureContact
@end

@interface DS2CompactPad : DS2Pad
-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv;
@end

@implementation DS2CompactPad {
    NSMapTable<UITouch *,DS2GestureContact *> *_contacts;
    NSTimer *_tick;
    CGRect _safe;
    CGFloat _unit;
    NSDictionary *_profile,*_sensitivity;
    UISelectionFeedbackGenerator *_feedback;
    CFTimeInterval _lastLook,_castEnds;

    int32_t _state[DS2TouchWords];
    TouchTarget _targets[40];
    NSUInteger _targetCount;
    CFTimeInterval _buttonUntil[16],_keyUntil[128],_aimUntil,_actUntil,_fireUntil,_zeroUntil;
    CFTimeInterval _routeUntil,_routeNext,_focusUntil,_buyTime,_panelNext,_targetUntil;
    int _focusGoal,_focusPage,_focusTab,_focusTop,_focusTicket,_buyItem,_buyTicket,_buyTop;
    int _gridGoal,_gridLast,_gridBudget,_chooserGoal,_routeSteps,_pendingAction,_targetTab;
    int _pane,_subpage,_ticket,_tab,_stateSlot,_recenter;
    BOOL _dv,_floating,_expanded,_aim,_manual,_takeConfirm,_layoutReady;
    DS2Motion _move;
}
static NSString *label(NSString *zh,NSString *en) {
    return [NSLocale.preferredLanguages.firstObject.lowercaseString hasPrefix:@"zh"] ? zh : en;
}
static CFTimeInterval tickTime(void){return CACurrentMediaTime();}
static float bound(float x,float a,float b){return fmaxf(a,fminf(x,b));}
static unsigned pulseForSlot(int s){
    static const unsigned a[]={DS2Up,DS2Left,DS2Right,DS2Down};
    return s>=0&&s<4?a[s]:0;
}
static int weaponClass(const int32_t *s,int i){return i>=0&&i<4&&s[8+i*2]>=1&&s[8+i*2]<=13?s[8+i*2]:0;}

-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv{
    if((self=[super initWithFrame:frame])){
        _dv=dv;_profile=DS2ReadTouchProfile(dv);_sensitivity=DS2ReadTouchSensitivity();
        _feedback=[UISelectionFeedbackGenerator new];
        _pane=-1;
        _targetTab=-1;
        _contacts=[NSMapTable strongToStrongObjectsMapTable];
        self.multipleTouchEnabled=YES;
    }
    return self;
}
-(BOOL)showsVirtualPad{return _manual;}
-(void)didMoveToWindow{
    [super didMoveToWindow];
    if(self.window && !_tick){
        __weak DS2CompactPad *weakSelf=self;
        _tick=[NSTimer timerWithTimeInterval:1./40 repeats:YES block:^(NSTimer *timer){
            DS2CompactPad *view=weakSelf;
            if(view)[view sample];else[timer invalidate];
        }];
        [NSRunLoop.mainRunLoop addTimer:_tick forMode:NSRunLoopCommonModes];
    }else if(!self.window && _tick){
        [_tick invalidate];_tick=nil;
        [self reset];
    }
}
-(void)reset{
    [_contacts removeAllObjects];
    if(_focusGoal) som_focus(NULL,0,0);
    _focusGoal=_buyItem=_gridGoal=_gridLast=_gridBudget=_chooserGoal=0;_targetTab=-1;_takeConfirm=NO;
    ds2_touch_meter_enable(0);
    _move=(DS2Motion){0};_aim=_expanded=NO;_targetCount=0;_layoutReady=NO;
    _recenter=_pendingAction=0;_fireUntil=_zeroUntil=_aimUntil=_routeUntil=_routeNext=_castEnds=_lastLook=0;
    memset(_buttonUntil,0,sizeof _buttonUntil);
    for(unsigned i=0;i<128;i++)if(_keyUntil[i]){void_input_key(i,0);_keyUntil[i]=0;}
    [super reset];
    [self setNeedsDisplay];
}
-(void)layoutSubviews{
    CGRect safe=UIEdgeInsetsInsetRect(self.bounds,self.safeAreaInsets);
    if(!CGRectEqualToRect(_safe,safe)){
        [self reset];_safe=safe;
        _unit=MIN(safe.size.height/8.35,safe.size.width/15.8);
    }
    [super layoutSubviews];
    [self setNeedsDisplay];
}
-(void)pulse:(unsigned)button duration:(double)duration{
    if(!button||(button&(button-1))||button>32768)return;
    _buttonUntil[__builtin_ctz(button)]=tickTime()+duration;
}
-(void)key:(unsigned)key duration:(double)duration{
    if(key>=128)return;
    if(!_keyUntil[key])void_input_key(key,1);
    _keyUntil[key]=tickTime()+duration;
}
-(void)publishCompact:(CFTimeInterval)now{
    if(self.hidden||!self.window||_manual)return;
    uint32_t bits=0;BOOL fire=now<_fireUntil;
    for(unsigned i=0;i<16;i++)if(_buttonUntil[i]>now)bits|=1u<<i;
    for(DS2GestureContact *f in _contacts.objectEnumerator){
        if(f.button<0)fire=YES;else bits|=(uint32_t)f.button;
    }
    if(!_dv&&_aim&&_state[2]){
        for(DS2GestureContact *f in _contacts.objectEnumerator)
            if(f.control==TouchLook&&f.aimed&&!f.moved&&!f.linked&&now-f.pressed>=[_profile[@"holdMs"] doubleValue]/1000.)fire=YES;
    }
    if(_move.sprint&&!_aim&&!_state[3])bits|=DS2LB;
    void_input_touchpad_set(1,bits,_aim?255:0,fire?255:0,_move.x,_move.y,0,now<_zeroUntil?_recenter:0);
}
-(void)sample{
    if(self.hidden||!self.window||UIApplication.sharedApplication.applicationState!=UIApplicationStateActive){
        ds2_touch_meter_enable(0);return;
    }
    unsigned raw[DS2TouchWords];som_read(raw);
    int32_t state[DS2TouchWords];memcpy(state,raw,sizeof state);
    int pane=ds2_touch_panel(state),subpage=pane==1?state[22]:pane>1?state[32]:0;
    int tab=pane>=2?state[33]:0,ticket=pane>=2?state[20]:0;
    BOOL floating=pane==0&&state[5]!=0;
    if(_pane!=pane||_subpage!=subpage||_ticket!=ticket||_tab!=tab||_floating!=floating){
        CFTimeInterval stepNext=_panelNext,stepUntil=_targetUntil;
        BOOL keepRig=_pane==0&&pane==0&&_expanded;
        NSInteger keepTab=pane==3&&subpage==DS2ShopPage&&_pane==3&&_subpage==DS2ShopPage?_targetTab:-1;
        [self reset];_expanded=keepRig;_targetTab=(int)keepTab;_panelNext=stepNext;_targetUntil=stepUntil;
        _pane=pane;_subpage=subpage;_ticket=ticket;_tab=tab;_floating=floating;
        if(_manual){_manual=NO;[self setNeedsLayout];}
    }
    memcpy(_state,state,sizeof state);
    if(_manual)return;
    CFTimeInterval now=tickTime();
    for(unsigned i=0;i<128;i++)if(_keyUntil[i]&&_keyUntil[i]<=now){
        void_input_key(i,0);_keyUntil[i]=0;
    }
    if(_routeUntil&&now>=_routeUntil)_routeUntil=0;
    if(_routeUntil&&_routeSteps&&now>=_routeNext){void_input_mouse_wheel(120);--_routeSteps;_routeNext=now+1.05;}
    if(_aim&&!_state[2]&&now>=_aimUntil)_aim=NO;
    NSDictionary *buttons=_profile[@"buttons"];
    unsigned trackMask=_pane==0&&_aim&&_state[2]&&!_expanded
        ? ((!buttons[@"gauge"][@"x"]?1u:0u)|(!buttons[@"ammo"][@"x"]?2u:0u)) : 0u;
    ds2_touch_meter_enable(trackMask);
    if(_pendingAction&&now>=_castEnds)_pendingAction=0;
    if(_pendingAction&&_aim&&_state[2]){
        [self key:_pendingAction==1?'F':'C' duration:.11];_pendingAction=0;
    }
    [self updateFocus:now];
    [self publishCompact:now];
    [self setNeedsDisplay];
}
-(void)text:(NSString *)value in:(CGRect)rect size:(CGFloat)size color:(UIColor *)color{
    NSDictionary *style=@{NSFontAttributeName:[UIFont systemFontOfSize:size weight:UIFontWeightSemibold],
                          NSForegroundColorAttributeName:color};
    CGSize span=[value sizeWithAttributes:style];
    if(span.width>rect.size.width-4 && span.width>0){
        style=@{NSFontAttributeName:[UIFont systemFontOfSize:MAX(8,size*(rect.size.width-4)/span.width)],
                NSForegroundColorAttributeName:color};
        span=[value sizeWithAttributes:style];
    }
    [value drawAtPoint:CGPointMake(CGRectGetMidX(rect)-span.width*.5,CGRectGetMidY(rect)-span.height*.5) withAttributes:style];
}
-(NSDictionary *)buttonStyle:(TouchControl)control {
    NSString *key=nil;
    switch(control){
        case TouchRig:key=@"rig";break;case TouchUse:key=@"use";break;
        case TouchStrike:key=@"strike";break;case TouchFire:key=@"fire";break;
        case TouchKinesis:key=@"tk";break;case TouchDropAim:key=@"exitAim";break;
        case TouchAmmo:key=@"ammo";break;case TouchAlt:key=@"alt";break;
        case TouchStasis:key=@"gauge";break;case TouchHeal:key=@"heal";break;
        case TouchReload:key=@"reload";break;case TouchStasisKey:key=@"stasis";break;
        case TouchInventory:key=@"bag";break;case TouchLocator:key=@"nav";break;case TouchPause:key=@"pause";break;
        default:break;
    }
    return key?_profile[@"buttons"][key]:nil;
}
-(void)button:(TouchControl)control command:(unsigned)mask text:(NSString *)text x:(CGFloat)x y:(CGFloat)y w:(CGFloat)w h:(CGFloat)h{
    NSDictionary *adjust=[self buttonStyle:control];
    if([adjust[@"hidden"] boolValue]||_targetCount>=sizeof(_targets)/sizeof(_targets[0])||_unit<1)return;
    if(adjust[@"x"]&&adjust[@"y"]){x=[adjust[@"x"] doubleValue];y=[adjust[@"y"] doubleValue];}
    CGFloat size=adjust[@"size"]?[adjust[@"size"] doubleValue]*.01:1;
    CGFloat opacity=adjust[@"alpha"]?[adjust[@"alpha"] doubleValue]*.01:1;
    CGFloat area=adjust[@"area"]?[adjust[@"area"] doubleValue]*.01:1;
    w*=size;h*=size;
    CGFloat px=_safe.origin.x+x*_safe.size.width,py=_safe.origin.y+y*_safe.size.height;
    if(!adjust[@"x"]&&_aim&&(control==TouchStasis||control==TouchAmmo)){
        float meterX,meterY;
        if(ds2_touch_meter_get(control==TouchStasis,&meterX,&meterY)){
            px=self.bounds.size.width*meterX;py=self.bounds.size.height*meterY;
        }
    }
    CGFloat width=w*_unit,height=h*_unit;
    CGRect rect=CGRectMake(bound(px-width*.5,CGRectGetMinX(_safe),CGRectGetMaxX(_safe)-width),
                           bound(py-height*.5,CGRectGetMinY(_safe),CGRectGetMaxY(_safe)-height),width,height);
    CGRect hit=CGRectInset(rect,(1-area)*width*.5,(1-area)*height*.5);
    _targets[_targetCount++]=(TouchTarget){control,rect,mask,hit};
    CGContextRef context=UIGraphicsGetCurrentContext();
    CGContextSaveGState(context);CGContextSetAlpha(context,opacity);
    BOOL held=NO;
    for(DS2GestureContact *f in _contacts.objectEnumerator)if(f.control==control){held=YES;break;}
    UIBezierPath *outline=[UIBezierPath bezierPathWithRoundedRect:rect cornerRadius:MIN(width,height)*.26];
    [(held?[UIColor colorWithRed:.15 green:.55 blue:.55 alpha:.82]:[UIColor colorWithRed:.02 green:.11 blue:.15 alpha:.62]) setFill];
    [outline fill];
    [[UIColor colorWithRed:.55 green:.88 blue:.88 alpha:.8] setStroke];outline.lineWidth=1;[outline stroke];
    [self text:text in:rect size:_unit*.27 color:UIColor.whiteColor];
    CGContextRestoreGState(context);
}
-(void)button:(TouchControl)control text:(NSString *)text x:(CGFloat)x y:(CGFloat)y w:(CGFloat)w{
    [self button:control command:0 text:text x:x y:y w:w h:.85];
}
-(void)paintMenu{
    unsigned arrows=0;
    NSString *confirm=nil,*cancel=label(@"返回",@"Back");
    BOOL pages=NO;
    if(_pane<0){arrows=15;confirm=label(@"确认 A",@"Confirm A");cancel=label(@"取消 B",@"Cancel B");}
    if(_pane==1){
        switch(_state[22]){
            case 3:arrows=15;pages=YES;if(_state[30]&&_state[23]!=1)confirm=label(@"操作",@"Action");break;
            case 8:arrows=3;confirm=_state[30]>0?label(@"使用",@"Use"):label(@"选择",@"Select");break;
            case 9:arrows=3;confirm=_state[30]>0?label(@"扔下",@"Drop"):label(@"选择",@"Select");break;
            default:arrows=15;pages=YES;confirm=label(@"选择",@"Select");break;
        }
    }
    if(_pane==2){
        int page=ds2_touch_page(_state);
        if(_state[32]==18)confirm=label(@"知道了",@"Okay");
        else if(page==DS2ListPage){arrows=3;confirm=label(@"查看",@"Inspect");}
        else if(page==DS2TreePage){
            arrows=15;pages=YES;
            if(_state[37]==4&&_state[38]>0)confirm=label(@"升级",@"Upgrade");
        }else {arrows=15;confirm=label(@"确认 A",@"Confirm A");}
    }
    if(_pane==3){
        switch(_state[32]){
            case DS2ChooserPage:arrows=12;confirm=label(@"进入",@"Enter");break;
            case DS2ShopPage:
                arrows=15;pages=YES;
                if(ds2_touch_page(_state)==DS2ShopPage)confirm=_state[33]==0?label(@"购买",@"Buy"):_state[33]==1?label(@"操作",@"Action"):label(@"取出",@"Take");
                break;
            case 18:arrows=3;confirm=_state[33]==1?label(@"出售",@"Sell"):label(@"选定",@"Select");break;
            case 20:arrows=3;confirm=_state[33]==1?label(@"移动",@"Move"):label(@"选定",@"Select");break;
            case 28:case 34:confirm=label(@"确认",@"Confirm");cancel=label(@"取消",@"Cancel");break;
            default:arrows=15;confirm=label(@"确认 A",@"Confirm A");break;
        }
    }
    CGFloat x=.12,y=.77,dx=_unit/_safe.size.width,dy=_unit/_safe.size.height;
    if(arrows&DS2Up)[self button:TouchPanelUp command:DS2Up text:@"↑" x:x y:y-dy w:.83 h:.83];
    if(arrows&DS2Down)[self button:TouchPanelDown command:DS2Down text:@"↓" x:x y:y+dy w:.83 h:.83];
    if(arrows&DS2Left)[self button:TouchPanelLeft command:DS2Left text:@"←" x:x-dx y:y w:.83 h:.83];
    if(arrows&DS2Right)[self button:TouchPanelRight command:DS2Right text:@"→" x:x+dx y:y w:.83 h:.83];
    [self button:TouchPanelCancel command:DS2B text:cancel x:.80 y:.90 w:1.48 h:.88];
    if(confirm)[self button:TouchPanelConfirm command:DS2A text:confirm x:.92 y:.90 w:1.48 h:.88];
    if(_pane==3&&(_subpage==DS2ShopPage||_subpage==DS2ChooserPage)){
        NSArray *tabs=@[label(@"商店",@"Shop"),label(@"物品栏",@"Inventory"),label(@"保险箱",@"Safe")];
        for(int i=0;i<3;i++)
            [self button:TouchPanelShop+i text:i==_state[33]?[@"› " stringByAppendingString:tabs[i]]:tabs[i]
                        x:.072+.115*i y:.08 w:1.44];
    }else if(pages){
        [self button:TouchPanelPrev command:DS2LB text:label(@"上页",@"Prev") x:.09 y:.09 w:1.42 h:.85];
        [self button:TouchPanelNext command:DS2RB text:label(@"下页",@"Next") x:.205 y:.09 w:1.42 h:.85];
    }
}
-(void)drawRect:(CGRect)rect{
    [super drawRect:rect];
    _targetCount=0;
    _layoutReady=_unit>=1;
    if(!_layoutReady)return;
    if(_manual){[self button:TouchPad text:label(@"小巧思",@"Compact") x:.50 y:.93 w:1.7];return;}
    if(_pane!=0){[self paintMenu];return;}
    for(DS2GestureContact *f in _contacts.objectEnumerator){
        if(!f.moved||(f.control!=TouchRig&&f.control!=TouchLocator))continue;
        int hx=f.start.x<CGRectGetMidX(self.bounds)?1:-1,hy=f.start.y<CGRectGetMidY(self.bounds)?1:-1;
        NSArray *routes=@[label(@"目标",@"Objective"),label(@"储存点",@"Save station"),label(@"工作台",@"Workbench"),label(@"商店",@"Shop")];
        for(int i=0;i<4;i++){
            int item=weaponClass(_state,i);
            if(f.control==TouchRig&&!item)continue;
            CGFloat angle=i*M_PI/6;
            CGFloat x=(f.start.x+hx*cos(angle)*3.1*_unit-CGRectGetMinX(_safe))/_safe.size.width;
            CGFloat y=(f.start.y+hy*sin(angle)*3.1*_unit-CGRectGetMinY(_safe))/_safe.size.height;
            NSString *title=f.control==TouchRig?[NSString stringWithFormat:@"%@ %d · %d",label(@"槽",@"Slot"),i+1,_state[9+2*i]]:routes[i];
            if(f.direction==i)title=[@"› " stringByAppendingString:title];
            [self button:TouchSlot0+i text:title x:x y:y w:1.8];
        }
        return;
    }
    [self button:TouchRig text:_expanded?label(@"收起",@"Close"):@"RIG" x:.934 y:.12 w:1.05];
    if(_expanded){
        [self button:TouchInventory text:label(@"背包",@"Inventory") x:.20 y:.13 w:1.50];
        [self button:TouchLocator text:label(@"指路",@"Locator") x:.34 y:.13 w:1.45];
        [self button:TouchPause text:label(@"暂停",@"Pause") x:.47 y:.13 w:1.45];
        [self button:TouchPad text:label(@"手柄",@"Gamepad") x:.82 y:.13 w:1.45];
        for(int i=0;i<4;i++){
            int w=weaponClass(_state,i);
            if(w==0||i+1==_state[16])continue;
            [self button:TouchSlot0+i text:[NSString stringWithFormat:@"%@ %d · %d",label(@"槽",@"Slot"),i+1,_state[9+2*i]]
                        x:.82 y:.31+.13*i w:1.65];
        }
        [self button:TouchTakeoff text:label(@"起飞 / 降落",@"Take off / Land") x:.61 y:.92 w:2.15];
        if(_floating)[self button:TouchRecenter text:label(@"回正",@"Recenter") x:.43 y:.92 w:1.55];
        return;
    }
    [self button:TouchUse text:label(@"交互",@"Interact") x:.90 y:_dv?.35:.86 w:1.12];
    if(!_floating||(_aim&&_dv))[self button:TouchStrike text:_dv&&_aim?label(@"开火",@"Fire"):
                     _dv?label(@"拳 / 踩",@"Melee") :label(@"↑ 拳 ↓ 踩",@"↑ Melee ↓ Stomp") x:.085 y:.16 w:1.5];
    if([_profile[@"navAlways"] boolValue])[self button:TouchLocator text:label(@"指路",@"Locator") x:.30 y:.12 w:1.42];
    if([_profile[@"pauseAlways"] boolValue])[self button:TouchPause text:label(@"暂停",@"Pause") x:.69 y:.91 w:1.42];
    if(!_dv){
        [self button:TouchKinesis text:_state[3]?label(@"解除",@"Release"):label(@"念力",@"Kinesis") x:.77 y:.80 w:1.14];
    }
    if(_floating){
        [self button:TouchTakeoff text:label(@"降落",@"Land") x:.58 y:.92 w:1.46];
        [self button:TouchRecenter text:label(@"回正",@"Recenter") x:.43 y:.92 w:1.46];
    }
    if(_aim){
        if(!_dv)[self button:TouchDropAim text:label(@"退瞄",@"Lower") x:.87 y:.66 w:1.45];
        if(!_state[3]){
            int weapon=weaponClass(_state,_state[16]-1);
            if(weapon)[self button:TouchAlt text:weapon==1||weapon==2?label(@"切换",@"Switch"):label(@"副模式",@"Alt fire") x:.94 y:.61 w:1.30];
        }
        if(![_profile[@"buttons"][@"fire"][@"hidden"] boolValue])
            [self button:TouchFire text:label(@"开火",@"Fire") x:.73 y:.66 w:1.1];
        if(!_state[3]&&_state[26]>0&&_state[27]>0)
            [self button:TouchStasis text:@"⬟" x:.335 y:.72 w:1.0];
        if(!_state[3]){
            [self button:TouchReload text:label(@"换弹",@"Reload") x:.84 y:.74 w:1.2];
            [self button:TouchStasisKey text:label(@"静滞",@"Stasis") x:.63 y:.76 w:1.2];
        }
    }
    if(_state[16]>=1&&_state[16]<=4&&!_state[3]&&(_aim||(!_floating&&!_state[2]))){
        NSString *ammo=[NSString stringWithFormat:@"%@ %d",label(@"换弹",@"Reload"),_state[9+2*(_state[16]-1)]];
        [self button:TouchAmmo text:ammo x:.46 y:.73 w:1.42];
    }
    if(_state[29]>0&&_state[25]<_state[24]&&!_state[3])
        [self button:TouchHeal text:label(@"补血",@"Heal") x:.32 y:.56 w:1.12];
    if(_state[21]&&!_aim&&!_state[2]&&!_state[3])
        [self button:TouchWorld text:@"◇" x:.50 y:.49 w:.55];
    for(DS2GestureContact *f in _contacts.objectEnumerator)
        if(f.control==TouchUse&&([_profile[@"swipes"] boolValue]||_floating)&&
           (f.moved||tickTime()-f.pressed>=.33)){
            CGFloat w=_safe.size.width,h=_safe.size.height;
            if(w<=0||h<=0)break;
            CGFloat x=(f.start.x-CGRectGetMinX(_safe))/w,y=(f.start.y-CGRectGetMinY(_safe))/h;
            CGFloat dx=1.23*_unit/w,dy=1.01*_unit/h;
            NSArray *map=_profile[@"actions"];
            for(int i=1;i<=(_floating?2:4);i++){
                NSString *title=_floating?(i==1?label(@"回正",@"Recenter"):label(@"着地",@"Land")):DS2TouchActionName([map[i] integerValue]);
                if(f.direction==i)title=[@"› " stringByAppendingString:title];
                [self button:TouchNone text:title x:x+(i==3?-dx:i==4?dx:0) y:y+(i==1?-dy:i==2?dy:0) w:1.24];
            }
        }
}
-(TouchTarget)target:(CGPoint)p{
    if(!_layoutReady)return (TouchTarget){.control=TouchNone};
    for(NSUInteger i=0;i<_targetCount;i++)if(_targets[i].control!=TouchNone&&CGRectContainsPoint(_targets[i].hit,p))return _targets[i];
    if(_pane!=0)return (TouchTarget){.control=TouchPanel};
    if(_expanded)return (TouchTarget){.control=TouchOut};
    if(_state[21]&&!_aim&&!_state[2]&&!_state[3]&&fabs(p.x-CGRectGetMidX(self.bounds))<.34*self.bounds.size.height&&
       p.y>.205*self.bounds.size.height&&p.y<.815*self.bounds.size.height)return (TouchTarget){.control=TouchWorld};
    return (TouchTarget){.control=p.x<CGRectGetMidX(self.bounds)?TouchMove:TouchLook};
}
-(BOOL)owns:(TouchControl)control{
    for(DS2GestureContact *f in _contacts.objectEnumerator)if(f.control==control)return YES;
    return NO;
}
-(void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{
    if(_manual){
        for(UITouch *t in touches)if([self target:[t locationInView:self]].control==TouchPad){
            [self reset];_manual=NO;[self setNeedsLayout];return;
        }
        [super touchesBegan:touches withEvent:event];return;
    }
    for(UITouch *t in touches){
        CGPoint p=[t locationInView:self];TouchTarget key=[self target:p];
        if(key.control==TouchNone||[self owns:key.control]||[self owns:TouchRig])continue;
        DS2GestureContact *f=[DS2GestureContact new];
        f.control=key.control;f.start=f.last=p;f.pressed=tickTime();f.slot=_state[16];
        f.aimed=_aim;f.linked=_state[3]!=0;f.expanded=_expanded;f.token=_state[21];
        f.context=_pane;
        if((f.control==TouchStrike&&_dv||f.control==TouchFire)&&_aim)f.button=-1;
        if([_profile[@"haptic"] boolValue]&&key.control!=TouchMove&&key.control!=TouchLook&&key.control!=TouchPanel)[_feedback selectionChanged];
        if(f.control==TouchAlt&&_aim&&!_state[3])f.button=DS2RB;
        if(f.control>=TouchPanelUp&&f.control<=TouchPanelRight)f.button=(int)key.command;
        [_contacts setObject:f forKey:t];
    }
    [self publishCompact:tickTime()];[self setNeedsDisplay];
}
-(void)move:(DS2GestureContact *)f to:(CGPoint)p{
    CGFloat x=p.x-f.start.x,y=p.y-f.start.y;
    BOOL previous=f.moved;
    if(hypot(x,y)>_unit*(f.control==TouchLook?.035:.18))f.moved=YES;
    if(f.moved&&(f.control==TouchWorld||f.control==TouchOut||f.control==TouchAmmo||f.control==TouchHeal||f.control==TouchStasis)){
        TouchControl move=f.start.x<CGRectGetMidX(self.bounds)?TouchMove:TouchLook;
        f.control=[self owns:move]?TouchNone:move;
    }
    if(f.control==TouchRig||f.control==TouchLocator)
        f.direction=ds2_touch_fan(f.start.x<CGRectGetMidX(self.bounds)?x:-x,f.start.y<CGRectGetMidY(self.bounds)?y:-y,_unit);
    if(f.control==TouchUse||f.control==TouchStrike)f.direction=ds2_touch_direction(x,y,_unit);
    if(f.control==TouchMove&&f.moved){
        BOOL sprint=_move.sprint;
        _move=ds2_stick(x/_unit,-y/_unit,sprint);
        if([_profile[@"autoDisarm"] boolValue]&&!sprint&&_move.sprint&&_move.y>24575&&_aim&&!_state[3]&&
           ![self owns:TouchLook]&&![self owns:TouchStrike]&&![self owns:TouchFire]&&![self owns:TouchAlt]&&tickTime()-_lastLook>.11)
            _aim=NO;
    }
    if(f.control==TouchLook&&f.moved){
        CGPoint last=previous?f.last:f.start;
        _lastLook=tickTime();
        CGFloat multiplier=2.0*ds2_touch_gain([_sensitivity[@"normal"] intValue])/MAX(1,self.bounds.size.height);
        if(_aim)multiplier*=1.5*ds2_touch_gain([_sensitivity[@"aim"] intValue]);
        ios_swipe((p.x-last.x)*multiplier,(last.y-p.y)*multiplier);
    }
    f.last=p;
}
-(void)touchesMoved:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{
    if(_manual){[super touchesMoved:touches withEvent:event];return;}
    for(UITouch *t in touches){
        DS2GestureContact *f=[_contacts objectForKey:t];
        if(!f)continue;
        NSArray<UITouch *> *points=[event coalescedTouchesForTouch:t];
        if(points.count)for(UITouch *point in points)[self move:f to:[point locationInView:self]];
        else [self move:f to:[t locationInView:self]];
    }
    [self publishCompact:tickTime()];[self setNeedsDisplay];
}
-(void)touchesEnded:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{
    if(_manual){[super touchesEnded:touches withEvent:event];return;}
    for(UITouch *t in touches){
        DS2GestureContact *f=[_contacts objectForKey:t];
        if(!f)continue;
        [self move:f to:[t locationInView:self]];
        [_contacts removeObjectForKey:t];
        [self finish:f at:tickTime()];
    }
    [self publishCompact:tickTime()];[self setNeedsDisplay];
}
-(void)touchesCancelled:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{
    if(_manual){[super touchesCancelled:touches withEvent:event];return;}
    for(UITouch *t in touches){
        DS2GestureContact *f=[_contacts objectForKey:t];
        if(f.control==TouchMove)_move=(DS2Motion){0};
        [_contacts removeObjectForKey:t];
    }
    [self publishCompact:tickTime()];[self setNeedsDisplay];
}
-(void)takeoff:(CFTimeInterval)now{
    if(now<_actUntil||_pane!=0)return;
    _actUntil=now+.52;_aim=NO;_pendingAction=0;
    [self pulse:DS2Takeoff duration:.135];
}
-(void)recenter:(CFTimeInterval)now{
    if(!_floating||now<_actUntil||_state[3])return;
    _actUntil=now+.18;_recenter=-32767;_zeroUntil=now+.125;
}
-(void)locator:(int)target now:(CFTimeInterval)now{
    if(target<0||target>3)return;
    _routeSteps=target;_routeUntil=now+4+target*1.05;_routeNext=now+1.27;
    [self key:'B' duration:_routeUntil-now];_aim=_expanded=NO;
}
-(void)open:(unsigned)button{
    _aim=_expanded=NO;_pendingAction=0;_move=(DS2Motion){0};[_contacts removeAllObjects];
    [self pulse:button duration:.11];
}
-(void)cast:(int)action now:(CFTimeInterval)now{
    _aim=YES;_aimUntil=now+1.25;_pendingAction=action;_castEnds=now+1.25;
}
-(void)finish:(DS2GestureContact *)f at:(CFTimeInterval)now{
    double hold=now-f.pressed;
    unsigned raw[DS2TouchWords];som_read(raw);
    int32_t state[DS2TouchWords];memcpy(state,raw,sizeof state);
    int live=ds2_touch_panel(state);
    if(live!=f.context||live!=_pane||(live==0&&_floating!=(state[5]!=0))||
       (live==1&&state[22]!=_subpage)||(live>1&&(state[20]!=_ticket||state[32]!=_subpage||state[33]!=_tab))){
        if(f.control==TouchMove)_move=(DS2Motion){0};
        return;
    }
    if(f.control==TouchMove){_move=(DS2Motion){0};return;}
    if(f.control==TouchLook){
        if(f.moved||hold>.36)return;
        _lastLook=now;
        if([_profile[@"edge"] boolValue]&&f.aimed&&f.start.x>=self.bounds.size.width*5/6){_aim=NO;return;}
        if(!_aim&&!f.aimed){_aim=YES;_aimUntil=now+1.25;}
        else if(_aim&&_state[2]&&f.aimed&&f.linked==(_state[3]!=0)){
            if(f.linked){
                if([_profile[_dv?@"project":@"somThrow"] boolValue])_fireUntil=now+.105;
                else{
                    [self pulse:DS2A duration:.1];
                    if([_profile[@"kinesisDisarm"] boolValue])_aim=NO;
                }
            }else if(_dv)[self cast:1 now:now];
            else _fireUntil=now+.105;
        }
        return;
    }
    if(_pane!=0){
        if(f.control>=TouchPanelShop&&f.control<=TouchPanelSafe&&!f.moved&&hold<.365){
            int page=ds2_touch_page(_state);
            if(page==DS2ShopPage||page==DS2ChooserPage){
                _targetTab=(int)f.control-TouchPanelShop;_targetUntil=now+1.2;_panelNext=now;
                _buyItem=0;
            }
        }else if(f.control==TouchPanel)[self panelTap:f now:now];
        else if(!f.moved&&hold<.65){
            unsigned command=0;
            switch(f.control){
                case TouchPanelConfirm: if(!_focusGoal&&!_gridGoal) command=DS2A;break;
                case TouchPanelCancel: command=DS2B;break;
                case TouchPanelPrev: command=DS2LB;break;
                case TouchPanelNext: command=DS2RB;break;
                case TouchPanelUp:case TouchPanelDown:case TouchPanelLeft:case TouchPanelRight:
                    if(hold<.08)command=(unsigned)f.button;break;
                default:break;
            }
            if(command)[self pulse:command duration:.095];
        }
        return;
    }
    if(f.control==TouchRig){
        if(f.moved){
            int slot=f.direction;
            if(weaponClass(_state,slot)){_expanded=_aim=NO;[self pulse:pulseForSlot(slot) duration:.108];}
        }else if(hold>=.46&&_floating)[self takeoff:now];
        else if(hold>=.46&&f.expanded&&[_profile[@"rigLocator"] boolValue])[self locator:0 now:now];
        else _expanded=!_expanded;
        return;
    }
    if(f.control==TouchLocator){[self locator:f.moved?f.direction:0 now:now];return;}
    if(f.control==TouchUse){
        if(f.moved&&_floating){
            if(f.direction==1)[self recenter:now];if(f.direction==2)[self takeoff:now];
        }else if(!f.moved||f.direction){
            BOOL map=[_profile[@"swipes"] boolValue];
            int index=f.moved?f.direction:hold>=.33?5:0;
            [self performAction:map?[_profile[@"actions"][index] intValue]:(!f.moved?1:0) now:now];
        }
        return;
    }
    if(f.control==TouchStrike||f.control==TouchFire){
        if(f.button==-1){if(hold<.075)_fireUntil=now+.075;}
        else if(f.direction==2)[self pulse:DS2RB duration:.105];
        else if(f.direction==1||(_dv&&!f.moved&&hold<.325))_fireUntil=now+.105;
        return;
    }
    if(f.control==TouchAlt){if(f.button&&hold<.085)[self pulse:DS2RB duration:.09];return;}
    if(f.moved||hold>.65)return;
    switch(f.control){
        case TouchTakeoff:[self takeoff:now];break;
        case TouchRecenter:[self recenter:now];break;
        case TouchInventory:[self open:DS2Back];break;
        case TouchPause:[self open:DS2Start];break;
        case TouchPad:[self reset];_manual=YES;[self setNeedsLayout];break;
        case TouchAmmo:case TouchReload:if(_state[16]==f.slot&&!_state[3])[self key:'R' duration:.108];break;
        case TouchOut:_expanded=NO;break;
        case TouchWorld:
            if(state[21]&&state[21]==f.token&&!state[2]&&!state[3])[self pulse:DS2A duration:.105];
            break;
        case TouchKinesis:if(_state[3])_aim=NO;else[self cast:1 now:now];break;
        case TouchStasis:case TouchStasisKey:[self performAction:5 now:now];break;
        case TouchHeal:if(_state[29]>0)[self key:'Q' duration:.108];break;
        case TouchDropAim:_aim=NO;break;
        case TouchSlot0:case TouchSlot1:case TouchSlot2:case TouchSlot3:
            if(weaponClass(_state,(int)f.control-TouchSlot0)){_expanded=_aim=NO;[self pulse:pulseForSlot((int)f.control-TouchSlot0) duration:.108];}break;
        default:break;
    }
}
-(void)performAction:(int)action now:(CFTimeInterval)now {
    switch(action){
        case 1: if([_profile[@"interactionDisarm"] boolValue])_aim=NO;[self pulse:DS2A duration:.105];break;
        case 2: [self open:DS2Back];break;
        case 3: if(!_floating&&!_state[3]){_aim=NO;[self pulse:DS2RB duration:.105];}break;
        case 4: if(_state[29]>0&&_state[25]<_state[24]&&!_state[3])[self key:'Q' duration:.108];break;
        case 5: if(_state[26]>0&&!_state[3])[self cast:2 now:now];else if(_state[28]>0&&!_state[3])[self key:'C' duration:.108];break;
        case 6: if(_state[16]>=1&&_state[16]<=4&&!_state[3])[self key:'R' duration:.108];break;
        case 7: if(_state[3])_aim=NO;else[self cast:1 now:now];break;
        case 8: [self locator:0 now:now];break;
        case 9: [self open:DS2Start];break;
        case 10: if(!_floating&&!_state[3]){_aim=NO;_fireUntil=now+.105;}break;
        case 11: [self takeoff:now];break;
        default:break;
    }
}
-(void)panelTap:(DS2GestureContact *)f now:(CFTimeInterval)now{
    CGFloat dx=f.last.x-f.start.x,dy=f.last.y-f.start.y;
    int page=ds2_touch_page(_state);
    if(f.moved){
        if(fabs(dx)>fabs(dy)*1.2&&fabs(dx)>.88*_unit&&(_pane==1||page==DS2ShopPage||page==DS2TreePage))
            [self pulse:dx<0?DS2RB:DS2LB duration:.088];
        else if(page==DS2ShopPage&&fabs(dy)>.62*_unit&&fabs(dx)<fabs(dy)){
            int rows=(dy<0?1:-1)*(fabs(dy)>1.85*_unit?2:1);
            int top=MAX(0,MIN(_state[34]+rows,(_state[40]+5)/6-3));
            int goal=MIN(_state[40],1+6*(top+_state[35])+_state[36]);
            if(top!=_state[34])[self select:goal top:top at:now buy:NO];
        }
        _buyItem=0;
        return;
    }
    CGFloat w=self.bounds.size.width,h=self.bounds.size.height;
    if(w<=0||h<=0||now-f.pressed>.365)return;
    if(_pane==1&&_state[22]==3&&_state[31]>0&&_state[31]<=30){
        float x=(f.last.x-w*.5)/h,y=f.last.y/h;
        int col=(int)lroundf((x-.050f)/.091f),row=(int)lroundf((y-.235f)/.094f);
        if(row>=0&&row<5&&col>=0&&col<5&&row*5+col<_state[31]){
            _gridGoal=1+row*5+col;_gridLast=0;_gridBudget=11;
            _panelNext=now;_targetUntil=now+2.48;
        }
        return;
    }
    int target=ds2_touch_station_hit(_state,f.last.x,f.last.y,w,h);
    if(!target){_buyItem=0;return;}
    if(page==DS2ChooserPage){
        _chooserGoal=target;_panelNext=now;_targetUntil=now+.9;return;
    }
    [self select:target top:page==DS2ShopPage?_state[34]:0 at:now buy:page==DS2ShopPage&&_state[33]==0];
}
-(void)select:(int)goal top:(int)top at:(CFTimeInterval)now buy:(BOOL)buy{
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
}
-(void)updateFocus:(CFTimeInterval)now{
    if(_focusGoal){
        if(now>=_focusUntil||_focusTicket!=_state[20]||_focusPage!=ds2_touch_page(_state)||
           (_focusPage!=DS2ListPage&&_focusTab!=_state[33])){
            som_focus(NULL,0,0);_focusGoal=0;_takeConfirm=NO;
        }else if(_focusGoal==ds2_touch_focus(_state,_focusPage)&&(_focusPage!=DS2ShopPage||_focusTop==_state[34])){
            _focusGoal=0;
            if(_takeConfirm&&_focusPage==DS2ShopPage&&_focusTab==0)[self pulse:DS2A duration:.094];
            _takeConfirm=NO;
        }
    }
    if(_gridGoal&&now>=_panelNext){
        int at=_state[30],limit=_state[31];
        if(now>=_targetUntil||_pane!=1||_subpage!=3||at==_gridGoal||at< -4||at>limit||
           limit>30||_gridGoal>limit||_gridBudget<=0)_gridGoal=0;
        else if(at!=0&&at!=_gridLast){
            _gridLast=at;_gridBudget--;
            int a=at-1,b=_gridGoal-1;
            unsigned direction;
            if(at<0)direction=DS2Right;
            else if(a/5!=b/5&&(b/5)*5+a%5<limit)direction=b>a?DS2Down:DS2Up;
            else direction=b%5>a%5?DS2Right:DS2Left;
            [self pulse:direction duration:.076];_panelNext=now+.181;
        }
    }
    if(_targetTab>=0&&now>=_panelNext){
        int page=ds2_touch_page(_state);
        if(now>=_targetUntil||_state[33]<0||_state[33]>2||!(page==DS2ShopPage||page==DS2ChooserPage))_targetTab=-1;
        else if(_targetTab==_state[33]){
            _targetTab=-1;
            if(page==DS2ChooserPage)[self pulse:DS2A duration:.094];
        }else {
            BOOL right=_targetTab>_state[33];
            [self pulse:page==DS2ShopPage?(right?DS2RB:DS2LB):(right?DS2Right:DS2Left) duration:.085];
            _panelNext=now+.21;
        }
    }
    if(_chooserGoal&&now>=_panelNext){
        int at=ds2_touch_focus(_state,ds2_touch_page(_state));
        if(at==_chooserGoal||!at||now>=_targetUntil)_chooserGoal=0;
        else{[self pulse:at<_chooserGoal?DS2Right:DS2Left duration:.076];_panelNext=now+.205;}
    }
}
@end

DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv){
    return [[DS2CompactPad alloc] initWithFrame:frame dv:dv];
}
