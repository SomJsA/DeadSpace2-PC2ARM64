"""Prepare the iOS I12 touch-profile save fix from the verified I11 package sources."""
import hashlib
import json
from pathlib import Path
import zipfile

from patch_ds2_clflush import replace_once

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def touch_booleans(source):
    # The profile format requires CFBoolean values. In Objective-C, logical
    # operators produce int even when their operands use BOOL.
    assert source.count("@(dv)") == 5
    source = source.replace("@(dv)", "(dv?@YES:@NO)")
    source = replace_once(source, "@(!dv)", "(dv?@NO:@YES)")
    source = replace_once(source, '@(![key isEqual:@"rig"]&&[v[5] boolValue])',
                          '(![key isEqual:@"rig"]&&[v[5] boolValue]?@YES:@NO)')
    return replace_once(source, "@(![_profile[key] boolValue])", "([_profile[key] boolValue]?@NO:@YES)")


def bump(name, source):
    if name == "Info.plist":
        source = replace_once(source, "<string>0.2.32</string>", "<string>0.2.33</string>")
        return replace_once(source, "<key>CFBundleVersion</key>\n\t<string>14</string>",
                            "<key>CFBundleVersion</key>\n\t<string>15</string>")
    if name == "ios_main.m":
        label = '    _tag=label([NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue]?@"iOS   /   I11 LC   ·   0.2.32":@"iOS    /    I11     ·     0.2.32",12,UIFontWeightMedium,cyan());'
        source = replace_once(source,label,label.replace("I11","I12").replace("0.2.32","0.2.33"))
        return replace_once(source,"DS2 I11 launch","DS2 I12 launch")
    if name == "build_ipa.py":
        source = replace_once(source,"SomJs-DS2-arm64-iOS-0.2.32-I11","SomJs-DS2-arm64-iOS-0.2.33-I12")
        return replace_once(source,"SomJs-DS2-iOS-I11","SomJs-DS2-iOS-I12")
    if name == "DS2Preferences.m":
        return replace_once(source,"0.2.32 · I11","0.2.33 · I12")
    return touch_booleans(source)


def prepare():
    out = BUILD / "i12"
    out.mkdir(parents=True, exist_ok=True)
    manifest, payload = {}, {}
    with zipfile.ZipFile(BUILD / "i11/i11-launcher.zip") as prior:
        proof = json.loads(prior.read("manifest.json"))
        for name in ("Info.plist", "ios_main.m", "build_ipa.py", "DS2Preferences.m", "DS2TouchProfile.m"):
            path = "ios/" + name
            original = prior.read(path)
            assert sha(original) == proof[path]["after"]
            data = bump(name, original.decode("utf-8")).encode("utf-8")
            payload[path] = data
            manifest[path] = {"before": sha(original), "after": sha(data)}
    package = out / "i12-touch-booleans.zip"
    with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json",json.dumps(manifest,indent=2)+"\n")
        for name,data in payload.items():
            archive.writestr(name,data)
    print(package,sha(package.read_bytes()))


if __name__ == "__main__":
    prepare()
