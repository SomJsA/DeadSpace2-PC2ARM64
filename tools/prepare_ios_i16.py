"""Stage the compact-control context fix against the verified I15 build."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from prepare_ios_i13 import BUILD, ROOT, changes, sha
from prepare_ios_mrt_ab import replace


PARENT = BUILD / "i15/i15-flare-audio.zip"
OUTPUT = BUILD / "i16/i16-input-context.zip"
PAD = BUILD / "i15/i14-source/DS2CompactPad.m"
POLICY = ROOT / "work/ios/controls/compact/DS2TouchPolicy.h"
PARENT_SHA = "e5fa4def8272ae5ae1115c7710dee08d7f28dc071bc0669e4fbdbabf45bb8379"
PAD_SHA = "c375841731fedce82a8d833e4f3bd3a7bf69da264f9604115960f91e5c619466"
POLICY_SHA = "54f16fbbd852a04087e113de25d020bb3425c58019a73b4c47dfba36b6ad7a5f"


def touch_policy(source):
    return replace(source, "static inline int ds2_touch_page", '''enum { DS2MenuSettleMs=1200 };

/* Hold the gameplay layout through brief gaps in the player snapshot.
 * Shop, bench and inventory must still use the current native state. */
static inline int ds2_touch_layout(int raw,int shown,double now,double pauseUntil,double *missingSince) {
    if(raw>=0||shown!=0){
        *missingSince=-1;
        return raw;
    }
    if(*missingSince<0)*missingSince=now;
    return now>=pauseUntil && now-*missingSince<DS2MenuSettleMs/1000. ? 0 : -1;
}

static inline int ds2_touch_page''')


def compact_pad(source):
    return changes(source, [
        ("BOOL moved,aimed,linked,pointPending;", "BOOL moved,aimed,linked,pointPending,motionOnly;"),
        ("CFTimeInterval _lastLook,_castEnds,_meleeUntil;",
         "CFTimeInterval _lastLook,_castEnds,_meleeUntil,_menuPendingSince,_pauseRequestedUntil;"),
        ("BOOL _dv,_floating,_expanded,_aim,_manual,_takeConfirm,_layoutReady;",
         "BOOL _dv,_floating,_expanded,_aim,_manual,_takeConfirm,_layoutReady,_keepingGameplay;"),
        ("        _pane=-1;", "        _pane=-1;_menuPendingSince=-1;"),
        ('''    int pane=ds2_touch_panel(state),subpage=pane==1?state[22]:pane>1?state[32]:0;
    int tab=pane>=2?state[33]:0,ticket=pane>=2?state[20]:0;
    BOOL floating=pane==0&&state[5]!=0;
    if(_pane!=pane||_subpage!=subpage||_ticket!=ticket||_tab!=tab||_floating!=floating){''',
         '''    CFTimeInterval now=tickTime();
    int rawPane=ds2_touch_panel(state);
    int pane=ds2_touch_layout(rawPane,_pane,now,_pauseRequestedUntil,&_menuPendingSince);
    _keepingGameplay=pane==0&&rawPane<0;
    int subpage=pane==1?state[22]:pane>1?state[32]:0;
    int tab=pane>=2?state[33]:0,ticket=pane>=2?state[20]:0;
    BOOL floating=_keepingGameplay?_floating:(pane==0&&state[5]!=0);
    if(_pane!=pane)
        ios_trace("[touch] pane=%d->%d actor=%d flags=%08x nativePanel=%d slot=%d",
                  _pane,pane,state[0],(uint32_t)state[1],state[4],state[16]);
    if(_pane!=pane||_subpage!=subpage||_ticket!=ticket||_tab!=tab||_floating!=floating){'''),
        ('''    if(_manual)return;
    CFTimeInterval now=tickTime();
    for(unsigned i=0;i<128;i++)if(_keyUntil[i]&&_keyUntil[i]<=now){
        void_input_key(i,0);_keyUntil[i]=0;
    }
    if(_routeUntil''',
         '''    if(_manual)return;
    for(unsigned i=0;i<128;i++)if(_keyUntil[i]&&_keyUntil[i]<=now){
        void_input_key(i,0);_keyUntil[i]=0;
    }
    if(_keepingGameplay){
        ds2_touch_meter_enable(0);
        [self publishCompact:now];[self setNeedsDisplay];return;
    }
    if(_routeUntil'''),
        ('''    if(!_layoutReady)return (TouchTarget){.control=TouchNone};
    for(NSUInteger i=0;i<_targetCount''',
         '''    if(!_layoutReady)return (TouchTarget){.control=TouchNone};
    if(_keepingGameplay)return (TouchTarget){.control=p.x<CGRectGetMidX(self.bounds)?TouchMove:TouchLook};
    for(NSUInteger i=0;i<_targetCount'''),
        ("        f.context=_pane;", "        f.context=_pane;f.motionOnly=_keepingGameplay;"),
        ("-(void)open:(unsigned)button{", '''-(void)open:(unsigned)button{
    if(button==DS2Start)_pauseRequestedUntil=tickTime()+DS2MenuSettleMs/1000.;'''),
        ("-(void)finish:(DS2GestureContact *)f at:(CFTimeInterval)now{", '''-(void)finish:(DS2GestureContact *)f at:(CFTimeInterval)now{
    if(f.control==TouchMove){_move=(DS2Motion){0};return;}
    if(f.motionOnly)return;'''),
        ('''        if(f.control==TouchMove)_move=(DS2Motion){0};
        return;
    }
    if(f.control==TouchMove){_move=(DS2Motion){0};return;}
    if(f.control==TouchLook){''', '''        return;
    }
    if(f.control==TouchLook){'''),
    ])


def stage():
    assert sha(PARENT.read_bytes()) == PARENT_SHA
    assert sha(PAD.read_bytes()) == PAD_SHA and sha(POLICY.read_bytes()) == POLICY_SHA
    inputs = {
        "ios/DS2CompactPad.m": (PAD.read_bytes(), compact_pad),
        "ios/DS2TouchPolicy.h": (POLICY.read_bytes(), touch_policy),
    }
    with ZipFile(PARENT) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        for name in ("ios/Info.plist", "ios/ios_main.m", "ios/DS2Preferences.m", "ios/build_ipa.py"):
            before = archive.read(name)
            assert sha(before) == manifest[name]["after"]
            inputs[name] = (before, version)

    payload = {name: render(before.decode("utf-8")).encode("utf-8")
               for name, (before, render) in inputs.items()}
    info = plistlib.loads(payload["ios/Info.plist"])
    assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
    assert info["CFBundleVersion"] == "19" and info["CFBundleShortVersionString"] == "0.2.37"
    proof = {name: {"before": sha(before), "after": sha(payload[name])}
             for name, (before, _) in inputs.items()}
    assert all(fields["before"] != fields["after"] for fields in proof.values())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w") as archive:
        archive.writestr(ZipInfo("manifest.json"), json.dumps(proof, indent=2) + "\n", ZIP_DEFLATED)
        for name, data in payload.items():
            archive.writestr(ZipInfo(name), data, ZIP_DEFLATED)
    print(OUTPUT, sha(OUTPUT.read_bytes()), len(payload))


def version(source):
    return source.replace("I15", "I16").replace("0.2.36", "0.2.37").replace(
        "<key>CFBundleVersion</key>\n\t<string>18</string>",
        "<key>CFBundleVersion</key>\n\t<string>19</string>")


if __name__ == "__main__":
    stage()
