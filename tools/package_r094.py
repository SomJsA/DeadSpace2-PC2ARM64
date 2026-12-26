"""Verify R0.9.4 against the signed Android candidate and the dev-073 iOS build."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import plistlib
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from latter_brilliant_guide import offline_page
from package_ios_i13 import APP, ROOT, checksums, entry
from package_r085 import guide
from package_r093 import (ANDROID_CERT, checked_entry, macho_uuid, read_verified,
                          verify_crc, verify_settings)

TAG = "R0.9.4"
VERSION = "0.85.4"
APK = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
IPA = f"SomJs-DS2-arm64-iOS-{VERSION}-{TAG}-LC.ipa"
SYMBOLS = f"SomJs-DS2-iOS-{TAG}-LC-symbols.zip"
APK_SHA = "1dd38ddd5b5b410ceb675bf3e3e4e64cf80eb43d05fc3f476c36c67c715cea83"
BASE_APK_SHA = "feb3f52c8fea86c05ef2c0cc891e0c1a8fb1224337e0fe31b312660cf139974d"
IPA_SHA = "7490caf693379851ad78ea4e09bd216c3ce718700c5057531b412dca3155e2b2"
SYMBOLS_SHA = "d415e8ffb3b6eee9c7affd74e00832c9c04e55d8d206772e2e02a0fed6307b14"
IOS_UUID = "70130BF2-C189-3BDF-87A8-2C66E83EDC89"
DOCS = ROOT / "docs/versions"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def compare(package, previous, expected):
    verify_crc(package)
    require(len(set(package.namelist())) == len(package.namelist()), "Duplicate archive entry")
    require(set(package.namelist()) == set(previous.namelist()), "Unexpected archive members")
    changed = {name for name in package.namelist() if package.read(name) != previous.read(name)}
    require(changed == expected, f"Unexpected changes: {sorted(changed)}")


def android(project):
    folder = project / "work/build/r094/android"
    data = read_verified(folder / APK, APK_SHA)
    metadata = json.loads((folder / "package.json").read_bytes())
    require((metadata["application_id"], metadata["version"], metadata["code"],
             metadata["signer"], metadata["sha256"], metadata["fixture"]) ==
            ("com.somjs.ds2.android", VERSION, 79, ANDROID_CERT, APK_SHA, False), "Android receipt")
    old = project / "work/build/rumble/android-b78"
    baseline = read_verified(old / json.loads((old / "package.json").read_bytes())["apk"], BASE_APK_SHA)
    with ZipFile(BytesIO(data)) as z, ZipFile(BytesIO(baseline)) as prior:
        # Re-signing the new manifest also refreshes the JAR signature entries.
        compare(z, prior, {"AndroidManifest.xml", "META-INF/MANIFEST.MF", "META-INF/DS2.RSA", "META-INF/DS2.SF"})
        lib = checked_entry(z, "lib/arm64-v8a/libds2.so")
        settings = z.read("assets/ds2-settings.json")
        verify_settings(settings)
        opts = json.loads(settings)["items"]
        require([(row["id"], row["default"]) for row in opts[-3:]] ==
                [("rumbleEnabled", 0), ("rumbleMode", 0), ("rumbleStrength", 70)], "Rumble defaults")
        require(not any(n.startswith("assets/qa/") for n in z.namelist()), "Fixture content")
    tests = (folder / "tests.txt").read_text(encoding="utf-8")
    for check in ("45 LB_TOP_LEFT_USE_ANDROID", "16 real TouchPad checks for SomJs",
                  "16 real TouchPad checks for DV", "RUMBLE_ENGINE", "AndroidRumble", "hardware state"):
        require("PASS " + check in tests, check)
    return data, {"packageId": metadata["application_id"], "build": 79, "signer": ANDROID_CERT,
                  "nativeSha256": entry(lib)["sha256"], "testPresetAssertions": 45,
                  "identicalPayloadToBuild": 78, "gameVibrationDefault": False}


def ios(project):
    folder = project / "work/build/r094/ios/mac-out"
    data = read_verified(folder / IPA, IPA_SHA)
    symbols = read_verified(folder / SYMBOLS, SYMBOLS_SHA)
    evidence = json.loads((folder / "evidence/production-verification.json").read_bytes())
    require(evidence["aot_identical"] == 806 and evidence["host_unchanged"] == 69 and
            set(evidence["host_changed"]) == {"DS2Preferences.m", "ios_main.m"} and
            evidence["signature"] == "strict ad hoc", "iOS build receipt")
    old = json.loads((DOCS / "dev-073.json").read_bytes())
    base = next(name for name in old["files"] if name.endswith(".ipa"))
    before = read_verified(project / "deliverables/dev-073" / base, old["files"][base]["sha256"])
    with ZipFile(BytesIO(data)) as z, ZipFile(BytesIO(before)) as prior, ZipFile(BytesIO(symbols)) as syms:
        compare(z, prior, {APP + n for n in ["DS2Game", "Info.plist", "_CodeSignature/CodeResources"]})
        verify_crc(syms)
        require(set(syms.namelist()) == {"DS2Game.map", "DS2Game.unstripped", "ios.rsp", "objects.txt"},
                "Symbol archive contents")
        info = plistlib.loads(z.read(APP + "Info.plist"))
        require((info["CFBundleIdentifier"], info["CFBundleDisplayName"], info["CFBundleShortVersionString"],
                 info["CFBundleVersion"], info["MinimumOSVersion"]) ==
                ("com.somjs.ds2.ios.lc", "DeadSpace2Port", VERSION, "34", "15.0"), "IPA metadata")
        executable = checked_entry(z, APP + "DS2Game")
        require(macho_uuid(executable) == macho_uuid(syms.read("DS2Game.unstripped")) == IOS_UUID,
                "Symbols must match the release")
        require(b"R0.9.4 LC\0" in executable and b"R0.9.4 0.85.4 launch" in executable, "iOS label")
        for name in ("ds2-settings.json", "ds2-settings.en.json"):
            verify_settings(z.read(APP + name))
    return data, symbols, {"bundleId": info["CFBundleIdentifier"], "build": 34, "uuid": IOS_UUID,
                           "controlsVerifiedOn": "dev-073 (33)", "controlObjectUnchanged": True}


def kit(platform, installer, data, guides, notes):
    members = {installer: data, **guides, "release-notes.md": notes}
    members["SHA256SUMS.txt"] = checksums(members)
    output = BytesIO()
    with ZipFile(output, "w") as z:
        for name, payload in members.items():
            zi = ZipInfo(name, (2026, 12, 26, 0, 0, 0))
            z.writestr(zi, payload, ZIP_STORED if name == installer else ZIP_DEFLATED)
    result = output.getvalue()
    with ZipFile(BytesIO(result)) as z:
        verify_crc(z)
        require(z.namelist() == list(members) and all(z.read(n) == b for n, b in members.items()),
                f"{platform} tester ZIP mismatch")
    return f"SomJs-DS2-{platform}-{TAG}-Tester.zip", result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Local project containing the completed signed builds")
    args = parser.parse_args()
    project = args.project.resolve()
    apk, android_info = android(project)
    ipa, symbols, ios_info = ios(project)
    print("PASS Android and iOS release payloads and paired symbols")
    index = json.loads((ROOT / "community-controls/index.json").read_bytes())
    for platform, name in [("android", APK), ("ios", IPA)]:
        item = index[platform]
        require((item["tag"], item["version"], item["asset"]) == (TAG, VERSION, name) and
                item["url"].endswith("/releases/tag/" + TAG) and item["notesZh"] and item["notesEn"],
                f"{platform} update index")
    notes = (DOCS / "r0.9.4-release-notes.md").read_bytes()
    guides = {f"DS2-{TAG}-Guide.{lang}.html": guide(lang, TAG) for lang in ("en", "zh-Hans")}
    for doc in [notes, *guides.values()]:
        for word in [VERSION, "dev-073", "Latter_Brilliant", "DS2-log-", "DS2-iOS-diagnostics-", "Helio G99"]:
            require(word.encode() in doc, "Missing guide content: " + word)
    files = {APK: apk, IPA: ipa, SYMBOLS: symbols, **guides}
    files.update([kit("Android", APK, apk, guides, notes), kit("iOS", IPA, ipa, guides, notes)])
    # Standalone control guides supplement the signed-release kits.
    files[f"DS2-{TAG}-Latter-Brilliant.html"] = offline_page(TAG)
    for name, checksum in {
        "DS2-R0.9.4-Latter-Brilliant.zh-Hans.png": "68a2c8d46be7cc2ed41807caf4f1a1ff70f3e6d96c3254b305453bbc140319ba",
        "DS2-R0.9.4-Latter-Brilliant.en.png": "9f88bd90e69a426865d79c66a3fae97daecf4e68b73985f93189376bcebd3b03",
    }.items():
        files[name] = read_verified(project / "work/build/r094/lb" / name, checksum)
    files["SHA256SUMS.txt"] = checksums(files)
    dist = project / "deliverables" / TAG
    dist.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        target = dist / name
        if not target.exists():
            with target.open("xb") as f:
                f.write(content)
        read_verified(target, entry(content)["sha256"])
    require(set(p.name for p in dist.iterdir()) == set(files), "Unexpected release directory contents")
    record = {"tag": TAG, "title": "R0.9.4 正式版", "version": VERSION, "channel": "stable",
              "displayName": "DeadSpace2Port", "incorporates": "dev-073", "android": android_info,
              "ios": ios_info, "testControlScheme": "Latter_Brilliant compat",
              "files": {name: entry(data) for name, data in files.items()}}
    (DOCS / (TAG + ".json")).write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8", newline="\n")
    print(f"PASS {TAG} {len(files)} assets, bilingual guides, both kits, update metadata and checksums")


if __name__ == "__main__":
    main()
