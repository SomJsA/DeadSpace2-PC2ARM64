"""Stage the opt-in Latter_Brilliant compat test builds from verified R0.9.3 packages."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile

MODE_LABEL = "Latter_Brilliant compat"
MODE_ID = 7
VERSION = "0.85.3"
ANDROID_CODE = 75
IOS_CODE = 31
ANDROID_BASE_SHA = "9ab5967041b2466f89ce837692f7bf9a309b031a05457568aa1ac299d1e9886a"
IOS_BASE_SHA = "f10e5423d0edf1eba844350a20538f92baa554e42949e28c74e414ad4b05f7f1"
IOS_SOURCE_SHA = {
    "DS2CompactPad.m": "59d80f86decdf472b67eb3e5d6888fef9ba871e51fa781a2b4ada02026f857a9",
    "ios_main.m": "dcac9b0a1957e88899b97c8ad265b178a31dab7fd23a33970bc6c122ff0b7ad4",
    "Info.plist": "38aa5aaf8ad48adcb4a6ff925ef4d35d1d4891a35b9122de46d38098607cb1ab",
    "build_ipa.py": "fbd4455629db0525794c739ec85df4ea4a5679afece5cc6c94ee5ab10f17187d",
    "ds2-settings.json": "e9ac094b4a8ca3f3e0e0c8c59366d11b528d0232272c957c387b235d184ae8cd",
    "ds2-settings.en.json": "a21e444d4c83f82a9fe91aa3b0536b76976728b8baf7d158d47780172ffac77f",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(data, expected, name):
    actual = sha(data)
    if actual != expected:
        raise ValueError(f"{name} has SHA-256 {actual}, expected {expected}")


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one source anchor: {old!r}")
    return text.replace(old, new, 1)


def change(path, edits):
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        text = once(text, old, new)
    path.write_text(text, encoding="utf-8", newline="\n")


def settings(data, note):
    original = data.decode("utf-8")
    document = json.loads(original)
    rows = document if isinstance(document, list) else next(
        rows for rows in document.values()
        if isinstance(rows, list) and any(isinstance(row, dict) and row.get("id") == "mode" for row in rows)
    )
    row = next(row for row in rows if row.get("id") == "mode")
    if row["values"] != [3, 4, 5, 2] or row["default"] != 3 or len(row["labels"]) != 4:
        raise ValueError("Unexpected base control scheme registry")
    start = original.index('"mode"')
    stop = original.index('"marker"', start)
    fragment = original[start:stop]
    import re
    fragment, values = re.subn(r'("values"\s*:\s*\[[^\]]*?)\s*\]', rf'\g<1>, {MODE_ID}]', fragment)
    fragment, labels = re.subn(r'("labels"\s*:\s*\[[^\]]*?)\s*\]', rf'\g<1>, "{MODE_LABEL}"]', fragment)
    fragment, notes = re.subn(r'("note"\s*:\s*")((?:\\.|[^"\\])*)(")',
                              lambda match: match[1] + match[2] + " " + note + match[3], fragment)
    if (values, labels, notes) != (1, 1, 1):
        raise ValueError("Control settings anchors changed")
    updated = original[:start] + fragment + original[stop:]
    row["values"].append(MODE_ID)
    row["labels"].append(MODE_LABEL)
    row["note"] += " " + note
    if json.loads(updated) != document:
        raise ValueError("Unexpected settings changes")
    return updated.encode("utf-8")


NOTE_ZH = "Latter_Brilliant compat 为固定触屏预设，地面按住交互直接发送 A，右半屏轻点瞄准或开火。"
NOTE_EN = "Latter_Brilliant compat is a fixed touch preset. Grounded Interact sends A while held. Tap the right side to aim or fire."


def android_sources(src):
    change(src / "SomProfiles.java", [
        ("static boolean supports(int m){return m==SOM||m==DV;}",
         f"static final int LATTER_BRILLIANT={MODE_ID};\n"
         "    static boolean supports(int m){return m==SOM||m==DV||m==LATTER_BRILLIANT;}"),
    ])
    change(src / "GameActivity.java", [
        ('        pad = SomProfiles.supports(config.value("mode"))?new SomPad(this,config.value("mode")==SomProfiles.DV):new TouchPad(this);',
         '        int controlMode=config.value("mode");\n'
         '        pad=SomProfiles.supports(controlMode)?\n'
         '            new SomPad(this,controlMode==SomProfiles.DV,controlMode==SomProfiles.LATTER_BRILLIANT):new TouchPad(this);'),
    ])
    change(src / "LauncherSettings.java", [
        ("if(SomProfiles.supports(mode))selected=", "if(mode==SomProfiles.SOM||mode==SomProfiles.DV)selected="),
        ("// The native ABI only knows the SomPad family (3). Profile 4 lives entirely in Java.",
         "// The native ABI only knows the SomPad family (3). The individual schemes live in Java."),
        ('v[at++]="fps".equals(f.id)?cap:"mode".equals(f.id)&&value==SomProfiles.DV?SomProfiles.SOM:',
         'v[at++]="fps".equals(f.id)?cap:"mode".equals(f.id)&&SomProfiles.supports(value)?SomProfiles.SOM:'),
        ('                    title(UiLang.t("详细设置","Detailed settings"));',
         '                    if(mode==SomProfiles.LATTER_BRILLIANT)\n'
         '                        paragraph(UiLang.t("Latter_Brilliant compat 是固定预设。左滑区域移动，右半屏拖动转视角、轻点瞄准或开火。地面交互按下即发送 A，松手即释放。无重力仍用触控起飞和降落。",\n'
         '                            "Latter_Brilliant compat is a fixed preset. Drag on the left to move. Drag on the right to look and tap there to aim or fire. Grounded Interact presses A on touch-down and releases A on lift. Zero-G take-off and landing keep their touch controls."));\n'
         '                    title(UiLang.t("详细设置","Detailed settings"));'),
        ('左滑区域移动', '左半屏拖动移动'),
    ])
    change(src / "UiLang.java", [
        ('"XInput gamepad (no overlay)","Dual stick"}[index]',
         f'"XInput gamepad (no overlay)","Dual stick","{MODE_LABEL}"}}[index]'),
        ("Pure gamepad hides touch controls.\";",
         f"Pure gamepad hides touch controls. {NOTE_EN}\";"),
    ])
    change(src / "SomLayout.java", [
        ("final boolean dv;", "final boolean dv,latterBrilliant;"),
        ("SomLayout(boolean dv){this.dv=dv;defaults();}",
         "SomLayout(boolean dv){this(dv,false);}\n"
         "    SomLayout(boolean dv,boolean latterBrilliant){this.dv=dv;this.latterBrilliant=latterBrilliant;defaults();}"),
        ('String id(){return dv?"dv":"somjs";}',
         'String id(){return latterBrilliant?"latter-brilliant":dv?"dv":"somjs";}'),
        ('String title(){return dv?', f'String title(){{return latterBrilliant?"{MODE_LABEL}":dv?'),
        ("        interactionDisarm=kinesisDisarm=true;aimSpeed=100;holdMs=215;",
         "        interactionDisarm=kinesisDisarm=true;aimSpeed=100;holdMs=215;\n"
         "        if(latterBrilliant){swipes=false;rigLocator=true;}"),
    ])
    change(src / "SomPad.java", [
        ("private static final int SHOW_MENU=1;", "private static final int SHOW_MENU=1, ENTERED_GAMEPLAY=2;"),
        ("HOLD_USE=1, HOLD_WORLD=2, HOLD_RAW=3;", "HOLD_USE=1, HOLD_WORLD=2, HOLD_RAW=3, HOLD_DIRECT=4;"),
        ("    SomPad(GameActivity a,boolean dv){\n        super(a);game=a;q=SomProfiles.load(a,dv);setContentDescription(q.title());",
         "    SomPad(GameActivity a,boolean dv){this(a,dv,false);}\n"
         "    SomPad(GameActivity a,boolean dv,boolean latterBrilliant){\n"
         "        super(a);game=a;q=latterBrilliant?new SomLayout(false,true):SomProfiles.load(a,dv);\n"
         "        setContentDescription(q.title());"),
        ("    private boolean holdTarget(){",
         "    private boolean latterActorGap(){\n"
         "        return q.latterBrilliant&&screen==0&&keepingGameplay&&!zeroMode&&(touchContext&ENTERED_GAMEPLAY)!=0;\n"
         "    }\n"
         "    private boolean holdTarget(){"),
        ("f.holdSource=source;f.context=s[21];f.bit=A;",
         "f.holdSource=source;f.context=keepingGameplay?0:s[21];f.bit=A;"),
        ("        keepingGameplay=on&&!actor;",
         "        boolean wasLatterGap=latterActorGap();\n"
         "        keepingGameplay=on&&!actor;\n"
         "        if(wasLatterGap!=latterActorGap())invalidate();"),
        ('button(c,USE,(holdTarget()||holdInteractionActive())?txt("按住交互","Hold Interact"):',
         'button(c,USE,latterActorGap()?"A":(holdTarget()||holdInteractionActive())?txt("按住交互","Hold Interact"):'),
        ("        if(q.touch(RIG,x,y))return new Contact(RIG,x,y);\n        if(expanded){",
         "        if(q.touch(RIG,x,y))return new Contact(RIG,x,y);\n"
         "        if(latterActorGap()&&!expanded){\n"
         "            if(q.touch(USE,x,y))return new Contact(USE,x,y);\n"
         "            if(q.touch(PAUSE,x,y))return new Contact(PAUSE,x,y);\n"
         "            return new Contact(x<q.w/2?WALK:LOOK,x,y);\n"
         "        }\n"
         "        if(expanded){"),
        ("            else if(f.kind==USE&&!q.swipes&&!zeroMode)startHoldInteraction(f,HOLD_RAW);",
         "            else if(f.kind==USE&&!zeroMode){\n"
         "                if(q.latterBrilliant)startHoldInteraction(f,HOLD_DIRECT);\n"
         "                else if(!q.swipes)startHoldInteraction(f,HOLD_RAW);\n"
         "            }"),
    ])


def build_android(project, output):
    sys.path.insert(0, str(project / "work/android/controls"))
    from build_r091_branding import APP_ID, SIGNER, sign, v

    base = project / "work/build/r093-shadow-update"
    prior_apk = base / "SomJs-DS2-Android-arm64-0.85.3-shadow-update.apk"
    if v.sha(prior_apk) != ANDROID_BASE_SHA or v.verify(prior_apk) != SIGNER:
        raise ValueError("Unexpected Android base APK")
    src = output / "src"
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(base / "src", src)
    android_sources(src)

    from test_latter_brilliant_android import exercise
    (output / "fixture.txt").write_text(exercise(src, output / "fixture") + "\n", encoding="utf-8")

    sdk = v.SDK / "platforms/android-35/android.jar"
    java = Path(v.ENV["JAVA_HOME"]) / "bin"
    classes, dex = output / "classes", output / "dex"
    classes.mkdir()
    dex.mkdir()
    v.run(java / "javac.exe", "-encoding", "UTF-8", "--release", "8", "-Xlint:-options",
          "-classpath", sdk, "-d", classes, *sorted(src.glob("*.java")))
    archive = output / "classes.jar"
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as jar:
        for bytecode in sorted(classes.rglob("*.class")):
            jar.write(bytecode, bytecode.relative_to(classes).as_posix())
    v.run(v.BT / "d8.bat", "--release", "--min-api", "29", "--lib", sdk, "--output", dex, archive)

    raw = output / "raw.apk"
    settings_name = "assets/ds2-settings.json"
    v.run(v.BT / "aapt2.exe", "link", "-o", raw, "-I", sdk, "--manifest", base / "AndroidManifest.xml",
          "--min-sdk-version", "29", "--target-sdk-version", "35", "--version-code", ANDROID_CODE,
          "--version-name", VERSION, project / "work/build/r091/android-cover/resources.zip")
    with ZipFile(prior_apk) as prior, ZipFile(raw, "a", compression=ZIP_DEFLATED, compresslevel=3) as staging:
        for member in prior.infolist():
            if member.filename.startswith(("assets/", "lib/")):
                data = prior.read(member)
                if member.filename == settings_name:
                    data = settings(data, NOTE_ZH)
                staging.writestr(member.filename, data, compress_type=member.compress_type)
        staging.write(dex / "classes.dex", "classes.dex")
    metadata = sign(output, raw, VERSION, ANDROID_CODE, application_id=APP_ID)
    if metadata["signer"] != SIGNER:
        raise ValueError("Unexpected signer")
    built = output / metadata["apk"]
    with ZipFile(prior_apk) as prior, ZipFile(built) as package:
        baseline = {name: sha(prior.read(name)) for name in prior.namelist() if not name.startswith("META-INF/")}
        changed = sorted(name for name, digest in metadata["entries"].items() if baseline.get(name) != digest)
        expected = ["AndroidManifest.xml", settings_name, "classes.dex"]
        if package.testzip() is not None or set(metadata["entries"]) != set(baseline) or changed != expected:
            raise ValueError(f"Unexpected APK changes: {changed}")
        if package.read(settings_name) != settings(prior.read(settings_name), NOTE_ZH):
            raise ValueError("Packaged control registry differs")
    apk = output / f"SomJs-DS2-Android-arm64-{VERSION}-LatterBrilliantCompat-Test.apk"
    built.rename(apk)
    metadata.update(apk=apk.name, base_apk_sha256=ANDROID_BASE_SHA, changed_entries=changed,
                    control_scheme=MODE_LABEL, control_mode=MODE_ID)
    (output / "package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"PASS {apk.name} {metadata['bytes']} {metadata['sha256']}", flush=True)



def ios_sources(src):
    change(src / "DS2TouchProfile.h", [
        ("NSDictionary *DS2ReadTouchProfile(BOOL dv);",
         "NSDictionary *DS2ReadTouchProfile(BOOL dv);\nNSDictionary *DS2LatterBrilliantProfile(void);"),
    ])
    change(src / "DS2TouchProfile.m", [
        ("NSDictionary *DS2ReadTouchSensitivity(void){",
         "NSDictionary *DS2LatterBrilliantProfile(void){\n"
         "    NSMutableDictionary *profile=[defaults(NO) mutableCopy];\n"
         "    profile[@\"profile\"]=@\"latter-brilliant\";\n"
         "    profile[@\"swipes\"]=@NO;\n"
         "    profile[@\"rigLocator\"]=@YES;\n"
         "    return [profile copy];\n"
         "}\n"
         "NSDictionary *DS2ReadTouchSensitivity(void){"),
    ])
    change(src / "DS2CompactPad.m", [
        ("DS2HoldUse=1, DS2HoldWorld=2, DS2HoldRaw=3 };",
         "DS2HoldUse=1, DS2HoldWorld=2, DS2HoldRaw=3, DS2HoldDirect=4 };"),
        ("-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv;\n@end",
         "-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv latterBrilliant:(BOOL)latterBrilliant;\n@end"),
        ("    BOOL _dv,_floating,", "    BOOL _dv,_latterBrilliant,_floating,"),
        ("-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv{\n"
         "    if((self=[super initWithFrame:frame])){\n"
         "        _dv=dv;_profile=DS2ReadTouchProfile(dv);_sensitivity=DS2ReadTouchSensitivity();",
         "-(instancetype)initWithFrame:(CGRect)frame dv:(BOOL)dv latterBrilliant:(BOOL)latterBrilliant{\n"
         "    if((self=[super initWithFrame:frame])){\n"
         "        _dv=dv;_latterBrilliant=latterBrilliant;\n"
         "        _profile=latterBrilliant?DS2LatterBrilliantProfile():DS2ReadTouchProfile(dv);\n"
         "        _sensitivity=DS2ReadTouchSensitivity();"),
        ("-(BOOL)holdTarget{",
         "-(BOOL)latterActorGap{return _latterBrilliant&&_pane==0&&_actorGap&&!_floating;}\n"
         "-(BOOL)holdTarget{"),
        ("f.holdSource=source;f.token=_state[21];f.button=DS2A;_buttonUntil[12]=0;",
         "f.holdSource=source;f.token=_keepingGameplay?0:_state[21];f.button=DS2A;_buttonUntil[12]=0;"),
        ('[self button:TouchUse text:([self holdTarget]||[self holdInteractionActive])?',
         '[self button:TouchUse text:[self latterActorGap]?@"A":([self holdTarget]||[self holdInteractionActive])?'),
        ("        if(!_keepingGameplay||(_pane==0&&(control==TouchRig||control==TouchPause||control==TouchPad)))return _targets[i];",
         "        if(!_keepingGameplay||(_pane==0&&(control==TouchRig||control==TouchPause||control==TouchPad))||\n"
         "           (control==TouchUse&&[self latterActorGap]))return _targets[i];"),
        ("        else if(f.control==TouchUse&&!_floating&&![_profile[@\"swipes\"] boolValue])\n"
         "            [self startHoldInteraction:f source:DS2HoldRaw];",
         "        else if(f.control==TouchUse&&!_floating){\n"
         "            if(_latterBrilliant)[self startHoldInteraction:f source:DS2HoldDirect];\n"
         "            else if(![_profile[@\"swipes\"] boolValue])[self startHoldInteraction:f source:DS2HoldRaw];\n"
         "        }"),
        ("    return [[DS2CompactPad alloc] initWithFrame:frame dv:dv];\n}",
         "    return [[DS2CompactPad alloc] initWithFrame:frame dv:dv latterBrilliant:NO];\n"
         "}\n\nDS2Pad *DS2CreateLatterBrilliantPad(CGRect frame){\n"
         "    return [[DS2CompactPad alloc] initWithFrame:frame dv:NO latterBrilliant:YES];\n}"),
    ])
    change(src / "ios_main.m", [
        ("extern DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv);",
         "extern DS2Pad *DS2CreateCompactPad(CGRect frame,BOOL dv);\n"
         "extern DS2Pad *DS2CreateLatterBrilliantPad(CGRect frame);\n"
         f"enum {{ DS2LatterBrilliantMode={MODE_ID} }};"),
        ("    _pad=(controlMode==3||controlMode==4)?DS2CreateCompactPad(self.view.bounds,controlMode==4):\n"
         "        [[DS2Pad alloc] initWithFrame:self.view.bounds];",
         "    if(controlMode==DS2LatterBrilliantMode)_pad=DS2CreateLatterBrilliantPad(self.view.bounds);\n"
         "    else if(controlMode==3||controlMode==4)_pad=DS2CreateCompactPad(self.view.bounds,controlMode==4);\n"
         "    else _pad=[[DS2Pad alloc] initWithFrame:self.view.bounds];"),
    ])
    change(src / "Info.plist", [
        ("<key>CFBundleVersion</key>\n\t<string>30</string>", f"<key>CFBundleVersion</key>\n\t<string>{IOS_CODE}</string>"),
    ])
    change(src / "build_ipa.py", [
        ("SomJs-DS2-arm64-iOS-0.85.3-R0.9.3", "SomJs-DS2-arm64-iOS-0.85.3-LatterBrilliantCompat-Test"),
        ("SomJs-DS2-iOS-R0.9.3", "SomJs-DS2-iOS-LatterBrilliantCompat-Test"),
    ])
    for name, note in (("ds2-settings.json", NOTE_ZH), ("ds2-settings.en.json", NOTE_EN)):
        path = src / name
        path.write_bytes(settings(path.read_bytes(), note))
    for name, help_text in (
        ("ds2-help.zh.txt", "在「设置 → 操作方式」选择固定预设 Latter_Brilliant compat。左半屏任意处拖动移动，右半屏拖动转视角，轻点瞄准，再轻点开火。点弹药数换弹，瞄准时点静滞标记释放静滞。用上滑近战、下滑踩踏。点 RIG 展开装备，向内拖动可换枪，原地长按后松手指路。地面交互按下即发送 A，松手即释放。无重力沿用触控起飞和降落。"),
        ("ds2-help.en.txt", "Select the fixed Latter_Brilliant compat preset in Settings → Control Scheme. Drag anywhere on the left to move. Drag on the right to look, tap once to aim, and tap again to fire. Tap the ammo count to reload or the stasis icon while aiming to use stasis. Swipe up for melee and down to stomp. Tap RIG for equipment, drag it inward to switch weapons, or hold it still and release for Locator. On the ground, Interact presses A when touched and releases it when lifted. Zero-G keeps the existing touch controls for take-off and landing."),
    ):
        path = src / name
        path.write_bytes(path.read_bytes().rstrip(b"\n") + f"\n\nLatter_Brilliant compat\n{help_text}\n".encode("utf-8"))


def prepare_ios(project, output):
    pinned = {
        **IOS_SOURCE_SHA,
        "DS2TouchProfile.h": "01cc1832ebbc828efd22712264b3b6da2bdc13fe0ba048dc555de05ab7b20ee0",
        "DS2TouchProfile.m": "5a40f9998e911034181757712b3e55ea077b2b70aea737c2aa2b3c81910da6ad",
    }
    work = project / "work/build"
    r093 = work / "r093/ios"
    supplied = work / "latter-brilliant/ios/preflight/ios"
    prior_ipa = r093 / "mac-out/SomJs-DS2-arm64-iOS-0.85.3-R0.9.3-LC.ipa"
    check(prior_ipa.read_bytes(), IOS_BASE_SHA, prior_ipa.name)
    origin = {
        "DS2CompactPad.m": work / "r092/ios/source/r092-DS2CompactPad.m",
        "ios_main.m": r093 / "source/ios_main.m",
        "Info.plist": r093 / "source/Info.plist",
        **{name: supplied / name for name in ("DS2TouchProfile.h", "DS2TouchProfile.m", "build_ipa.py")},
    }
    before = {name: path.read_bytes() for name, path in origin.items()}
    with ZipFile(prior_ipa) as archive:
        for name in ("ds2-settings.json", "ds2-settings.en.json", "ds2-help.zh.txt", "ds2-help.en.txt"):
            before[name] = archive.read("Payload/DS2Game.app/" + name)
    for name, expected in pinned.items():
        check(before[name], expected, name)

    stage = output / "ios"
    stage.mkdir(parents=True)
    for name, data in before.items():
        (stage / name).write_bytes(data)
    ios_sources(stage)

    entries = {
        f"ios/{name}": {"before": sha(data), "after": sha((stage / name).read_bytes())}
        for name, data in sorted(before.items())
    }
    manifest = {
        "app_version": VERSION, "build": IOS_CODE, "control_mode": MODE_ID,
        "baseline_ipa_sha256": IOS_BASE_SHA, "files": entries,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    package = output / "latter-brilliant-ios-delta.zip"
    with ZipFile(package, "x", compression=ZIP_DEFLATED) as archive:
        archive.write(output / "manifest.json", "manifest.json")
        for path in entries:
            archive.write(output / path, path)
    print(f"{package.name} {package.stat().st_size} {sha(package.read_bytes())}", flush=True)



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("android", "ios"))
    parser.add_argument("project", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.platform == "android":
        build_android(args.project.resolve(), args.output.resolve())
    else:
        prepare_ios(args.project.resolve(), args.output.resolve())
