"""Stage the I11 launcher changes as verified post-images of the I10 source."""
from pathlib import Path
import hashlib
import json
import zipfile

import stage_ios_clflush as prior

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch"
SOURCE = ROOT / "work/ios/controls/github"
FILES = ("Info.plist", "ios_main.m", "build_ipa.py", "DS2Preferences.m", "DS2TouchProfile.m")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def patch(name, source):
    change = prior.replace_once
    if name == "Info.plist":
        source = change(source, "<string>0.2.31</string>", "<string>0.2.32</string>")
        return change(source, "<key>CFBundleVersion</key>\n\t<string>13</string>",
                      "<key>CFBundleVersion</key>\n\t<string>14</string>")
    if name == "ios_main.m":
        old = '    _tag=label([NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue]?@"iOS   /   I10 LC   ·   0.2.31":@"iOS    /    I10     ·     0.2.31",12,UIFontWeightMedium,cyan());'
        source = change(source, old, old.replace("I10", "I11").replace("0.2.31", "0.2.32"))
        return change(source, "DS2 I10 launch", "DS2 I11 launch")
    if name == "build_ipa.py":
        source = change(source, "SomJs-DS2-arm64-iOS-0.2.31-I10", "SomJs-DS2-arm64-iOS-0.2.32-I11")
        return change(source, "SomJs-DS2-iOS-I10", "SomJs-DS2-iOS-I11")
    if name == "DS2Preferences.m":
        source = change(source, "0.2.31 · I10", "0.2.32 · I11")
        source = change(source, '#import "DS2TouchProfile.h"', '#import "DS2TouchProfile.h"\n#import "DS2GitHub.h"')
        source = change(source, 'DS2Text(@"许可文本",@"License Notices")]];',
                        'DS2Text(@"许可文本",@"License Notices"),DS2Text(@"检查更新",@"Check for updates")]];')
        return change(source, "        }else if(_page==2){\n            UIViewController",
                      "        }else if(_page==2){\n            if(p.row==1){DS2CheckGitHubUpdate(self);return;}\n            UIViewController")
    source = change(source, '#import "DS2TouchProfile.h"', '#import "DS2TouchProfile.h"\n#import "DS2GitHub.h"')
    source = change(source, '            if(!integer(a,25,150)||([num isEqual:@"alpha"]&&[a intValue]>100))return nil;',
                    '            BOOL alpha=[num isEqual:@"alpha"];\n            if(!integer(a,alpha?0:25,alpha?100:150))return nil;')
    source = change(source, "section==3?buttonIDs().count:3;", "section==3?buttonIDs().count:4;")
    source = change(source, 'cell.detailTextLabel.text=b[@"x"]?T(@"自定义",@"Custom"):T(@"默认",@"Default");',
                    'cell.detailTextLabel.text=[NSString stringWithFormat:@"%@ · %@%%",\n'
                    '            b[@"x"]?T(@"自定义",@"Custom"):T(@"默认",@"Default"),b[@"alpha"]?:@100];')
    source = change(source, 'T(@"还原默认",@"Restore defaults")][i];',
                    'T(@"还原默认",@"Restore defaults"),T(@"社区按键方案",@"Community controls")][i];')
    source = change(source, 'T(@"透明度 25–100",@"Opacity 25–100")','T(@"不透明度 0–100",@"Opacity 0–100")')
    source = change(source, 'integer(v[3],25,100)', 'integer(v[3],0,100)')
    return change(source, '    else if(i==1)[self exportProfile];',
                  '''    else if(i==1)[self exportProfile];
    else if(i==3)DS2BrowseGitHubControls(self,_dv,^(id value){
        NSDictionary *valid=normalise(value,self.dv);
        if(!valid){[self alert:T(@"请选择同一方案的有效 JSON",@"Choose a valid JSON for this profile")];return;}
        self.profile=[valid mutableCopy];
        [self.tableView reloadData];
        [self alert:T(@"已载入预览，点保存后生效",@"Preview loaded. Tap Save to apply.")];
    },^{[self importProfile];});''')


def prepare():
    out = BUILD / "i11"
    out.mkdir(parents=True, exist_ok=True)
    expectations = json.loads((BUILD / "i10/windows-expected.json").read_text(encoding="utf-8"))
    manifest, payload = {}, {}
    for name in FILES:
        path = "ios/" + name
        if path in prior.EDITS:
            original = (BUILD / "i10/stage-check" / path).read_bytes()
            assert sha(original) == expectations[path]["before"]
            original = prior.EDITS[path](original.decode("utf-8").replace("\r\n", "\n")).encode("utf-8")
            assert sha(original) == expectations[path]["after"]
        else:
            original = (BUILD / "i9/delta" / path).read_bytes()
        updated = patch(name, original.decode("utf-8").replace("\r\n", "\n")).encode("utf-8")
        manifest[path] = {"before": sha(original), "after": sha(updated)}
        payload[path] = updated
    for name in ("DS2GitHub.h", "DS2GitHub.m"):
        payload["ios/" + name] = (SOURCE / name).read_bytes()
        manifest["ios/" + name] = {"before": None, "after": sha(payload["ios/" + name])}
    archive = out / "i11-launcher.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as dest:
        dest.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        for path, contents in payload.items():
            dest.writestr(path, contents)
    print(archive, sha(archive.read_bytes()))


if __name__ == "__main__":
    prepare()
