"""Create the I5 touch lifecycle delta from the installed I4 baseline."""
import hashlib
import json
from pathlib import Path
import plistlib
import sys
import tarfile

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def patch(text, old, new):
    if text.count(old)!=1:
        raise ValueError(f"Expected exactly one occurrence of {old!r}")
    return text.replace(old,new)

def stage(baseline, output):
    manifest=json.loads((baseline/"i4-files.json").read_bytes())
    paths=("ios/ios_screen.m","ios/ios_main.m","ios/DS2Preferences.m","ios/build_ipa.py","ios/Info.plist")
    for name in paths:
        if sha(baseline/name)!=manifest[name]:
            raise ValueError(f"I4 input drift: {name}")
    out=output/"delta"
    (out/"ios").mkdir(parents=True)
    s=(baseline/paths[0]).read_text(encoding="utf-8")
    s=patch(s,"    BOOL _hiddenKeys;","""    BOOL _hiddenKeys;
    CGRect _layoutBounds;
    UIEdgeInsets _layoutInsets;""")
    s=patch(s,"""    for(UILabel *k in _keys) [k removeFromSuperview];
    [_keys removeAllObjects];
    CGRect rect=UIEdgeInsetsInsetRect(self.bounds,self.safeAreaInsets);""","""    CGRect bounds=self.bounds;
    UIEdgeInsets insets=self.safeAreaInsets;
    if(!CGRectEqualToRect(bounds,_layoutBounds)||!UIEdgeInsetsEqualToEdgeInsets(insets,_layoutInsets)){
        [self reset];
        _layoutBounds=bounds;
        _layoutInsets=insets;
    }
    for(UILabel *k in _keys) [k removeFromSuperview];
    [_keys removeAllObjects];
    CGRect rect=UIEdgeInsetsInsetRect(bounds,insets);""")
    s=patch(s,"""    for(UITouch *touch in touches){
        CGPoint p=[touch locationInView:self]; NSInteger code=0;
        for(UILabel *k in _keys)if(CGRectContainsPoint(k.frame,p)){code=k.tag;break;}
        if(code==HIDE){ _hiddenKeys=!_hiddenKeys;[self setNeedsLayout];continue; }""","""    // Handle a visibility change before accepting any contacts in this batch.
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
        for(UILabel *k in _keys)if(CGRectContainsPoint(k.frame,p)){code=k.tag;break;}""")
    s=patch(s,"-(void)touchesCancelled:(NSSet<UITouch*>*)t withEvent:(UIEvent *)e{[self motion:t finish:YES];}","""-(void)touchesCancelled:(NSSet<UITouch*>*)touches withEvent:(UIEvent *)event{
    for(UITouch *touch in touches)[_touches removeObjectForKey:touch];
    [self publish];
}""")
    (out/paths[0]).write_text(s, encoding="utf-8")
    for name in paths[1:-1]:
        s=(baseline/name).read_text(encoding="utf-8")
        s=s.replace("0.2.25","0.2.26").replace("I4","I5")
        (out/name).write_text(s,encoding="utf-8")
    info=plistlib.loads((baseline/paths[-1]).read_bytes())
    assert info["CFBundleVersion"]=="5" and info["CFBundleIdentifier"]=="io.github.ds2port.ios.lc"
    info.update(CFBundleVersion="6",CFBundleShortVersionString="0.2.26")
    (out/paths[-1]).write_bytes(plistlib.dumps(info))
    hashes={name:sha(out/name) for name in paths}
    (out/"i5-files.json").write_text(json.dumps(hashes,indent=2)+"\n")
    bundle=output/"ds2-i5-delta.tar.gz"
    with tarfile.open(bundle,"w:gz") as archive:
        for name in (*paths,"i5-files.json"):
            archive.add(out/name,arcname=name)
    print(bundle, bundle.stat().st_size, sha(bundle))

if __name__=="__main__":
    stage(Path(sys.argv[1]),Path(sys.argv[2]))
