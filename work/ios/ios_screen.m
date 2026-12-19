#import "ios_ui.h"
#import <OpenGLES/EAGL.h>
#import <OpenGLES/ES3/gl.h>
#import "ios_motion.h"

static EAGLContext *context;
static CAEAGLLayer *surface;
static GLuint target,color;
static GLint width,height;
static unsigned frames;
static _Atomic unsigned revision;
static unsigned boundRevision;
void ios_set_layer(CAEAGLLayer *layer) {surface=layer;atomic_fetch_add(&revision,1);}
int ios_has_context(void){ return context!=nil && EAGLContext.currentContext==context; }
static BOOL bindLayer(void){
    GLuint draw=0,read=0;
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,(GLint *)&draw);
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,(GLint *)&read);
    glBindFramebuffer(GL_FRAMEBUFFER,target);
    glBindRenderbuffer(GL_RENDERBUFFER,color);
    if(![context renderbufferStorage:GL_RENDERBUFFER fromDrawable:surface]) return NO;
    glGetRenderbufferParameteriv(GL_RENDERBUFFER,GL_RENDERBUFFER_WIDTH,&width);
    glGetRenderbufferParameteriv(GL_RENDERBUFFER,GL_RENDERBUFFER_HEIGHT,&height);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_RENDERBUFFER,color);
    GLenum status=glCheckFramebufferStatus(GL_FRAMEBUFFER);
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,draw);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
    ios_trace("[display] ES3 drawable=%dx%d status=%x",width,height,(unsigned)status);
    return width>0&&height>0&&status==GL_FRAMEBUFFER_COMPLETE;
}
/* A sampled ES3 float texture is not necessarily a valid color attachment.
 * Test the real depth + color pairing before the renderer caches any bindings.
 * Preserve float32 on supporting GPUs. The guest still sees its original D3D
 * format, swizzle, pitch and bytes for anything that isn't an RT. */
