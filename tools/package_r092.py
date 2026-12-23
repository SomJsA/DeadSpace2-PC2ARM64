"""Verify and assemble the synchronized R0.9.2 Android/iOS release."""

from io import BytesIO
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import re
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from package_ios_i13 import APP, ROOT, checksums, entry
from package_r085 import guide
from patch_ds2_clflush import verify_fixed


TAG = "R0.9.2"
VERSION = "0.85.2"
NAME = "DeadSpace2Port"
ANDROID = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
IOS = f"SomJs-DS2-arm64-iOS-{VERSION}-{TAG}-LC.ipa"
SYMBOLS = f"SomJs-DS2-iOS-{TAG}-LC-symbols.zip"
DIST = ROOT / f"deliverables/{TAG}"
DOCS = ROOT / "docs/versions"
BUILDS = ROOT / "work/build/r092"
PREVIOUS = ROOT / "deliverables/R0.9.1"


def android():
    build = BUILDS / "android/release"
    meta = json.loads((build / "package.json").read_text(encoding="utf-8"))
    apk = (build / ANDROID).read_bytes()
    assert entry(apk) == {key: meta[key] for key in ("bytes", "sha256")}
    assert (meta["version"], meta["code"], meta.get("displayName", NAME), meta.get("appId", "com.somjs.ds2.android")) == (
        VERSION, 73, NAME, "com.somjs.ds2.android"
    )
    assert meta["signer"] == "b1131e0bc8aa0d121b259ed7e67829bfd241bd8a48764b37675487ddac720956"
    with ZipFile(BytesIO(apk)) as current, ZipFile(PREVIOUS / "SomJs-DS2-Android-arm64-0.85.1.apk") as prior:
        assert current.testzip() is None
        retained = {name for name in prior.namelist() if name.startswith(("assets/", "lib/"))}
        assert retained == {name for name in current.namelist() if name.startswith(("assets/", "lib/"))}
        for name in retained:
            if name != "lib/arm64-v8a/libds2.so":
                assert current.read(name) == prior.read(name), name
        verify_fixed(current.read("lib/arm64-v8a/libds2.so"))
    return apk, {
        "packageId": meta.get("appId", "com.somjs.ds2.android"),
        "build": meta["code"],
        "signer": meta["signer"],
        "qteInputGapFixed": True,
        "offlineProfiles": ["SomJs", "DV"],
    }


def ios():
    build = BUILDS / "ios/mac-out"
    ipa_path = build / IOS
    symbols_path = build / SYMBOLS
    if not ipa_path.exists():
        candidates = sorted(build.glob(f"*{VERSION}*{TAG}*LC.ipa"))
        assert len(candidates) == 1, candidates
        ipa_path = candidates[0]
    if not symbols_path.exists():
        candidates = sorted(build.glob(f"*{TAG}*symbols.zip"))
        assert len(candidates) == 1, candidates
        symbols_path = candidates[0]
    ipa = ipa_path.read_bytes()
    symbols = symbols_path.read_bytes()
    with ZipFile(BytesIO(ipa)) as current:
        assert current.testzip() is None
        info = plistlib.loads(current.read(APP + "Info.plist"))
        assert (info["CFBundleDisplayName"], info["CFBundleName"], info["CFBundleShortVersionString"],
                info["CFBundleVersion"], info["CFBundleIdentifier"], info["CFBundleExecutable"]) == (
            NAME, NAME, VERSION, "28", "com.somjs.ds2.ios.lc", "DS2Game")
        verify_fixed(current.read(APP + "DS2Game"))
    manifest_path = build / "artifact-sha256.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if manifest:
        artifacts = manifest.get("artifacts", {})
        assert artifacts.get(ipa_path.name) == entry(ipa)
        assert artifacts.get(symbols_path.name) == entry(symbols)
        assert manifest.get("strict_ad_hoc", False)
        assert manifest.get("aot", {}).get("total") == 806
    object_meta_path = build / "r092-object-verification.json"
    object_meta = json.loads(object_meta_path.read_text(encoding="utf-8"))
    assert object_meta["aot_count"] == 806 and object_meta["host_count"] == 71
    uuid_text = (build / "uuid.txt").read_text(encoding="utf-8")
    uuid_match = re.search(r"UUID:\s*([0-9A-Fa-f-]{36})", uuid_text)
    assert uuid_match
    fixture_result = (BUILDS / "ios/fixture/result-actor-gap.txt").read_text(encoding="utf-8").strip()
    assert fixture_result == "PASS R0.9.2_ACTOR_GAP_SOMJS_DV"
    return ipa, symbols, {
        "bundleId": info["CFBundleIdentifier"],
        "build": int(info["CFBundleVersion"]),
        "uuid": uuid_match.group(1).upper(),
        "ipa": entry(ipa),
        "symbols": entry(symbols),
        "qteInputGapFixed": True,
        "fixture": fixture_result,
    }, ipa_path.name, symbols_path.name


def kit(platform, installer, binary, guides, notes):
    name = f"SomJs-DS2-{platform}-{TAG}-Tester.zip"
    members = {installer: binary, **guides, "release-notes.md": notes}
    members["SHA256SUMS.txt"] = checksums(members)
    with ZipFile(DIST / name, "w") as archive:
        for filename, data in members.items():
            archive.writestr(ZipInfo(filename), data, ZIP_STORED if filename == installer else ZIP_DEFLATED)
    with ZipFile(DIST / name) as archive:
        assert archive.testzip() is None and all(archive.read(name) == data for name, data in members.items())
    return name, (DIST / name).read_bytes()


def main():
    android_data, android_meta = android()
    ios_data, symbols_data, ios_meta, ipa_name, symbols_name = ios()
    DIST.mkdir(parents=True, exist_ok=True)
    guides = {f"DS2-{TAG}-Guide.{lang}.html": guide(lang, TAG) for lang in ("en", "zh-Hans")}
    notes = (DOCS / f"{TAG.lower()}-release-notes.md").read_bytes()
    files = {ANDROID: android_data, ipa_name: ios_data, symbols_name: symbols_data, **guides}
    files.update((kit("Android", ANDROID, android_data, guides, notes), kit("iOS", ipa_name, ios_data, guides, notes)))
    for name, data in files.items():
        (DIST / name).write_bytes(data)
    (DIST / "SHA256SUMS.txt").write_bytes(checksums(files))
    summary = {
        "tag": TAG,
        "title": TAG,
        "version": VERSION,
        "channel": "stable",
        "displayName": NAME,
        "android": android_meta,
        "ios": ios_meta,
        "files": {name: entry(data) for name, data in files.items()},
    }
    (DOCS / f"{TAG}.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{TAG}: {len(files)} artifacts verified in {DIST}")


if __name__ == "__main__":
    main()
