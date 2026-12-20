"""Build Android R58 with an independent application ID on verified R57 code."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

import build77_touch_state as r57


VERSION = "0.2.58"
CODE = 60
APP_ID = "com.somjs.ds2.android"
LABEL = "DS2 Android"
BASE = r57.ROOT / "work/build/d77/t1"
OUT = r57.ROOT / "work/build/d78"
PIN = "9a04b7bed6e36fa535b183b04cbac4b1967cb0420a6cf322a029afda1f28434a"
OLD_ID = "io.github.ds2port"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def stage_manifest():
    src = (BASE / "AndroidManifest.xml").read_text(encoding="utf-8")
    root = ET.fromstring(src)
    assert root.get("package") == OLD_ID
    app = root.find("application")
    components = [node.get(ANDROID + "name") for node in app.findall("activity")]
    assert components == [".MainActivity", ".GameActivity", ".SomEditor", ".SaveScreen"]
    staged = r57.patch(src, f'package="{OLD_ID}"', f'package="{APP_ID}"')
    staged = r57.patch(staged, 'android:label="死亡空间2 安卓候选"', f'android:label="{LABEL}"')
    for component in components:
        staged = r57.patch(
            staged,
            f'android:name="{component}"',
            f'android:name="{OLD_ID}{component}"',
        )
    # The Android application ID changes. Java classes and JNI bindings stay put.
    stageroot = OUT / "r57-input"
    stageroot.mkdir(parents=True, exist_ok=True)
    (stageroot / "AndroidManifest.xml").write_text(staged, encoding="utf-8", newline="\n")
    shutil.copyfile(BASE / "package.json", stageroot / "package.json")
    return stageroot


def source(dst):
    shutil.copytree(BASE / "src", dst)
    main = dst / "MainActivity.java"
    text = main.read_text(encoding="utf-8")
    old = "Android   ·   0.2.57"
    assert text.count(old) == 2
    text = text.replace(old, "Android   ·   " + VERSION)
    main.write_text(text, encoding="utf-8", newline="\n")

    settings = dst / "LauncherSettings.java"
    text = r57.patch(
        settings.read_text(encoding="utf-8"),
        "Look, aim and zero-G sensitivity are separate and shared by both touch schemes.",
        "Look and aim sensitivity are separate and shared by both touch schemes. Zero-G uses look sensitivity.",
    )
    settings.write_text(text, encoding="utf-8", newline="\n")

    log = dst / "GameJournal.java"
    path = "/storage/emulated/0/Android/data/"
    anchor = f'                line=line.replace("{path}{OLD_ID}/files","<app>");'
    text = r57.patch(
        log.read_text(encoding="utf-8"),
        anchor,
        anchor + f'\n                line=line.replace("{path}{APP_ID}/files","<app>");',
    )
    log.write_text(text, encoding="utf-8", newline="\n")


def verify(out):
    meta = json.loads((out / "package.json").read_text(encoding="utf-8"))
    apk = out / meta["apk"]
    badges = r57.v.run(r57.v.BT / "aapt2.exe", "dump", "badging", apk)
    assert f"package: name='{APP_ID}' versionCode='{CODE}' versionName='{VERSION}'" in badges
    manifest_dump = r57.v.run(r57.v.BT / "aapt2.exe", "dump", "xmltree", apk, "--file", "AndroidManifest.xml")
    assert re.search(r'android:label\([^)]*\)="' + re.escape(LABEL) + '"', manifest_dump)
    assert f"launchable-activity: name='{OLD_ID}.MainActivity'" in badges
    assert "native-code: 'arm64-v8a'" in badges
    assert re.findall(r"^uses-permission: name='([^']+)'", badges, re.M) == ["android.permission.INTERNET"]
    with zipfile.ZipFile(apk) as new, zipfile.ZipFile(r57.ROOT / "deliverables/DS2Game-arm64-0.2.57.apk") as old:
        assert new.testzip() is None
        assert set(old.namelist()) == set(new.namelist())
        for path in new.namelist():
            if path.startswith(("assets/", "lib/")):
                assert new.read(path) == old.read(path), path
    name = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
    shutil.copyfile(apk, out / name)
    contents = (out / name).read_bytes()
    assert hashlib.sha256(contents).hexdigest() == meta["sha256"]
    meta.update(apk=name, appId=APP_ID, displayName=LABEL, launchActivity=f"{APP_ID}/{OLD_ID}.MainActivity")
    (out / "app-id-build.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (out / "badging.txt").write_text(badges, encoding="utf-8")
    (out / "manifest.txt").write_text(manifest_dump, encoding="utf-8")
    print(f"R58_APK {name} {len(contents)} {meta['sha256']}")


if __name__ == "__main__":
    label = sys.argv[1] if len(sys.argv) > 1 else "t1"
    r57.run = r57.v.run
    r57.v.run = r57.build_tool
    r57.assemble(label, stage_manifest(), OUT, PIN, VERSION, CODE, source, False, application_id=APP_ID)
    verify(OUT / label)
