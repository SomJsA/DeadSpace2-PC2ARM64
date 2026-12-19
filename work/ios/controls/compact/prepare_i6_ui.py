"""Stage the iOS compact controls development build on top of I5."""
from pathlib import Path
import hashlib
import json
import plistlib
import sys
import tarfile

ROOT=Path("F:/DS2-Android-DSH")
BASE=ROOT/"work/build/dev-046/i4/delta/ios"
PROFILE=ROOT/"work/build/d77/t1/src"
NAMES=("somjs","dv")

def change(text,old,new):
    if text.count(old)!=1:
        raise ValueError(f"Anchor changed: {old!r}")
    return text.replace(old,new)

def stage(source,out,i5):
    # I5 is the version-bearing baseline; inherited assets are unchanged.
    folder=out/"delta/ios"
    folder.mkdir(parents=True)
    for file in ("DS2CompactPad.m","DS2TouchPolicy.h","DS2TouchProfile.h","DS2TouchProfile.m","DS2TouchMeter.h","DS2TouchMeter.c"):
        (folder/file).write_bytes((source/file).read_bytes())
    p="ios_screen.m"
    text=(i5/p).read_text(encoding="utf-8")
    text=change(text,"@implementation DS2Pad {","@implementation DS2Pad {")
    start="-(void)layoutSubviews {\n    [super layoutSubviews];\n    CGRect bounds=self.bounds;"
    text=change(text,start,"-(BOOL)showsVirtualPad{return YES;}\n"+start)
    line="    [_keys removeAllObjects];"
    text=change(text,line,line+"\n    if(![self showsVirtualPad])return;")
    (folder/p).write_text(text,encoding="utf-8")
    p="ios_main.m"
    text=(i5/p).read_text(encoding="utf-8")
    text=change(text,"extern BOOL DS2ControllerOnly(void);","""extern BOOL DS2ControllerOnly(void);
extern NSInteger DS2SelectedControlMode(void);
extern DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv);""")
    text=change(text,"    _pad=[[DS2Pad alloc] initWithFrame:self.view.bounds];_pad.invert=_packs.invert;","""    NSInteger controlMode=DS2SelectedControlMode();
    _pad=(controlMode==3||controlMode==4)?DS2CreateCompactPad(self.view.bounds,controlMode==4):
        [[DS2Pad alloc] initWithFrame:self.view.bounds];
    _pad.invert=_packs.invert;""")
    text=text.replace("I5","I6").replace("0.2.26","0.2.27")
    (folder/p).write_text(text,encoding="utf-8")
    p="DS2Preferences.m"
    text=(i5/p).read_text(encoding="utf-8")
    text=change(text,"BOOL DS2ControllerOnly(void){return [preferences(NO)[@\"mode\"] intValue]==5;}", """
NSInteger DS2SelectedControlMode(void){return [preferences(NO)[@"mode"] integerValue];}
BOOL DS2ControllerOnly(void){return DS2SelectedControlMode()==5;}
""".strip())
    text=change(text,"    if(v[R34_mode]==5)v[R34_mode]=0; // Native schema unchanged.",
                "    if(v[R34_mode]>=3)v[R34_mode]=0; // UIKit owns the touch layouts.")
    text=text.replace("I5","I6").replace("0.2.26","0.2.27")
    (folder/p).write_text(text,encoding="utf-8")
    config=json.loads((BASE/"ds2-settings.json").read_bytes())
    mode=next(row for row in config["items"] if row["id"]=="mode")
    assert mode["values"]==[0,5,1,2]
    mode["values"]=[3,4,0,5,1,2]
    mode["labels"]=["SomJs 小巧思","DV 机小巧思",*mode["labels"]]
    mode["note"]="可选两套小巧思或原虚拟手柄。实体手柄接管后隐藏触控，双指长按可恢复触屏。"
    (folder/"ds2-settings.json").write_text(json.dumps(config,ensure_ascii=False,indent=1)+"\n",encoding="utf-8")
    pl=plistlib.loads((i5/"Info.plist").read_bytes())
    assert pl["CFBundleVersion"]=="6"
    pl.update(CFBundleVersion="8",CFBundleShortVersionString="0.2.27")
    (folder/"Info.plist").write_bytes(plistlib.dumps(pl))
    p="DS2Preferences.m"
    text=(folder/p).read_text(encoding="utf-8")
    text=change(text,'#import "DS2Preferences.h"', '#import "DS2Preferences.h"\n#import "DS2TouchProfile.h"')
    text=change(text,'[rows addObject:@[@"全部设置项"]];', '[rows addObject:@[@"全部设置项",@"SomJs 小巧思设置",@"DV 机小巧思设置"]];')
    text=change(text,'        if(p.section!=_rows.count-1)return;','        if(p.section!=_rows.count-1)return;\n        if(_page==0&&p.row>=1){DS2OpenTouchEditor(self,p.row==2);return;}')
    (folder/p).write_text(text,encoding="utf-8")
    p="ios_screen.m"
    text=(folder/p).read_text(encoding="utf-8")
    text=change(text,"    CGFloat _unit;","    CGFloat _unit;\n    BOOL _dualStick;")
    anchor="-(BOOL)showsVirtualPad{return YES;}"
    text=change(text,anchor,anchor+"\n-(void)setDualStick:(BOOL)enabled{_dualStick=enabled;[self reset];}")
    text=change(text,"    float dx=0,dy=0; int mask=0;","    float dx=0,dy=0,rx=0,ry=0; int mask=0;")
    text=change(text,'            dx=(f.point.x-f.anchor.x)/_unit;dy=(f.anchor.y-f.point.y)/_unit;\n        }','            dx=(f.point.x-f.anchor.x)/_unit;dy=(f.anchor.y-f.point.y)/_unit;\n        }\n        if(f.code==LOOK&&_dualStick&&_unit>0){\n            rx=(f.point.x-f.anchor.x)/_unit;ry=(f.anchor.y-f.point.y)/_unit;\n        }')
    text=change(text,"_move.x,_move.y,0,0);","_move.x,_move.y,(int)lroundf(fmaxf(-1,fminf(1,rx))*32767.f),(int)lroundf(fmaxf(-1,fminf(1,ry))*32767.f));")
    text=change(text,"if(f.code==LOOK && t.phase","if(!_dualStick && f.code==LOOK && t.phase")
    text=change(text,'#import "ios_motion.h"','#import "ios_motion.h"\n#import "DS2TouchMeter.h"')
    text=change(text,"        glBindRenderbuffer(GL_RENDERBUFFER,color);\n        if([context presentRenderbuffer:",
                "        ds2_touch_meter_capture(target,width,height);\n        glBindRenderbuffer(GL_RENDERBUFFER,color);\n        if([context presentRenderbuffer:")
    (folder/p).write_text(text,encoding="utf-8")
    p="ios_main.m"
    text=(folder/p).read_text(encoding="utf-8")
    text=change(text,"extern DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv);",'extern DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv);\n@interface DS2Pad (DualStick)\n-(void)setDualStick:(BOOL)enabled;\n@end')
    text=change(text,"    _pad.invert=_packs.invert;","    _pad.invert=_packs.invert;\n    if(controlMode==2)[_pad setDualStick:YES];")
    (folder/p).write_text(text,encoding="utf-8")
    p="build_ipa.py"
    (folder/p).write_text((i5/p).read_text(encoding="utf-8").replace("I5","I6").replace("0.2.26","0.2.27"),encoding="utf-8")
    files={f.relative_to(out/"delta").as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir())}
    manifest=out/"delta/i6-files.json";manifest.write_text(json.dumps(files,indent=2)+"\n",encoding="utf-8")
    tar=out/"ds2-i6-ui-preview.tar.gz"
    with tarfile.open(tar,"w:gz") as archive:
        for name in (*files,"i6-files.json"):
            archive.add(out/"delta"/name,arcname=name)
    print(tar,tar.stat().st_size,hashlib.sha256(tar.read_bytes()).hexdigest())

if __name__=="__main__":
    stage(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
