"""Keep both original candidates and the Android object cache untouched."""
from settings import *
import sys,re,os,zipfile,plistlib,tarfile
sys.path.insert(0,str(ROOT/'work/tools'))
sys.path.insert(0,str(ROOT/'work/ios'))
import ds2_variant as v,build_r33,prepare_host,prepare_aot
G,H=v.G,v.H
def code():
    files,extra=build_r33.make('native-aa3')
    extra.update({'r34_profile.inc':(HERE/'profile.inc').read_bytes(),'r34_schema.h':header().encode()})
    f=H/'files.c'
    s=files[f]
    a='#include "host.h"'
    s=v.change(s,a,a+'\n#include "r34_profile.inc"')
    s=v.change(s,'    int listed = slash && cacheable(parent);','''    int prof=r34_is_profile(data_root,host);
    int listed = !prof && slash && cacheable(parent);''')
    a='    int existed = 0, created = 0, fd = -1;\n    if (oflags & O_CREAT) {'
    s=v.change(s,a,'''    int existed = 0, created = 0, fd = -1;
    if(prof) {
        fd=r34_profile_fd(data_root,(oflags&O_TRUNC)!=0);
        existed=1;
        flags&=~FILE_FLAG_DELETE_ON_CLOSE_;
    } else if (oflags & O_CREAT) {''')
    files[f]=s
    f=H/'d3d9_gl.c'
    s=files[f]
    s=v.change(s,'unsigned ds2_edge_mask(unsigned option,unsigned original) {','''extern unsigned r34_fxaa_enabled(void);
unsigned ds2_edge_mask(unsigned option,unsigned original) {
    option=r34_fxaa_enabled();''')
    files[f]=s
    f=H/'android_main.c'
    s=files[f]
    a=s.index('static ds2_display_plan ds2_selected;')
    b=s.index('\n}',s.index('unsigned ds2_game_dimension(',a))+2
    s=s[:a]+'''#include "r34_schema.h"
extern int r34_apply(const int *,int);
extern int r34_get(int);
extern int r34_start(int,int);
extern unsigned ds2_game_dimension(unsigned,int);
JNIEXPORT jboolean JNICALL PORT_JNI(GameActivity,nativeSettings)(JNIEnv *env,jobject self,jintArray array){
    (void)self;
    if(!array || (*env)->GetArrayLength(env,array)!=R34_N)return JNI_FALSE;
    jint values[R34_N];(*env)->GetIntArrayRegion(env,array,0,R34_N,values);
    if((*env)->ExceptionCheck(env)||!r34_apply(values,R34_N))return JNI_FALSE;
    selected_fps=r34_get(R34_fps);
    return JNI_TRUE;
}'''+s[b:]
    a=s.index('    if (sw>=sh && sh>=480 && sw<=16384)')
    b=s.index('    char render_size[16];',a)
    s=s[:a]+s[b:]
    a='    if (turnip) {\n        char debug_file[1100];'
    s=v.change(s,a,'''    /* Launcher choice wins over diagnostic environment values. */
    if(!r34_start(sw,sh))return EINVAL;
'''+a)
    s=v.change(s,'skip_intro() ? " -nostartupmovies" : ""','r34_get(R34_skip) ? " -nostartupmovies" : ""')
    files[f]=s
    f=G/'functions_0619.c'
    a='    _st[0] *= (double)*(float*)ADDR(0x1B95CD4); /* 0x013CB235: fmul dword ptr [0x1b95cd4] */'
    files[f]=v.change(f.read_text(),a,'''    extern double r34_interval(double,double);
    _st[0] = r34_interval(_st[0],(double)*(float*)ADDR(0x1B95CD4));''')
    # The engine passes the quality record by value (11 booleans + padding + two integers).
    for unit in ('0020','0088'):
        f=G/('functions_'+unit+'.c')
        a='L_0044E080:\n'
        files[f]=v.change(f.read_text(),a,a+'''    { extern void r34_lock_quality(unsigned char *);
      r34_lock_quality((unsigned char *)GPTR(esp+4)); }
''')
    # Keep the renderer, audio and input settings owned by the launcher even when
    # a guest tries to change the in-memory settings map. Other keys pass through.
    for unit in ('0000','0007','0037','0086'):
        f=G/('functions_'+unit+'.c')
        s=f.read_text()
        for addr in ('004486B0','00448760','00448800'):
            a='L_'+addr+':\n'
            if a not in s: continue
            s=v.change(s,a,a+'''    { extern uint32_t r34_locked(const char *,uint32_t);
      if(SMEM32(esp+4)) SMEM32(esp+8)=r34_locked((const char *)GPTR(SMEM32(esp+4)),SMEM32(esp+8)); }
''')
        assert 'r34_locked' in s
        files[f]=s
    return files,extra