static const GLenum ds2Float32Targets[3]={GL_R32F,GL_RG32F,GL_RGBA32F};
static const GLenum ds2Float16Targets[3]={GL_R16F,GL_RG16F,GL_RGBA16F};
static GLenum ds2SelectedTargets[2][3];
static BOOL attachmentWorks(GLenum storage) {
    GLuint texture=0;
    glGenTextures(1,&texture);
    glBindTexture(GL_TEXTURE_2D,texture);
    glTexStorage2D(GL_TEXTURE_2D,1,storage,4,4);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,texture,0);
    GLenum status=glCheckFramebufferStatus(GL_FRAMEBUFFER);
    GLenum result=glGetError();
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,0,0);
    glDeleteTextures(1,&texture);
    return status==GL_FRAMEBUFFER_COMPLETE && result==GL_NO_ERROR;
}
static BOOL probeTargets(void) {
    GLint savedDraw=0,savedRead=0,savedTex=0;
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&savedDraw);
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&savedRead);
    glGetIntegerv(GL_TEXTURE_BINDING_2D,&savedTex);
    GLuint fb=0,ds=0;
    glGenFramebuffers(1,&fb);
    glBindFramebuffer(GL_FRAMEBUFFER,fb);
    glGenTextures(1,&ds);
    glBindTexture(GL_TEXTURE_2D,ds);
    glTexStorage2D(GL_TEXTURE_2D,1,GL_DEPTH24_STENCIL8,4,4);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_DEPTH_STENCIL_ATTACHMENT,GL_TEXTURE_2D,ds,0);
    BOOL ok=attachmentWorks(GL_RGBA8);
    for(int i=2;i>=0;i--){
        GLenum alternate=i==2?GL_RGBA8:ds2SelectedTargets[0][2];
        ds2SelectedTargets[0][i]=attachmentWorks(ds2Float16Targets[i])?ds2Float16Targets[i]:alternate;
        ds2SelectedTargets[1][i]=attachmentWorks(ds2Float32Targets[i])?ds2Float32Targets[i]:ds2SelectedTargets[0][i];
    }
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,savedDraw);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,savedRead);
    glBindTexture(GL_TEXTURE_2D,savedTex);
    glDeleteFramebuffers(1,&fb);
    glDeleteTextures(1,&ds);
    ios_trace("[display] D24S8=%d float targets R/RG/RGBA 16=%04x,%04x,%04x 32=%04x,%04x,%04x",
        ok,ds2SelectedTargets[0][0],ds2SelectedTargets[0][1],ds2SelectedTargets[0][2],ds2SelectedTargets[1][0],ds2SelectedTargets[1][1],ds2SelectedTargets[1][2]);
    return ok;
}
uint32_t ios_target_format(uint32_t input) {
    for(int k=0;k<3;k++) {
        if(input==ds2Float32Targets[k]) return ds2SelectedTargets[1][k]?:input;
        if(input==ds2Float16Targets[k]) return ds2SelectedTargets[0][k]?:input;
    }
    return input;
}
int ios_open_surface(void){
    @autoreleasepool {
        context=[[EAGLContext alloc] initWithAPI:kEAGLRenderingAPIOpenGLES3];
        if(!context||!surface||![EAGLContext setCurrentContext:context])return 0;
        glGenFramebuffers(1,&target);
        glGenRenderbuffers(1,&color);
        boundRevision=atomic_load(&revision);
        return bindLayer()&&probeTargets();
    }
}
uint32_t ios_framebuffer(int *w,int *h){
    @autoreleasepool {
        unsigned r=atomic_load(&revision);
        if(r!=boundRevision && bindLayer()) boundRevision=r;
        *w=width;*h=height;
        return target;
    }
}
void ios_present(void){
    @autoreleasepool {
        // Alpha in the D3D back buffer belongs to the game effects. The final
        // UIKit window is opaque. Do not change the game's source data.
        glColorMask(GL_FALSE,GL_FALSE,GL_FALSE,GL_TRUE);
        glClearColor(0,0,0,1);
        glClear(GL_COLOR_BUFFER_BIT);
        glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
        if((frames==55||frames==159||frames==539)&&width>32&&height>32){
            GLint read=0;
            glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&read);
            glBindFramebuffer(GL_READ_FRAMEBUFFER,target);
            glReadBuffer(GL_COLOR_ATTACHMENT0);
            GLubyte px[16*16*4]={0};
            glReadPixels(width/2-8,height/2-8,16,16,GL_RGBA,GL_UNSIGNED_BYTE,px);
            unsigned peak=0;
            for(int k=0;k<sizeof(px);++k)if((k%4)!=3 && px[k]>peak)peak=px[k];
            GLenum status=glGetError();
            glBindFramebuffer(GL_READ_FRAMEBUFFER,read);
            ios_trace("[display] frame=%u centerRGBMax=%u gl=%04x",frames+1,peak,status);
        }
        glBindRenderbuffer(GL_RENDERBUFFER,color);
        if([context presentRenderbuffer:GL_RENDERBUFFER]){
            if(++frames==1) {
                ios_trace("[display] first present");
                dispatch_async(dispatch_get_main_queue(),^{ios_first_frame();});
            } else if (frames==60 || frames%1800==0) ios_trace("[display] present=%u",frames);
        }else if(!(frames%60)) ios_trace("[display] present failed");
    }
}
@implementation DS2Surface
+(Class)layerClass {return CAEAGLLayer.class;}
-(instancetype)initWithFrame:(CGRect)frame {
    if((self=[super initWithFrame:frame])){
        self.opaque=YES;
        self.contentScaleFactor=MIN(2.0,UIScreen.mainScreen.scale);
        CAEAGLLayer *layer=(CAEAGLLayer *)self.layer;
        layer.opaque=YES;
        layer.drawableProperties=@{kEAGLDrawablePropertyRetainedBacking:@NO,
            kEAGLDrawablePropertyColorFormat:kEAGLColorFormatRGBA8};
    }return self;
}
-(void)layoutSubviews { [super layoutSubviews]; atomic_fetch_add(&revision,1); }
@end

