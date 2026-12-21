"""Verify the published-platform R0.9.1 inputs and assemble both tester kits."""

from io import BytesIO
import json
import plistlib
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from PIL import Image, ImageChops

from package_ios_i13 import APP, ROOT, checksums, entry
from package_r085 import guide
from patch_ds2_clflush import verify_fixed


TAG = "R0.9.1"
VERSION = "0.85.1"
NAME = "DeadSpace2Port"
ANDROID = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
IOS = f"SomJs-DS2-arm64-iOS-{VERSION}-{TAG}-LC.ipa"
SYMBOLS = f"SomJs-DS2-iOS-{TAG}-LC-symbols.zip"
DIST = ROOT / f"deliverables/{TAG}"
DOCS = ROOT / "docs/versions"
BUILDS = ROOT / "work/build/r091"
PREVIOUS = ROOT / "deliverables/R0.9"


def android():
    build = BUILDS / "android-cover"
    meta = json.loads((build / "package.json").read_text(encoding="utf-8"))
    previous = json.loads((DOCS / "R0.9.json").read_text(encoding="utf-8"))
    apk = (build / ANDROID).read_bytes()
    assert entry(apk) == {key: meta[key] for key in ("bytes", "sha256")}
    assert (meta["version"], meta["code"], meta["displayName"]) == (VERSION, 69, NAME)
    assert meta["signer"] == previous["android"]["signer"]
    assert meta["appId"] == previous["android"]["packageId"]
    with ZipFile(BytesIO(apk)) as current, ZipFile(PREVIOUS / "SomJs-DS2-Android-arm64-0.85.apk") as prior:
        assert current.testzip() is None
        retained = {name for name in prior.namelist() if name.startswith(("assets/", "lib/"))}
        assert retained == {name for name in current.namelist() if name.startswith(("assets/", "lib/"))}
        assert all(current.read(name) == prior.read(name) for name in retained)
        verify_fixed(current.read("lib/arm64-v8a/libds2.so"))
        for name in ("port_icon", "port_icon_background", "port_icon_foreground"):
            resource, = [path for path in current.namelist() if path.endswith(f"/{name}.png")]
            with Image.open(BytesIO(current.read(resource))) as compiled, Image.open(build / f"icon/android/{name}.png") as source:
                rgba_diff = ImageChops.difference(compiled.convert("RGBA"), source.convert("RGBA"))
                assert compiled.size == source.size and all(channel.getbbox() is None for channel in rgba_diff.split()), name
    return apk, {"packageId": meta["appId"], "build": meta["code"], "signer": meta["signer"],
                 "testedSaveChecksPerScheme": 16, "nativeAndGameAssetsIdenticalToR0.9": True}


def ios():
    build = BUILDS / "ios/mac-out-cover"
    meta = json.loads((build / "artifact-sha256.json").read_text(encoding="utf-8"))
    ipa = (build / IOS).read_bytes()
    assert entry(ipa) == meta["artifacts"][IOS]
    assert entry((build / SYMBOLS).read_bytes()) == meta["artifacts"][SYMBOLS]
    assert meta["strict_ad_hoc"] and meta["ipa_crc"] and meta["symbols_crc"]
    assert not meta["aot"]["changed"] and meta["aot"]["total"] == 806
    assert meta["host"]["total"] == 71
    assert set(meta["host"]["changed"]) == {"ios_main.m", "DS2Preferences.m", "DS2GitHub.m"}
    with ZipFile(BytesIO(ipa)) as current, ZipFile(PREVIOUS / "SomJs-DS2-arm64-iOS-0.85-R0.9-LC.ipa") as prior:
        assert current.testzip() is None and set(current.namelist()) == set(prior.namelist())
        info = plistlib.loads(current.read(APP + "Info.plist"))
        assert (info["CFBundleDisplayName"], info["CFBundleName"], info["CFBundleShortVersionString"],
                info["CFBundleVersion"], info["CFBundleIdentifier"], info["CFBundleExecutable"]) == (
                    NAME, NAME, VERSION, "25", "com.somjs.ds2.ios.lc", "DS2Game")
        png = sorted((BUILDS / "icon/ios").glob("Icon*.png"))
        assert len(png) == 4
        icons = {APP + path.name: path.read_bytes() for path in png}
        assert all(current.read(name) == data for name, data in icons.items())
        allowed = {*icons, APP + "Info.plist", APP + "DS2Game", APP + "_CodeSignature/CodeResources"}
        assert all(current.read(name) == prior.read(name) for name in prior.namelist() if name not in allowed)
        verify_fixed(current.read(APP + "DS2Game"))
    return ipa, {"bundleId": info["CFBundleIdentifier"], "build": 25, "uuid": meta["uuid"],
                 "aotInputsIdenticalToR0.9": 806, "phoneGameplayTested": False}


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
    apk, android_meta = android()
    ipa, ios_meta = ios()
    DIST.mkdir(parents=True, exist_ok=True)
    guides = {f"DS2-{TAG}-Guide.{lang}.html": guide(lang, TAG) for lang in ("en", "zh-Hans")}
    notes = (DOCS / f"{TAG.lower()}-release-notes.md").read_bytes()
    files = {ANDROID: apk, IOS: ipa, **guides}
    files.update((kit("Android", ANDROID, apk, guides, notes), kit("iOS", IOS, ipa, guides, notes)))
    for name, data in files.items():
        (DIST / name).write_bytes(data)
    (DIST / "SHA256SUMS.txt").write_bytes(checksums(files))
    summary = {"tag": TAG, "title": TAG, "version": VERSION, "channel": "stable", "displayName": NAME,
               "android": android_meta, "ios": ios_meta,
               "files": {name: entry(data) for name, data in files.items()}}
    (DOCS / f"{TAG}.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{TAG}: {len(files)} artifacts verified in {DIST}")


if __name__ == "__main__":
    main()
