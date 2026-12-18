"""Build an isolated controller-only delta against the verified iOS I2b LC host."""
from pathlib import Path
import sys, re, hashlib, json, plistlib, tarfile
P=Path(__file__).resolve().parent
R=P.parents[2]
old=R/'work/build/r34/i2b'
ios=old/'delta/ios'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def once(s,x,y):
    assert s.count(x)==1,x
    return s.replace(x,y)
def read(p):return p.read_text(encoding='utf8')
def stage(label):
    assert re.fullmatch('[a-z0-9-]+',label)
    out=R/'work/build/dev-046'/label
    d=out/'delta'
    d.mkdir(parents=True,exist_ok=False)
    def put(name,s):
        f=d/name
        f.parent.mkdir(parents=True,exist_ok=True)
        if isinstance(s,bytes):f.write_bytes(s)
        else:f.write_text(s,encoding='utf8',newline='\n')
    pinned=json.loads((old/'mac-out/i2-files.json').read_bytes())
    for name in ['ios_main.m','DS2Preferences.m','ds2-settings.json','Info.plist','build_ipa.py']:
        assert pinned['ios/'+name]==sha(ios/name)
    ip=R/'work/build/ios-r1/host-src/host/input.c'
    assert sha(ip)=='3ef18c4d7b6212efaca70e2c967004eef3d10c741f0f55dda03679f84e5a8e85'
    put('ios/host/input.c',read(ip)+'''
// Use the same slot-zero arbitration and short-trigger latch as a native controller.
int ds2_physical(int present,uint32_t b,uint32_t lt,uint32_t rt,int lx,int ly,int rx,int ry){
    int shown=pad_set(present,b,lt,rt,lx,ly,rx,ry);
    if(!present){
        pthread_mutex_lock(&input_lock);
        pad_pressed=0; pad_left_peak=pad_right_peak=0;
        pthread_mutex_unlock(&input_lock);
    }
    return shown;
}
''')
    pl=plistlib.loads((ios/'Info.plist').read_bytes())
    assert pl['CFBundleVersion']=='3' and pl['CFBundleIdentifier']=='io.github.ds2port.ios.lc'
    pl.update(CFBundleShortVersionString='0.2.24',CFBundleVersion='4',GCSupportsControllerUserInteraction=True,
              GCSupportedGameControllers=[{'ProfileName':'ExtendedGamepad'}])
    put('ios/Info.plist',plistlib.dumps(pl))
    b=once(read(ios/'build_ipa.py'),"'UniformTypeIdentifiers'","'UniformTypeIdentifiers','GameController'")
    put('ios/build_ipa.py',b.replace('-I2','-I3').replace('0.2.14','0.2.24'))
    o=json.loads((ios/'ds2-settings.json').read_bytes())
    m=next(f for f in o['items'] if f['id']=='mode')
    assert m['values']==[0,1,2]
    m['values'].insert(1,5);m['labels'].insert(1,'纯手柄')
    m['note']='使用实体手柄后自动隐藏触控。纯手柄始终隐藏虚拟按键。隐藏时双指在画面内按住 1.2 秒，可恢复触屏或结束本局。'
    put('ios/ds2-settings.json',json.dumps(o,ensure_ascii=False,indent=1)+'\n')
    s=read(ios/'DS2Preferences.m').replace('0.2.14 · I2','0.2.24 · I3')
    s=once(s,'BOOL DS2Prepare(DS2Packs *p){','BOOL DS2ControllerOnly(void){return [preferences(NO)[@"mode"] intValue]==5;}\nBOOL DS2Prepare(DS2Packs *p){')
    s=once(s,'    if(!r34_apply(v,n))return NO;','    if(v[R34_mode]==5)v[R34_mode]=0; // Native schema unchanged.\n    if(!r34_apply(v,n))return NO;')
    s=once(s,'cell.detailTextLabel.text=_page==0?nil:f[@"note"];','cell.detailTextLabel.text=_page==0&&![f[@"id"] isEqual:@"mode"]?nil:f[@"note"];')
    put('ios/DS2Preferences.m',s)
    s=read(ios/'ios_main.m').replace('0.2.14','0.2.24').replace('I2','I3')
    s=once(s,'@interface DS2Launcher:',read(P/'DS2Hardware.inc')+'\n@interface DS2Launcher:')
    s=once(s,'    DS2Pad *_pad;','    DS2Pad *_pad;\n    DS2Hardware *_hardware;\n    BOOL _controllerMenu;')
    s=once(s,'-(void)launch{',read(P/'ControllerMenu.inc')+'\n-(void)launch{')
    s=once(s,'    [self.view addSubview:_pad];','''    [self.view addSubview:_pad];
    _hardware=[DS2Hardware new];[_hardware start:_pad only:DS2ControllerOnly()];
    _screen.multipleTouchEnabled=YES;
    UILongPressGestureRecognizer *menu=[[UILongPressGestureRecognizer alloc] initWithTarget:self action:@selector(controllerMenu:)];
    menu.minimumPressDuration=1.2;menu.numberOfTouchesRequired=2;menu.allowableMovement=28;
    [_screen addGestureRecognizer:menu];''')
    s=once(s,'        [_pad reset];ios_running(0);','        [_hardware suspend];[_pad reset];ios_running(0);')
    s=once(s,'        ios_audio_foreground(YES);[_pad setNeedsLayout];ios_running(1);','        if(!_controllerMenu){[_hardware resume];ios_audio_foreground(YES);[_pad setNeedsLayout];ios_running(1);}')
    s=once(s,'    _ended=YES;_playing=NO;','    _ended=YES;_playing=NO;[_hardware end];_hardware=nil;[_pad reset];\n    if(_controllerMenu)[self dismissViewControllerAnimated:NO completion:nil];')
    put('ios/ios_main.m',s)
    sim=read(R/'work/r34/sim_i2.py').replace('sim-i2','sim-i3').replace('i2probe','i3probe')
    sim=once(sim,'    write(path,ui)','    write(path,ui+"\\n"+'+repr(read(P/'Probe46.inc'))+')')
    sim=once(sim,'            all.state[@"fxaa"]=@0;', '            all.state[@"mode"]=@5;all.state[@"fxaa"]=@0;')
    sim=once(sim,'                            DS2Packs p={0};','''                            extern BOOL testController46(void),DS2ControllerOnly(void);
                            DS2Packs p={0};''')
    sim=once(sim,'if(!DS2Prepare(&p)||','if(!DS2Prepare(&p)||!DS2ControllerOnly()||r34_get(R34_mode)!=0||!testController46()||')
    sim=once(sim,'PASS quick/all','PASS physical profile, snapshot to XInput slot 0, sticks, triggers, disconnect, quick/all')
    put('sim_i3.py',sim)
    files=sorted(f for f in d.rglob('*') if f.is_file())
    hashes={f.relative_to(d).as_posix():sha(f) for f in files}
    put('i3-files.json',json.dumps(hashes,indent=2)+'\n')
    tar=out/'ds2-i3-delta.tar.gz'
    with tarfile.open(tar,'w:gz') as z:
        for f in files+[d/'i3-files.json']:z.add(f,arcname=f.relative_to(d).as_posix())
    print(tar,tar.stat().st_size,sha(tar))
if __name__=='__main__':stage(sys.argv[1])