def save(path,text):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(text.encode('utf8') if isinstance(text,str) else text)
def apple(label):
    resources()
    files,extra=code()
    stage=BUILD/label/'delta'
    ios=stage/'ios'
    baseline=ROOT/'work/build/ios-r1'
    units=[]
    for f,s in files.items():
        if f.parent==G:
            path=Path('generated/deadspace2')/f.name
            orig=(baseline/'aot-src'/path).read_text(encoding='utf8')
            assert orig==f.read_text(encoding='utf8'),str(f)
            save(stage/path,s)
            units.append(f.stem)
        elif f.name not in ('android_main.c','d3d9_resource.c','d3d9_device.c'):
            # Run the same iOS-specific adaptations used for the Darwin port.
            save(ios/'host'/f.name,prepare_host.edit(f.name,s))
    for name,blob in extra.items():save(ios/'host'/name,blob)
    for f in ASSETS.iterdir():
        if f.is_file():save(ios/f.name,f.read_bytes())
    src=ROOT/'work/ios'
    patch_apple(ios,src)
    plist=plistlib.loads((src/'Info.plist').read_bytes())
    plist.update(CFBundleDisplayName='DS2 LC',CFBundleVersion='3',CFBundleShortVersionString='0.2.14',
                 CFBundleIdentifier='io.github.ds2port.ios.lc',DS2LCSharedData=True)
    save(ios/'Info.plist',plistlib.dumps(plist))
    b=(src/'build_ipa.py').read_text()
    a="for f in Path('.').glob('Icon*.png'):shutil.copyfile(f,app/f.name)"
    b=v.change(b,a,a+"\nfor name in "+repr(sorted(f.name for f in ASSETS.iterdir() if f.is_file()))+":shutil.copyfile(name,app/name)")
    save(ios/'build_ipa.py',b.replace('0.2.12-I1','0.2.14-I2').replace('DS2-iOS-I1','DS2-iOS-I2'))
    record={p.relative_to(stage).as_posix():v.sha(p) for p in stage.rglob('*') if p.is_file()}
    save(stage/'i2-files.json',json.dumps(record,indent=2))
    save(BUILD/label/'aot-units.json',json.dumps(sorted(units)))
    assert len(units)==10,units
    prepare_aot.archive(stage,BUILD/label/'ds2-i2-delta.tar.gz')
    print(len(record),'part(s)',len(units),'AOT')

def android_native(label):
    from concurrent.futures import ThreadPoolExecutor
    files,extras=code()
    d=BUILD/label/'native'
    d.mkdir(parents=True,exist_ok=True)
    assert v.sha(v.APK)=='0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
    rsp=(v.B/'link.rsp').read_text()
    objects=[Path(x.strip('"')) for x in rsp.splitlines()]
    assert len(objects)==v.META['sources']==867
    for o in objects: assert v.sha(o)==json.loads(o.with_suffix('.json').read_text())['object']
    v.OUT=d
    for k,t in extras.items():save(d/k,t)
    with ThreadPoolExecutor(4) as ex:
        for orig,obj in ex.map(v.compile_obj,files.items()):rsp=v.change(rsp,orig.as_posix(),obj.as_posix())
    save(d/'link.rsp',rsp)
    lib=d/'libds2.so'
    v.run(v.CC,'--target=aarch64-linux-android29','-Wl,-z,max-page-size=16384','-shared','-Wl,-z,defs','@'+str(d/'link.rsp'),'-o',lib,'-lm','-ldl','-llog','-landroid','-lEGL','-lGLESv3','-laaudio','-lz')
    binary=lib.read_bytes()
    assert b'[launch34]' in binary and b'GameActivity_nativeSettings' in binary
    assert all(x not in binary for x in [b'DS2_PROBE_',b'r33aa.go',b'[perf32]',b'r32bench.go'])
    save(d/'native.json',json.dumps(dict(lib=v.sha(binary),objects=len(objects),sources={x.name:v.sha(d/x.name)for x in files}),indent=2))
    print('ANDROID NATIVE',len(binary),v.sha(binary))

