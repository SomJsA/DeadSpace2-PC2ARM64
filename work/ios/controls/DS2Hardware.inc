// Included by ios_main.m, where DS2Pad and the native XInput bridge are available.
#import <GameController/GameController.h>
#import <math.h>
extern int ds2_physical(int,uint32_t,uint32_t,uint32_t,int,int,int,int);
extern BOOL DS2ControllerOnly(void);
typedef struct { int bits,lt,rt,lx,ly,rx,ry; } DS2HardwareState;
static int DS2Axis(float x){
    if(!isfinite(x)||fabsf(x)<.08f)return 0;
    return (int)lroundf(fmaxf(-1,fminf(x,1))*32767.f);
}
static int DS2Trigger(float t){return !isfinite(t)||t<.025f?0:(int)lroundf(fminf(t,1)*255);}
static DS2HardwareState DS2ReadHardware(GCExtendedGamepad *g){
    int b=(g.dpad.up.pressed?1:0)|(g.dpad.down.pressed?2:0)|(g.dpad.left.pressed?4:0)|(g.dpad.right.pressed?8:0)
        |(g.buttonMenu.pressed?16:0)|(g.buttonOptions.pressed?32:0)
        |(g.leftThumbstickButton.pressed?64:0)|(g.rightThumbstickButton.pressed?128:0)
        |(g.leftShoulder.pressed?256:0)|(g.rightShoulder.pressed?512:0)
        |(g.buttonA.pressed?4096:0)|(g.buttonB.pressed?8192:0)
        |(g.buttonX.pressed?16384:0)|(g.buttonY.pressed?32768:0);
    return (DS2HardwareState){b,DS2Trigger(g.leftTrigger.value),DS2Trigger(g.rightTrigger.value),
        DS2Axis(g.leftThumbstick.xAxis.value),DS2Axis(g.leftThumbstick.yAxis.value),
        DS2Axis(g.rightThumbstick.xAxis.value),DS2Axis(g.rightThumbstick.yAxis.value)};
}
@interface DS2Hardware:NSObject
@property(nonatomic,weak) DS2Pad *overlay;
@property(nonatomic,strong) GCController *selected;
@property(nonatomic) BOOL exclusive,running,driving;
-(void)start:(DS2Pad*)pad only:(BOOL)only;
-(void)suspend;
-(void)resume;
-(void)end;
@end
@implementation DS2Hardware
-(void)send:(GCExtendedGamepad*)g {
    if(!_running||!g||_selected.extendedGamepad!=g)return;
    DS2HardwareState s=DS2ReadHardware(g);
    if(!_driving){
        if(!_exclusive && !s.bits && !s.lt && !s.rt && MAX(MAX(abs(s.lx),abs(s.ly)),MAX(abs(s.rx),abs(s.ry)))<7200)return;
        [_overlay reset];_overlay.hidden=YES;_driving=YES;
        ios_trace("[controller46] XInput slot 0 active overlay=0");
    }
    ds2_physical(1,s.bits,s.lt,s.rt,s.lx,s.ly,s.rx,s.ry);
}
-(void)releasePad {
    _selected.extendedGamepad.valueChangedHandler=nil;_selected=nil;
    if(_driving)ds2_physical(0,0,0,0,0,0,0,0);
    _driving=NO;_overlay.hidden=_exclusive;
}
-(void)attach:(GCController *)device {
    if(!device.extendedGamepad||_selected||!_running)return;
    _selected=device;
    device.handlerQueue=dispatch_get_main_queue();
    __weak DS2Hardware *weakSelf=self;
    device.extendedGamepad.valueChangedHandler=^(GCExtendedGamepad *g,GCControllerElement *element){
        [weakSelf send:g];
    };
    [self send:device.extendedGamepad];
    ios_trace("[controller46] extended controller connected");
}
-(void)changed:(NSNotification*)note {
    GCController *c=note.object;
    BOOL removing=[note.name isEqualToString:GCControllerDidDisconnectNotification];
    dispatch_async(dispatch_get_main_queue(),^{
        if(!self.running)return;
        if(removing&&self.selected==c){
            [self releasePad];ios_trace("[controller46] released disconnected controller");
        }
        for(GCController *next in GCController.controllers)if(!removing||next!=c)[self attach:next];
    });
}
-(void)start:(DS2Pad*)pad only:(BOOL)only {
    _overlay=pad;_exclusive=only;pad.hidden=only;
    NSNotificationCenter *nc=NSNotificationCenter.defaultCenter;
    [nc addObserver:self selector:@selector(changed:) name:GCControllerDidConnectNotification object:nil];
    [nc addObserver:self selector:@selector(changed:) name:GCControllerDidDisconnectNotification object:nil];
    ios_trace("[controller46] exclusive=%d overlay=%d",only,!pad.hidden);
    [self resume];
}
-(void)suspend{_running=NO;[self releasePad];}
-(void)resume{_running=YES;for(GCController *c in GCController.controllers)[self attach:c];}
-(void)end{[NSNotificationCenter.defaultCenter removeObserver:self];[self suspend];}
@end
