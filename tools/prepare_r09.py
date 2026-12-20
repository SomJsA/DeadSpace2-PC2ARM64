"""Prepare the 0.85 Android build and the LC delta for the R0.9 test release."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build"
OUT = BUILD / "r09"
PATCHES = ROOT / "work/r09"
VERSION = "0.85"
TAG = "R0.9"
ANDROID_BASE_SHA = "e8229055129828f11f19596cae55bcf41591905905a9ea915093c2032f8d7568"
IOS_SCREEN_BASE_SHA = "d86e9f0e1c96ff956e925abcdd4dc23fa6ed1d228c7fecf2344d1eda5abc351e"
IOS_LAYERS = (
    "i11/i11-launcher.zip", "i12/i12-touch-booleans.zip", "i13/i13-controls-mrt.zip",
    "i14/i14-native-thermal.zip", "i15/i15-flare-audio.zip", "i16/i16-input-context.zip",
    "i17/i17-game-menu-context.zip", "i18/i18-audio-period.zip", "i19/i19-position-invariance.zip",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def patch_files(kind):
    patch = PATCHES / f"{kind}.patch"
    paths = re.findall(r"(?m)^\+\+\+ b/([A-Za-z0-9_.-]+)$", patch.read_text(encoding="utf-8"))
    if not paths or len(set(paths)) != len(paths):
        raise ValueError(f"Invalid {kind} patch paths")
    return patch, paths


def apply_patch(directory, patch, paths):
    for name in paths:
        source = directory / name
        text = source.read_text(encoding="utf-8")
        source.write_text(text, encoding="utf-8", newline="\n")
    subprocess.run(["git", "apply", "--no-index", "--whitespace=error", str(patch)], cwd=directory, check=True)


def android(label):
    sys.path.insert(0, str(ROOT / "work/android/controls"))
    import build77_touch_state as controls

    base = BUILD / "d84/t1"
    parent = json.loads((base / "package.json").read_text(encoding="utf-8"))
    assert parent['sha256'] == ANDROID_BASE_SHA
    parent['apk'] = "R64/SomJs-DS2-Android-arm64-0.2.64.apk"
    prior = ROOT / "deliverables" / parent['apk']
    assert sha(prior.read_bytes()) == ANDROID_BASE_SHA
    work = OUT / "android"
    staging = work / "r64-base"
    staging.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(base / "AndroidManifest.xml", staging / "AndroidManifest.xml")
    (staging / "package.json").write_text(json.dumps(parent, indent=2)+"\n", encoding="utf-8")
    patch, paths = patch_files("android")

    def source(destination):
        shutil.copytree(base / "src", destination)
        apply_patch(destination, patch, paths)

    assets = {}
    with ZipFile(prior) as archive:
        for profile in ("somjs", "dv"):
            name = f"assets/controls/{profile}.json"
            settings = json.loads(archive.read(name))
            settings.update(flightMode="follow", flightActions=[10, 3, 6, 5])
            target = staging / (profile + ".json")
            target.write_text(json.dumps(settings, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            assets[name] = target

    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, staging, work, ANDROID_BASE_SHA, VERSION, 67, source, False,
                      assets, application_id="com.somjs.ds2.android")
    signed = work / label / f"DS2Game-arm64-{VERSION}.apk"
    shutil.copyfile(signed, signed.with_name(f"SomJs-DS2-Android-arm64-{VERSION}.apk"))


def ios():
    patch, paths = patch_files("ios")
    old = {}
    for layer in IOS_LAYERS:
        with ZipFile(BUILD / "ios-touch" / layer) as archive:
            names = set(archive.namelist())
            for name in paths:
                if f"ios/{name}" in names:
                    old[name] = archive.read(f"ios/{name}")
    screen = (OUT / "ios/hud-preimage/ios_screen.m").read_bytes()
    assert sha(screen) == IOS_SCREEN_BASE_SHA
    old['ios_screen.m'] = screen
    assert set(old) == set(paths)
    work = OUT / "ios"
    sources = work / "overlay"
    sources.mkdir(parents=True, exist_ok=True)
    for name, data in old.items():
        (sources / name).write_bytes(data)
    apply_patch(sources, patch, paths)
    info = plistlib.loads((sources / "Info.plist").read_bytes())
    assert (info['CFBundleShortVersionString'], info['CFBundleVersion'], info['CFBundleIdentifier']) == (
        VERSION, '23', 'com.somjs.ds2.ios.lc')
    manifest, payload = {}, {}
    for name in sorted(paths,key=str.casefold):
        data = (sources / name).read_bytes()
        assert data != old[name]
        member = f"ios/{name}"
        manifest[member] = {"before": sha(old[name]), "after": sha(data)}
        payload[member] = data
    output = work / "r09-085-ios-delta.zip"
    pending = output.with_suffix(".new.zip")
    with ZipFile(pending, "w") as archive:
        archive.writestr(ZipInfo("manifest.json"), json.dumps(manifest, indent=2)+"\n", ZIP_DEFLATED)
        for member, data in payload.items():
            archive.writestr(ZipInfo(member), data, ZIP_DEFLATED)
    pending.replace(output)
    print(output, output.stat().st_size, sha(output.read_bytes()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("platform", choices=("android", "ios"))
    parser.add_argument("--label", default="t2")
    args = parser.parse_args()
    if args.platform == "android":
        android(args.label)
    else:
        ios()