enum { MOVE=-1,LOOK=-2,HIDE=-3,SOUND=-4,LT=0x10000,RT=0x20000 };
@interface DS2Contact:NSObject
@property(nonatomic) CGPoint anchor,point;
@property(nonatomic) NSInteger code;
@end
@implementation DS2Contact
@end
static BOOL DS2EnglishTouchLabels(void) {
    NSString *language = NSLocale.preferredLanguages.firstObject.lowercaseString;
    return language.length > 0 && ![language hasPrefix:@"zh"];
}
static NSString *DS2TouchText(NSString *zh, NSString *en) {
    return DS2EnglishTouchLabels() ? en : zh;
}

@implementation DS2Pad {
    NSMapTable<UITouch*,DS2Contact*> *_touches;
    NSMutableArray<UILabel*> *_keys;
    CGFloat _unit;
    DS2Motion _move;
    BOOL _hiddenKeys;
    CGRect _layoutBounds;
    UIEdgeInsets _layoutInsets;
}
-(instancetype)initWithFrame:(CGRect)frame {
    if((self=[super initWithFrame:frame])){
        self.multipleTouchEnabled=YES;
        self.opaque=NO;
        self.backgroundColor=UIColor.clearColor;
        _touches=[NSMapTable strongToStrongObjectsMapTable];
        _keys=[NSMutableArray array];
    }return self;
}
-(void)key:(NSString*)title code:(NSInteger)code x:(CGFloat)x y:(CGFloat)y w:(CGFloat)w{
    UILabel *k=[UILabel new];
    k.tag=code;k.text=title;k.textAlignment=NSTextAlignmentCenter;
    k.font=[UIFont systemFontOfSize:MIN(20,_unit*.35) weight:UIFontWeightSemibold];
    k.adjustsFontSizeToFitWidth=YES;
    k.textColor=[UIColor colorWithWhite:1 alpha:.88];
    k.layer.cornerRadius=_unit*(w>1.2?.28:.47);k.clipsToBounds=YES;
    k.layer.borderWidth=.75;k.layer.borderColor=[UIColor colorWithWhite:1 alpha:.4].CGColor;
    k.frame=CGRectMake(self.safeAreaInsets.left+(x-w*.5)*_unit,self.safeAreaInsets.top+(y-.47)*_unit,w*_unit,.94*_unit);
    [_keys addObject:k];[self addSubview:k];
}
-(void)layoutSubviews {
    [super layoutSubviews];
    CGRect bounds=self.bounds;
    UIEdgeInsets insets=self.safeAreaInsets;
    if(!CGRectEqualToRect(bounds,_layoutBounds)||!UIEdgeInsetsEqualToEdgeInsets(insets,_layoutInsets)){
        [self reset];
        _layoutBounds=bounds;
        _layoutInsets=insets;
    }
    for(UILabel *k in _keys) [k removeFromSuperview];
    [_keys removeAllObjects];
    CGRect rect=UIEdgeInsetsInsetRect(bounds,insets);
    _unit=MIN(64,MIN(rect.size.height/8.2,rect.size.width/15.0));
    if(_unit<1)return;
    CGFloat w=rect.size.width/_unit,h=rect.size.height/_unit;
    [self key:_hiddenKeys?DS2TouchText(@"按键",@"Buttons"):DS2TouchText(@"隐藏",@"Hide") code:HIDE x:w-1 y:.75 w:1.5];
    if(!_hiddenKeys){
        [self key:DS2TouchText(@"声音",@"Audio") code:SOUND x:w-2.75 y:.75 w:1.5];
        [self key:@"Back" code:32 x:w/2-1 y:.75 w:1.75];
        [self key:@"Start" code:16 x:w/2+1 y:.75 w:1.75];
        for(int i=0;i<4;i++) [self key:@[@"◀",@"▲",@"▼",@"▶"][i] code:(int[]){4,1,2,8}[i] x:.85+1.14*i y:.75 w:1];
        [self key:@"LT" code:LT x:1.1 y:2 w:1.64];
        [self key:@"LB" code:0x100 x:2.91 y:2 w:1.64];
        [self key:@"L3" code:64 x:4.5 y:2 w:1.18];
        [self key:@"RT" code:RT x:w-1.1 y:2 w:1.64];
        [self key:@"RB" code:0x200 x:w-2.91 y:2 w:1.64];
        [self key:@"R3" code:128 x:w-4.5 y:2 w:1.18];
        CGFloat x=w-2.1,y=h-2.1;
        [self key:self.invert?@"X":@"Y" code:self.invert?0x4000:0x8000 x:x y:y-1.12 w:1];
        [self key:self.invert?@"Y":@"X" code:self.invert?0x8000:0x4000 x:x-1.12 y:y w:1];
        [self key:self.invert?@"A":@"B" code:self.invert?0x1000:0x2000 x:x+1.12 y:y w:1];
        [self key:self.invert?@"B":@"A" code:self.invert?0x2000:0x1000 x:x y:y+1.12 w:1];
    }
    [self publish];
}
-(void)publish{
    float dx=0,dy=0; int mask=0;
    for(DS2Contact *f in _touches.objectEnumerator) {
        if(f.code>0)mask|=(int)f.code;
        if(f.code==MOVE&&_unit>0){
            dx=(f.point.x-f.anchor.x)/_unit;dy=(f.anchor.y-f.point.y)/_unit;
        }
    }
    _move=ds2_stick(dx,dy,_move.sprint);
    if(_move.sprint)mask|=0x100;
    void_input_touchpad_set(1,mask&65535,(mask&LT)?255:0,(mask&RT)?255:0,_move.x,_move.y,0,0);
    for(UILabel *k in _keys) k.backgroundColor=(k.tag>0&&(k.tag&mask))?
        [UIColor colorWithRed:.08 green:.57 blue:.68 alpha:.78]:[UIColor colorWithWhite:.07 alpha:.33];
}
-(void)touchesBegan:(NSSet<UITouch*>*)touches withEvent:(UIEvent *)event{
    // Handle a visibility change before accepting any contacts in this batch.
    // Old held controls and pending swipe input belong to the previous layout.
    for(UILabel *key in _keys){
        if(key.tag!=HIDE)continue;
        for(UITouch *touch in touches){
            if(!CGRectContainsPoint(key.frame,[touch locationInView:self]))continue;
            [self reset];
            _hiddenKeys=!_hiddenKeys;
            [self setNeedsLayout];
            [self layoutIfNeeded];
            return;
        }
    }
    for(UITouch *touch in touches){
        CGPoint p=[touch locationInView:self]; NSInteger code=0;
        for(UILabel *k in _keys)if(CGRectContainsPoint(k.frame,p)){code=k.tag;break;}
        if(code==SOUND){ios_audio_manual_resume();continue;}
        if(!code){
            code=p.x<CGRectGetMidX(self.bounds)?MOVE:LOOK;
            for(DS2Contact *old in _touches.objectEnumerator) if(old.code==code){code=0;break;}
            if(!code)continue;
        }
        DS2Contact *f=[DS2Contact new];f.code=code;f.anchor=f.point=p;
        [_touches setObject:f forKey:touch];
    }
    [self publish];
}
-(void)motion:(NSSet<UITouch*>*)touches finish:(BOOL)end{
    for(UITouch *t in touches){
        DS2Contact *f=[_touches objectForKey:t];if(!f)continue;
        CGPoint p=[t locationInView:self];
        if(f.code==LOOK && t.phase!=UITouchPhaseCancelled && !CGPointEqualToPoint(p,f.point)){
            CGFloat h=MAX(1,self.bounds.size.height);
            ios_swipe(2.0f*(p.x-f.point.x)/h,2.0f*(f.point.y-p.y)/h);
        }
        f.point=p;if(end)[_touches removeObjectForKey:t];
    }
    [self publish];
}
-(void)touchesMoved:(NSSet<UITouch*>*)t withEvent:(UIEvent *)e{[self motion:t finish:NO];}
-(void)touchesEnded:(NSSet<UITouch*>*)t withEvent:(UIEvent *)e{[self motion:t finish:YES];}
-(void)touchesCancelled:(NSSet<UITouch*>*)touches withEvent:(UIEvent *)event{
    for(UITouch *touch in touches)[_touches removeObjectForKey:touch];
    [self publish];
}
-(void)reset{[_touches removeAllObjects];_move=(DS2Motion){0};void_input_touchpad_set(0,0,0,0,0,0,0,0);}
@end
