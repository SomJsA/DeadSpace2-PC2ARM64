"""Verify the lighting update and assemble the Android and iOS R0.9.5 release."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import plistlib
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from latter_brilliant_guide import NAME as GUIDE, offline_page
from package_ios_i13 import APP, ROOT, checksums, entry
from package_r085 import guide
from package_r093 import (ANDROID_CERT, checked_entry, macho_uuid, read_verified,
                          verify_crc, verify_settings)
from package_r094 import compare, require

TAG, VERSION = "R0.9.5", "0.85.5"
DOCS = ROOT / "docs/versions"
APK = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
IPA = f"SomJs-DS2-arm64-iOS-{VERSION}-{TAG}-LC.ipa"
SYMBOLS = f"SomJs-DS2-iOS-{TAG}-LC-symbols.zip"
APK_SHA = "1a43bd312fcba0bc1869b7a248b2560b8b798a24826e405951ee863c58266e09"
LIB_SHA = "b72ae0bebe92ba171d07570e2bd89fd700b4880b9d2f71787ff0205a44dbcd5a"
IPA_SHA = "01795add367cefb3859901a449d01269e61c13afbcdd1721e5663586437981eb"
SYMBOLS_SHA = "1bae1ba5b1060cbcf2f3acda498af449a5f79bfd7ee48a4ea60cd8366e0c0582"
IOS_UUID = "934DAAAF-C206-3E54-AE82-47C4CFB2243E"
ART = {"en": "d37660d9d3f6556ede3dd88a05282c90fd18d01c3baf566072dcabb8c0a9050a",
       "zh-Hans": "e1d69f095a8b6029de1a20effee57ced23afd3daae0573f71d54ec92d985fb53"}


def read_json(path):
    return json.loads(path.read_bytes())


def prior(project, extension):
    old = read_json(DOCS / "R0.9.4.json")["files"]
    name, = [key for key in old if key.endswith(extension)]
    source = project / "work/build/r094" / ("android" if extension == ".apk" else "ios/mac-out")
    return read_verified(source / name, old[name]["sha256"])


def android(project):
    folder = project / "work/build/r095/android"
    data = read_verified(folder / APK, APK_SHA)
    meta = read_json(folder / "package.json")
    require((meta["application_id"], meta["version"], meta["code"], meta["signer"],
             meta["sha256"], meta["fixture"]) ==
            ("com.somjs.ds2.android", VERSION, 83, ANDROID_CERT, APK_SHA, False), "Android receipt")
    signed = {"AndroidManifest.xml", "META-INF/MANIFEST.MF", "META-INF/DS2.RSA", "META-INF/DS2.SF"}
    lib = "lib/arm64-v8a/libds2.so"
    with ZipFile(BytesIO(data)) as z, ZipFile(BytesIO(prior(project, ".apk"))) as previous:
        compare(z, previous, signed | {lib})
        native = checked_entry(z, lib)
        require(entry(native)["sha256"] == LIB_SHA, "Wrong Android renderer")
        require(b"ds2DF24(" in native and b"[r094-" not in native, "Unexpected probe or shader")
        settings = z.read("assets/ds2-settings.json")
        verify_settings(settings)
        require([(row["id"], row["default"]) for row in read_items(settings)[-3:]] ==
                [("rumbleEnabled", 0), ("rumbleMode", 0), ("rumbleStrength", 70)], "Rumble defaults")
    tests = (folder / "tests.txt").read_text(encoding="utf-8")
    for check in ("45 LB_TOP_LEFT_USE_ANDROID", "16 real TouchPad checks for SomJs",
                  "16 real TouchPad checks for DV", "RUMBLE_ENGINE", "AndroidRumble", "hardware state"):
        require("PASS " + check in tests, check)
    return data, {"packageId": meta["application_id"], "build": 83, "signer": ANDROID_CERT,
                  "nativeSha256": LIB_SHA, "testPresetAssertions": 45, "gameVibrationDefault": False}


def read_items(data):
    return json.loads(data)["items"]


def ios(project):
    folder = project / "work/build/r095/ios/mac-out"
    data = read_verified(folder / IPA, IPA_SHA)
    symbols = read_verified(folder / SYMBOLS, SYMBOLS_SHA)
    receipt = read_json(folder / "RESULT.json")
    require(receipt["aot_byte_identical"] == 806 and receipt["host_byte_identical"] == 69 and
            set(receipt["host_changed"]) == {"DS2Preferences.m", "ios_main.m"} and
            receipt["ad_hoc_strict"] and receipt["recorder_markers_absent"] and
            receipt["uuid"] == IOS_UUID, "Unexpected changes from iOS build 37")
    with ZipFile(BytesIO(data)) as z, ZipFile(BytesIO(prior(project, ".ipa"))) as previous, \
            ZipFile(BytesIO(symbols)) as syms:
        compare(z, previous, {APP + n for n in ("DS2Game", "Info.plist", "_CodeSignature/CodeResources")})
        verify_crc(syms)
        require(sorted(syms.namelist()) == sorted(["DS2Game.map", "DS2Game.unstripped", "ios.rsp", "objects.txt"]),
                "Symbols archive contents")
        info = plistlib.loads(z.read(APP + "Info.plist"))
        require((info["CFBundleIdentifier"], info["CFBundleDisplayName"], info["CFBundleShortVersionString"],
                 info["CFBundleVersion"], info["MinimumOSVersion"]) ==
                ("com.somjs.ds2.ios.lc", "DeadSpace2Port", VERSION, "38", "15.0"), "IPA metadata")
        binary = checked_entry(z, APP + "DS2Game")
        require(macho_uuid(binary) == macho_uuid(syms.read("DS2Game.unstripped")) == IOS_UUID, "Symbol UUID")
        require(b"R0.9.5 LC\0" in binary and b"R0.9.5 0.85.5 launch" in binary and
                b"[ios-depth]" in binary and b"[r094-" not in binary and b"ch1-live-" not in binary, "iOS content")
        for name in ("ds2-settings.json", "ds2-settings.en.json"):
            verify_settings(z.read(APP + name))
    return data, symbols, {"bundleId": info["CFBundleIdentifier"], "build": 38, "uuid": IOS_UUID}


def kit(platform, installer, data, guides, notes):
    members = {installer: data, **guides, "release-notes.md": notes}
    members["SHA256SUMS.txt"] = checksums(members)
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, content in members.items():
            info = ZipInfo(name, (2026, 12, 26, 0, 0, 0))
            archive.writestr(info, content, ZIP_STORED if name == installer else ZIP_DEFLATED)
    zipped = output.getvalue()
    with ZipFile(BytesIO(zipped)) as archive:
        verify_crc(archive)
        require(archive.namelist() == list(members) and all(archive.read(k) == v for k, v in members.items()),
                f"Unexpected {platform} tester content")
    return f"SomJs-DS2-{platform}-{TAG}-Tester.zip", zipped


def render_guide(lang):
    data = guide(lang, TAG)
    # Keep package IDs, long preset names and English words within narrow table cells.
    style = b"td,th,h1,h2,h3,li,p{overflow-wrap:anywhere} @media(max-width:480px){td,th{padding:.45em;font-size:.93rem}}"
    require(data.count(b"</style>") == 1, "Guide layout template")
    return data.replace(b"</style>", style + b"</style>")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Local project with signed packages and their build records")
    project = parser.parse_args().project.resolve()
    apk, android_info = android(project)
    ipa, symbols, ios_info = ios(project)
    print("PASS Android and iOS payloads, metadata and paired symbols")
    index = read_json(ROOT / "community-controls/index.json")
    for platform, name in (("android", APK), ("ios", IPA)):
        item = index[platform]
        require((item["tag"], item["version"], item["asset"]) == (TAG, VERSION, name)
                and item["url"].endswith("/releases/tag/" + TAG) and item["notesZh"]
                and item["notesEn"] and item["notes"] == " ".join(item["notesEn"]), platform + " update index")
    notes = (DOCS / "r0.9.5-release-notes.md").read_bytes()
    guides = {f"DS2-{TAG}-Guide.{lang}.html": render_guide(lang) for lang in ("en", "zh-Hans")}
    for doc in [notes, *guides.values()]:
        for word in (VERSION, "83", "38", "Latter_Brilliant", "DS2-log-", "DS2-iOS-diagnostics-", "FXAA"):
            require(word.encode() in doc, "Missing guide content " + word)
    guides[GUIDE + ".html"] = offline_page(TAG)
    files = {APK: apk, IPA: ipa, SYMBOLS: symbols, **guides}
    files.update([kit("Android", APK, apk, guides, notes), kit("iOS", IPA, ipa, guides, notes)])
    for lang, checksum in ART.items():
        name = f"{GUIDE}.{lang}.png"
        files[name] = read_verified(project / "work/build/r095/lb" / name, checksum)
    files["SHA256SUMS.txt"] = checksums(files)
    dist = project / "deliverables" / TAG
    dist.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        target = dist / name
        if not target.exists():
            with target.open("xb") as f:
                f.write(content)
        read_verified(target, entry(content)["sha256"])
    require(set(p.name for p in dist.iterdir()) == set(files), "Unexpected release files")
    record = {"tag": TAG, "title": TAG + " 正式版", "version": VERSION, "channel": "stable",
              "displayName": "DeadSpace2Port", "android": android_info, "ios": ios_info,
              "testControlScheme": "Latter_Brilliant compat",
              "files": {name: entry(data) for name, data in files.items()}}
    (DOCS / (TAG + ".json")).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8", newline="\n")
    print(f"PASS {TAG} {len(files)} assets, bilingual guides, both tester kits and checksums")


if __name__ == "__main__":
    main()
