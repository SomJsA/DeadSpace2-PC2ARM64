// This code is appended only in the disposable Simulator build, never to the device binary.
extern int void_input_touch_pad(uint32_t index,uint8_t out[16]);
BOOL testController46(void){
    GCController *c=[GCController controllerWithExtendedGamepad];
    GCExtendedGamepad *g=c.extendedGamepad;
    if(!g)return NO;
    DS2Pad *view=[[DS2Pad alloc] initWithFrame:CGRectMake(0,0,667,375)];
    DS2Hardware *h=[DS2Hardware new];
    h.overlay=view;h.running=YES;
    [h attach:c];
    if(view.hidden)return NO;
    [g.buttonA setValue:1];[g.buttonY setValue:1];
    [g.leftShoulder setValue:1];[g.buttonMenu setValue:1];
    [g.dpad setValueForXAxis:-1 yAxis:0];
    [g.leftTrigger setValue:.5f];[g.rightTrigger setValue:1];
    [g.leftThumbstick setValueForXAxis:.5f yAxis:1];
    [g.rightThumbstick setValueForXAxis:-1 yAxis:-.5f];
    [h send:g];
    uint8_t state[16]={0};
    if(!view.hidden||!void_input_touch_pad(0,state))return NO;
    int16_t axes[4];memcpy(axes,state+8,8);
    ios_trace("[probe46] bits=%02x%02x triggers=%u,%u axes=%d,%d,%d,%d",state[5],state[4],state[6],state[7],axes[0],axes[1],axes[2],axes[3]);
    if(state[4]!=0x14||state[5]!=0x91||state[6]!=128||state[7]!=255||
        axes[0]!=16384||axes[1]!=32767||axes[2]!=-32767||axes[3]!=-16384)return NO;
    [h suspend];
    if(view.hidden||!void_input_touch_pad(0,state))return NO;
    for(int j=4;j<16;j++)if(state[j])return NO;
    h.exclusive=YES;h.running=YES;[h attach:c];[h suspend];
    if(!view.hidden)return NO;
    [h end];return YES;
}
