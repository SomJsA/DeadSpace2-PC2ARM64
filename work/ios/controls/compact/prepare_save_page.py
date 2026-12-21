"""Stage the verified Android save-station fix for the R0.85 iOS build."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
from prepare_mobile_menu_context import edit, replace, sha

BUILD = ROOT / "work/build"
BASE = BUILD / "r09/ios/overlay"
OUT = BUILD / "d85/ios"
HUD_SHA = "3d94765d9d3bbe1cde57a3c4c1044deb4e269818bce1828fb307bba600ea742c"


SAVE_DRAW = '''-(void)paintSaveMenu{
    [self button:TouchSaveHide text:_saveHidden?label(@"按键",@"Show"):label(@"隐藏",@"Hide") x:.935 y:.095 w:1.55];
    if(_saveHidden)return;
    CGContextRef context=UIGraphicsGetCurrentContext();
    CGContextSaveGState(context);
    if(_savePhase==DS2SaveOpening)CGContextSetAlpha(context,.42);
    CGFloat u=_unit,cx=CGRectGetMinX(_safe)+1.95*u,cy=CGRectGetMaxY(_safe)-1.96*u;
    CGPoint center=CGPointMake(cx,cy);
    CGFloat arm=.48*u,end=1.46*u;
    UIBezierPath *cross=[UIBezierPath bezierPath];
    const CGPoint outline[]={{-arm,-end},{arm,-end},{arm,-arm},{end,-arm},{end,arm},{arm,arm},
                             {arm,end},{-arm,end},{-arm,arm},{-end,arm},{-end,-arm},{-arm,-arm}};
    for(unsigned i=0;i<12;i++){
        CGPoint p=CGPointMake(cx+outline[i].x,cy+outline[i].y);
        if(!i)[cross moveToPoint:p];else[cross addLineToPoint:p];
    }
    [cross closePath];
    [[UIColor colorWithRed:.031 green:.11 blue:.145 alpha:.76] setFill];[cross fill];
    [[UIColor colorWithRed:.55 green:.90 blue:.94 alpha:.72] setStroke];
    cross.lineWidth=MAX(.7,.021*u);cross.lineJoinStyle=kCGLineJoinRound;[cross stroke];
    UIBezierPath *circle=[UIBezierPath bezierPathWithOvalInRect:CGRectMake(cx-.18*u,cy-.18*u,.36*u,.36*u)];
    circle.lineWidth=cross.lineWidth;[circle stroke];
    const TouchControl controls[]={TouchPanelUp,TouchPanelDown,TouchPanelLeft,TouchPanelRight};
    const unsigned commands[]={DS2Up,DS2Down,DS2Left,DS2Right};
    const CGPoint offsets[]={{0,-u},{0,u},{-u,0},{u,0}};
    NSArray *titles=@[@"▲",@"▼",@"◀",@"▶"];
    for(unsigned i=0;i<4;i++){
        CGRect rect=CGRectMake(center.x+offsets[i].x-u*.49,center.y+offsets[i].y-u*.49,u*.98,u*.98);
        _targets[_targetCount++]=(TouchTarget){controls[i],rect,commands[i],rect};
        BOOL active=[self owns:controls[i]];
        if(active){[[UIColor colorWithRed:.588 green:.933 blue:.941 alpha:.94] setFill];
            [[UIBezierPath bezierPathWithRoundedRect:CGRectInset(rect,.09*u,.09*u) cornerRadius:.12*u] fill];}
        DS2DrawKeyText(titles[i],CGRectInset(rect,.12*u,.12*u),u*.40,
                       active?[UIColor colorWithRed:.047 green:.149 blue:.18 alpha:1]:UIColor.whiteColor);
    }
    // Match Android's labelled A/B and separate Y below them.
    [self button:TouchPanelCancel command:DS2B text:label(@"取消 B",@"Cancel B") x:.795 y:.75 w:1.65 h:.88];
    [self button:TouchPanelConfirm command:DS2A text:label(@"确认 A",@"Confirm A") x:.925 y:.75 w:1.65 h:.88];
    [self button:TouchPanelDelete command:DS2Y text:label(@"删除 Y",@"Delete Y") x:.86 y:.89 w:2.18 h:.88];
    CGContextRestoreGState(context);
}
'''


def compact(source):
    return edit(source, (
        ("enum { DS2ShowMenu=1 };", "enum { DS2ShowMenu=1, DS2SavePane=-2, DS2SaveOpening=1, DS2SaveReady=2 };"),
        ("TouchReload, TouchStasisKey, TouchStandbyAmmo\n", "TouchReload, TouchStasisKey, TouchStandbyAmmo, TouchPanelDelete, TouchSaveHide\n"),
        ("    unsigned _touchContext;", "    unsigned _touchContext,_savePhase;\n    BOOL _saveHidden,_manualBeforeSave;"),
        ("-(BOOL)showsVirtualPad{return _manual;}", "-(BOOL)showsVirtualPad{return _manual&&!_savePhase;}\n-(unsigned)savePhaseNow{return (ds2_touch_context(-1,_touchContext)>>12)&3u;}"),
        ("    if(self.hidden||!self.window||_manual)return;\n    uint32_t bits=0;", """    if(self.hidden||!self.window||_manual)return;
    unsigned currentSave=[self savePhaseNow];
    if(currentSave!=_savePhase||currentSave==DS2SaveOpening){
        void_input_touchpad_set(1,0,0,0,0,0,0,0);return;
    }
    uint32_t bits=0;"""),
        ("    if(!_dv&&_aim&&_state[2]){", """    if(_savePhase){
        void_input_touchpad_set(1,bits&(DS2Up|DS2Down|DS2Left|DS2Right|DS2A|DS2B|DS2Y),0,0,0,0,0,0);return;
    }
    if(!_dv&&_aim&&_state[2]){"""),
        ("    int pane=(_touchContext&DS2ShowMenu)?-1:rawPane>=0?rawPane:MAX(_pane,0);", """    unsigned savePhase=(_touchContext>>12)&3u;
    BOOL saveChanged=_savePhase!=savePhase;
    BOOL restoreManual=saveChanged&&!savePhase&&_manualBeforeSave;
    if(saveChanged&&savePhase&&!_savePhase){_manualBeforeSave=_manual;_saveHidden=NO;}
    int pane=savePhase?DS2SavePane:(_touchContext&DS2ShowMenu)?-1:rawPane>=0?rawPane:MAX(_pane,0);"""),
        ("    if(_pane!=pane||_subpage!=subpage||_ticket!=ticket||_tab!=tab||_floating!=floating){", "    if(saveChanged||_pane!=pane||_subpage!=subpage||_ticket!=ticket||_tab!=tab||_floating!=floating){"),
        ("        if(_manual){_manual=NO;[self setNeedsLayout];}\n    }\n    if(!_keepingGameplay)", """        if(saveChanged){
            _savePhase=savePhase;
            if(!savePhase){_saveHidden=NO;_manualBeforeSave=NO;}
            _manual=restoreManual;
            [self setNeedsLayout];[self layoutIfNeeded];
        }else if(_manual){_manual=NO;[self setNeedsLayout];}
    }
    if(!_keepingGameplay)"""),
        ("    if(_manual)return;\n    for(unsigned i=0;i<128", "    if(_manual)return;\n    if(_savePhase){[self publishCompact:now];[self setNeedsDisplay];return;}\n    for(unsigned i=0;i<128"),
        ("-(void)paintMenu{", SAVE_DRAW+"-(void)paintMenu{"),
        ("    if(_pane!=0){[self paintMenu];return;}", "    if(_savePhase){[self paintSaveMenu];return;}\n    if(_pane!=0){[self paintMenu];return;}"),
        ("        if(!_keepingGameplay||(_pane==0&&(control==TouchRig||control==TouchPause||control==TouchPad)))return _targets[i];", """        if(_savePhase)return (control==TouchSaveHide||(_savePhase==DS2SaveReady&&!_saveHidden))?_targets[i]:(TouchTarget){.control=TouchNone};
        if(!_keepingGameplay||(_pane==0&&(control==TouchRig||control==TouchPause||control==TouchPad)))return _targets[i];"""),
        ("    if(_keepingGameplay)return (TouchTarget)", "    if(_savePhase)return (TouchTarget){.control=TouchNone};\n    if(_keepingGameplay)return (TouchTarget)"),
        ("-(void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if(_manual)", "-(void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if([self savePhaseNow]!=_savePhase)[self sample];\n    if(_manual)"),
        ("-(void)move:(DS2GestureContact *)f to:(CGPoint)p{\n    CGFloat x=", """-(void)move:(DS2GestureContact *)f to:(CGPoint)p{
    if([self savePhaseNow]!=_savePhase)return;
    CGFloat x="""),
        ("-(void)touchesMoved:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if(_manual)", "-(void)touchesMoved:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if([self savePhaseNow]!=_savePhase)[self sample];\n    if(_manual)"),
        ("-(void)touchesEnded:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if(_manual)", "-(void)touchesEnded:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if([self savePhaseNow]!=_savePhase)[self sample];\n    if(_manual)"),
        ("-(void)touchesCancelled:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if(_manual)", "-(void)touchesCancelled:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event{\n    if([self savePhaseNow]!=_savePhase)[self sample];\n    if(_manual)"),
        ("    if(f.control==TouchMove){_move=(DS2Motion){0};return;}\n    double hold=now-f.pressed;", """    unsigned savePhase=[self savePhaseNow];
    if(savePhase!=_savePhase)return;
    if(_savePhase){
        if(f.context!=DS2SavePane||f.moved||now-f.pressed>=.65)return;
        if(f.control==TouchSaveHide){[self reset];_saveHidden=!_saveHidden;return;}
        if(_savePhase!=DS2SaveReady||_saveHidden)return;
        unsigned command=0;
        switch(f.control){
            case TouchPanelConfirm:command=DS2A;break;
            case TouchPanelCancel:command=DS2B;break;
            case TouchPanelDelete:command=DS2Y;break;
            case TouchPanelUp:case TouchPanelDown:case TouchPanelLeft:case TouchPanelRight:
                if(now-f.pressed<.08)command=(unsigned)f.button;break;
            default:break;
        }
        if(command)[self pulse:command duration:.095];
        return;
    }
    if(f.control==TouchMove){_move=(DS2Motion){0};return;}
    double hold=now-f.pressed;"""),
    ))


def guest(source, pc, event):
    lines = source.splitlines(keepends=True)
    anchors = [i for i, line in enumerate(lines) if f"/* {pc}: mov " in line]
    assert len(anchors) == 1, (pc, len(anchors))
    lines.insert(anchors[0] + 1, "    { extern void ds2_game_save_page_event(uint32_t, unsigned); "
                 f"ds2_game_save_page_event(esi, {event}); }}\n")
    return "".join(lines)


def local_preimages():
    originals = {f"ios/{name}": (BASE / name).read_bytes() for name in (
        "DS2CompactPad.m", "Info.plist", "build_ipa.py", "ds2-help.en.txt", "ds2-help.zh.txt")}
    assert sha(originals["ios/DS2CompactPad.m"]) == HUD_SHA
    with ZipFile(BUILD / "ios-touch/i17/i17-game-menu-context.zip") as archive:
        name = "ios/host/ds2_menu_context.c"
        originals[name] = archive.read(name)

    # Reproduce the I6 touch bridge before adding the save hooks. Its manifest
    # pins the original AOT source and the verified patched bytes.
    from prepare_touch_bridge import prepare, DEFAULT_AOT, DEFAULT_SNAPSHOT
    from tempfile import TemporaryDirectory
    with TemporaryDirectory(dir=OUT) as stage:
        path = Path(stage) / "bridge"
        prepare(DEFAULT_AOT, DEFAULT_SNAPSHOT, path)
        manifest = json.loads((BUILD / "ios-touch/bridge-check/touch-bridge.json").read_text())
        name = "generated/deadspace2/functions_0488.c"
        originals[name] = (path / name).read_bytes()
        assert sha(originals[name]) == manifest["verify_after"][name]
    name = "generated/deadspace2/functions_0491.c"
    originals[name] = (DEFAULT_AOT / name).read_bytes()
    return originals


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    originals = local_preimages()
    # If the coordinator returned exact copies, require all available copies
    # to match the reconstructed release history before preparing the delta.
    for name, data in originals.items():
        source = OUT / "preimage" / name
        if source.is_file():
            assert source.read_bytes() == data, f"Mac preimage mismatch: {name}"

    def help_text(s, chinese):
        detail = ("\n在游戏内存档台，打开期间方向键和 A/B/Y 暂不可用。就绪后用十字键上下选择槽位，A 确认保存，Y 请求删除，B 取消删除或退出存档台。确认删除时再次使用 A，退出后自动恢复游玩按键。\n"
                  if chinese else "\nAt an in-game save station, directions and A/B/Y are disabled while the page opens. Use the D-pad to select a slot, A to save, Y to request deletion, and B to cancel deletion or leave the station. Press A in the deletion confirmation to delete the selected save. Gameplay controls return after leaving the station.\n")
        heading = "\n存档管理" if chinese else "\nSAVE MANAGER"
        return replace(s, heading, detail+heading)

    payload = dict(originals)
    def modify(name, fn):
        payload[name] = fn(originals[name].decode("utf-8")).encode("utf-8")
    modify("ios/DS2CompactPad.m", compact)
    payload["ios/host/ds2_menu_context.c"] = (ROOT / "work/host/ds2_menu_context.c").read_bytes()
    modify("generated/deadspace2/functions_0488.c", lambda s: guest(s, "0x00EC4592", "0x100u"))
    modify("generated/deadspace2/functions_0491.c", lambda s: guest(s, "0x00ED28C4", "ecx"))
    modify("ios/Info.plist", lambda s: replace(s, "<key>CFBundleVersion</key>\n\t<string>23</string>",
                                               "<key>CFBundleVersion</key>\n\t<string>24</string>"))
    modify("ios/build_ipa.py", lambda s: s.replace("R0.9", "SavePageTest"))
    modify("ios/ds2-help.en.txt", lambda s: help_text(s, False))
    modify("ios/ds2-help.zh.txt", lambda s: help_text(s, True))
    manifest = {name: {"before":sha(originals[name]),"after":sha(data)} for name,data in payload.items()}
    assert all(item["before"] != item["after"] for item in manifest.values())
    for name, data in payload.items():
        path = OUT / "overlay" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    archive = OUT / "ios-save-page-delta.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        package.writestr("manifest.json", json.dumps(manifest, indent=2)+"\n")
        for name, data in payload.items():
            package.writestr(name,data)
    print(archive, archive.stat().st_size, sha(archive.read_bytes()))


if __name__ == "__main__":
    prepare()