def patch_apple(ios,src):
    for name in ['DS2Preferences.h','DS2Preferences.m']:
        save(ios/name,(HERE/name).read_bytes())
    t=(src/'ios_main.m').read_text(encoding='utf8')
    a='#import "ios_data.h"'
    t=v.change(t,a,a+'\n#import "DS2Preferences.h"')
    t=v.change(t,'UIButton *_play,*_pick,*_local;','UIButton *_play,*_pick,*_local,*_settings,*_marker,*_about;')
    t=t.replace('0.2.12','0.2.14').replace('I1 LC','I2 LC').replace('I1     ·','I2     ·').replace('DS2 I1 launch','DS2 I2 launch')
    a='    for(UIView *v in @[_tag,_logo,_hint,_title,_summary,_path,_sub,_extra,_pick,_local,_play])[_panel addSubview:v];'
    t=v.change(t,a,'''    _settings=[self button:@"游戏设置" action:@selector(options:) strong:NO];
    _marker=[self button:@"Marker Patch" action:@selector(options:) strong:NO];
    _about=[self button:@"关于" action:@selector(options:) strong:NO];
    _settings.tag=0;_marker.tag=1;_about.tag=2;
    _hint.text=DS2Summary();_hint.numberOfLines=2;
    _hint.adjustsFontSizeToFitWidth=YES;_hint.minimumScaleFactor=.75;
    for(UIView *v in @[_tag,_logo,_hint,_title,_summary,_path,_sub,_extra,_pick,_local,_play,_settings,_marker,_about])[_panel addSubview:v];''')
    a='-(void)viewDidLayoutSubviews{'
    t=v.change(t,a,'''-(void)options:(UIButton*)sender{
    __weak DS2Launcher *weakSelf=self;
    DS2OpenPreferences(self,sender.tag,^{
        DS2Launcher *s=weakSelf;if(!s)return;
        s->_hint.text=DS2Summary();[s.view setNeedsLayout];
        ios_trace("[launch34] saved %s",s->_hint.text.UTF8String);
    });
}
'''+a)
    t=v.change(t,'''    _logo.frame=CGRectMake(0,h*.14,x-12,h*.46);
    _hint.frame=CGRectMake(0,h-84,x-12,80);''','''    CGFloat left=x-18,btn=MIN(46,floor(h*.145)),row=h-btn*2-8;
    _logo.frame=CGRectMake(0,28,left,MAX(45,row-84));
    _hint.frame=CGRectMake(0,row-54,left,49);
    _settings.frame=CGRectMake(0,row,left,btn);
    _marker.frame=CGRectMake(0,h-btn,floor(left*.64)-4,btn);
    _about.frame=CGRectMake(floor(left*.64)+4,h-btn,left-floor(left*.64)-4,btn);''')
    t=v.change(t,'@"Marker Patch 配置（部分支持）":@"游戏目录已就绪"','@"补丁数据已识别 · 以启动器为准":@"游戏目录已就绪"')
    t=v.change(t,'    _launched=_playing=YES;_panel.hidden=YES;_gradient.hidden=YES;', '''    if(!DS2Prepare(&_packs)){_summary.text=@"启动器设置读取失败";return;}
    CGFloat scale=self.view.window.screen.scale?:UIScreen.mainScreen.scale;
    int w=(int)lround(self.view.bounds.size.width*scale),h=(int)lround(self.view.bounds.size.height*scale);
    if(w<h||!r34_start(w,h)){_summary.text=@"请横屏后重新启动";return;}
    _launched=_playing=YES;_panel.hidden=YES;_gradient.hidden=YES;''')
    t=v.change(t,'    [self.view addSubview:_screen];ios_set_layer','    _screen.contentScaleFactor=scale;\n    [self.view addSubview:_screen];ios_set_layer')
    t=v.change(t,'    setenv("VOID_RENDER_WIDTH","1280",1);setenv("VOID_RENDER_HEIGHT","720",1);\n    setenv("VOID_FPS_LIMIT","30",1);','    ')
    t=v.change(t,'    setenv("VOID_COMMAND_LINE",','    if(_packs.skip)setenv("VOID_COMMAND_LINE",')
    a='    NSURL *cache=child('
    t=v.change(t,a,r'''    else setenv("VOID_COMMAND_LINE","\"C:\\Games\\Dead Space 2\\deadspace2.exe\"",1);
'''+a)
    t=v.change(t,'if(self->_active&&!self->_checking&&!self->_launched&&!self->_ended&&','if(self->_active&&!self.presentedViewController&&!self->_checking&&!self->_launched&&!self->_ended&&')
    save(ios/'ios_main.m',t)
    t=(src/'ios_platform.c').read_text(encoding='utf8')
    t=v.change(t,'int void_android_display_size(int *w,int *h){ *w=1280; *h=720; return 1; }','''extern unsigned ds2_game_dimension(unsigned,int);
int void_android_display_size(int *w,int *h){
    *w=(int)ds2_game_dimension(1280,0);*h=(int)ds2_game_dimension(720,1);return 1;
}''')
    save(ios/'ios_platform.c',t)
    t=(src/'ios_screen.m').read_text(encoding='utf8')
    t='#import "DS2Preferences.h"\n'+t
    t=v.change(t,'HIDE=-3,SOUND=-4','HIDE=-3,SOUND=-4,LAYOUT34=-5')
    t=v.change(t,'    BOOL _hiddenKeys;','    BOOL _hiddenKeys,_dual;\n    CGPoint _left34,_right34;')
    t=v.change(t,'        _keys=[NSMutableArray array];','        _keys=[NSMutableArray array];\n        _dual=r34_get(R34_mode)==2;')
    t=v.change(t,'    [_keys addObject:k];','    k.alpha=r34_get(R34_opacity)*.01;\n    [_keys addObject:k];')
    a='        [self key:@"声音"'
    t=v.change(t,a,'''        if(!r34_get(R34_mode))[self key:_dual?@"双杆  ›":@"智能  ›" code:LAYOUT34 x:w*.5 y:2.04 w:2];
        if(_dual){
            _left34=CGPointMake(self.safeAreaInsets.left+2.3*_unit,self.safeAreaInsets.top+(h-2.1)*_unit);
            _right34=CGPointMake(self.safeAreaInsets.left+(w-5.4)*_unit,self.safeAreaInsets.top+(h-2.1)*_unit);
            [self key:@"移动" code:MOVE x:2.3 y:h-2.1 w:2.25];
            [self key:@"视角" code:LOOK x:w-5.4 y:h-2.1 w:2.25];
            for(UILabel *k in _keys)if(k.tag==MOVE||k.tag==LOOK){
                k.bounds=CGRectMake(0,0,_unit*2.25,_unit*2.25);k.layer.cornerRadius=_unit*1.125;
            }
        }
'''+a)
    t=v.change(t,'float dx=0,dy=0; int mask=0;', 'float dx=0,dy=0; int mask=0,rx=0,ry=0;')
    a='        if(f.code==MOVE&&_unit>0){'
    t=v.change(t,a,'''        if(_dual&&f.code==LOOK&&_unit>0){
            double x=(f.point.x-f.anchor.x)/(_unit*1.125),y=(f.anchor.y-f.point.y)/(_unit*1.125);
            double r=MAX(1.0,hypot(x,y));rx=(int)lround(32767*x/r);ry=(int)lround(32767*y/r);
        }
'''+a)
    t=v.change(t,'_move.x,_move.y,0,0);','_move.x,_move.y,rx,ry);')
    t=v.change(t,'        if(code==HIDE){ _hiddenKeys=!_hiddenKeys;', '''        if(code==LAYOUT34){[self reset];_dual=!_dual;[self setNeedsLayout];continue;}
        if(code==HIDE){ [self reset];_hiddenKeys=!_hiddenKeys;''')
    t=v.change(t,'        if(!code){\n            code=p.x','        if(_hiddenKeys)continue;\n        if(!code){\n            if(_dual)continue;\n            code=p.x')
    t=v.change(t,'        [_touches setObject:f forKey:touch];','''        if(_dual&&(code==MOVE||code==LOOK)){
            BOOL held=NO;
            for(DS2Contact *c in _touches.objectEnumerator)if(c.code==code)held=YES;
            if(held)continue;
            f.anchor=code==MOVE?_left34:_right34;
        }
        [_touches setObject:f forKey:touch];''')
    t=v.change(t,'if(f.code==LOOK && t.phase','if(!_dual && f.code==LOOK && t.phase')
    t=v.change(t,'ios_swipe((p.x-f.point.x)/h,(f.point.y-p.y)/h);','CGFloat gain=r34_get(R34_sensitivity)*.01/h;ios_swipe((p.x-f.point.x)*gain,(f.point.y-p.y)*gain);')
    save(ios/'ios_screen.m',t)
