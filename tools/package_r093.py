"""Assemble the synchronized R0.9.3 release from the verified Android and iOS builds."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import plistlib
import struct
import uuid
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from package_ios_i13 import APP, checksums, entry
from package_r085 import guide
from patch_ds2_clflush import verify_fixed


ROOT = Path(__file__).resolve().parents[1]
TAG = "R0.9.3"
VERSION = "0.85.3"
ANDROID = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
ANDROID_SHA = "0917813a9a94cd85b2397e6b0583d6f721bc14b9d29d3d588c8f51d2e3f2347c"
ANDROID_CERT = "b1131e0bc8aa0d121b259ed7e67829bfd241bd8a48764b37675487ddac720956"
IPA = f"SomJs-DS2-arm64-iOS-{VERSION}-{TAG}-LC.ipa"
SYMBOLS = f"SomJs-DS2-iOS-{TAG}-LC-symbols.zip"
PROFILE_LABEL = "Latter_Brilliant compat"


def verify_settings(data):
    document = json.loads(data)
    if not isinstance(document, list):
        document = next(value for value in document.values() if isinstance(value, list)
                        and any(isinstance(row, dict) and row.get("id") == "mode" for row in value))
    row = next(row for row in document if row["id"] == "mode")
    if row["default"] != 3 or row["values"] != [3, 4, 5, 2, 7] or row["labels"][-1] != PROFILE_LABEL:
        raise ValueError("Invalid Control Scheme registry")


def read_verified(path, sha):
    data = path.read_bytes()
    if entry(data)["sha256"] != sha.lower():
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    return data


def verify_crc(archive):
    bad = archive.testzip()
    if bad:
        raise ValueError(f"CRC failure in {bad}")


def macho_uuid(data):
    magic, cpu, _, _, count, _, _, _ = struct.unpack_from("<8I", data)
    if magic != 0xFEEDFACF or cpu != 0x0100000C:
        raise ValueError("Expected arm64 Mach-O")
    offset = 32
    for _ in range(count):
        command, size = struct.unpack_from("<II", data, offset)
        if command == 0x1B and size == 24:
            return str(uuid.UUID(bytes=data[offset + 8:offset + 24])).upper()
        if size < 8:
            raise ValueError("Invalid Mach-O load command")
        offset += size
    raise ValueError("Mach-O UUID missing")


def checked_entry(archive, name):
    data = archive.read(name)
    verify_fixed(data)
    return data


def android_release(project):
    directory = project / "work/build/latter-brilliant/android-final"
    metadata = json.loads((directory / "package.json").read_text(encoding="utf-8"))
    data = read_verified(directory / metadata["apk"], ANDROID_SHA)
    if (metadata["version"], metadata["code"], metadata["signer"]) != (VERSION, 75, ANDROID_CERT):
        raise ValueError("Unexpected Android signing receipt")
    baseline = project / "work/build/r093-shadow-update/SomJs-DS2-Android-arm64-0.85.3-shadow-update.apk"
    with ZipFile(BytesIO(data)) as archive, ZipFile(baseline) as prior:
        verify_crc(archive)
        verify_settings(archive.read("assets/ds2-settings.json"))
        lib = checked_entry(archive, "lib/arm64-v8a/libds2.so")
        if lib != prior.read("lib/arm64-v8a/libds2.so"):
            raise ValueError("Android render library changed from the tested baseline")
        expected = {"AndroidManifest.xml", "assets/ds2-settings.json", "classes.dex"}
        actual = {name for name in archive.namelist() if not name.startswith("META-INF/")
                  and archive.read(name) != prior.read(name)}
        if set(archive.namelist()) != set(prior.namelist()) or actual != expected:
            raise ValueError(f"Unexpected Android archive changes: {actual}")
    results = (directory / "fixture.txt").read_text(encoding="utf-8")
    if any(line not in results for line in ("PASS 32 Latter_Brilliant compat contacts", "PASS 16 real TouchPad checks for SomJs",
                                             "PASS 16 real TouchPad checks for DV")):
        raise ValueError("Android compatibility fixture incomplete")
    return data, {"packageId": "com.somjs.ds2.android", "build": 75, "signer": ANDROID_CERT,
                  "nativeSha256": entry(lib)["sha256"], "testPresetAssertions": 32}


def ios_release(project, ios_sha, symbols_sha, expected_uuid):
    directory = project / "work/build/latter-brilliant-release/ios-formal-mac-out"
    ipa = read_verified(directory / IPA, ios_sha)
    symbols = read_verified(directory / SYMBOLS, symbols_sha)
    with ZipFile(BytesIO(ipa)) as archive, ZipFile(BytesIO(symbols)) as symbol_archive:
        verify_crc(archive)
        verify_crc(symbol_archive)
        info = plistlib.loads(archive.read(APP + "Info.plist"))
        if (info["CFBundleIdentifier"], info["CFBundleDisplayName"], info["CFBundleShortVersionString"],
            info["CFBundleVersion"], info["MinimumOSVersion"]) != (
                "com.somjs.ds2.ios.lc", "DeadSpace2Port", VERSION, "31", "15.0"):
            raise ValueError("Unexpected iOS application metadata")
        for name in ("ds2-settings.json", "ds2-settings.en.json"):
            verify_settings(archive.read(APP + name))
        executive = checked_entry(archive, APP + "DS2Game")
        paired = macho_uuid(symbol_archive.read("DS2Game.unstripped"))
        if paired != expected_uuid.upper() or macho_uuid(executive) != paired:
            raise ValueError("IPA and symbols UUID mismatch")
        if b"R0.9.3 LC\0" not in executive or b"Shadow + Update Test" in executive:
            raise ValueError("Unexpected iOS launcher version title")
        before = project / "deliverables/Latter-Brilliant-compat" / (
            "SomJs-DS2-arm64-iOS-0.85.3-LatterBrilliantCompat-Test-LC.ipa"
        )
        with ZipFile(before) as prior:
            resources = {n for n in prior.namelist() if "/_CodeSignature/" not in n and n != APP + "DS2Game"}
            if resources != {n for n in archive.namelist() if "/_CodeSignature/" not in n and n != APP + "DS2Game"}:
                raise ValueError("iOS resource list changed")
            for name in resources:
                if prior.read(name) != archive.read(name):
                    raise ValueError(f"Released iOS resource differs from the tested package: {name}")
    fixture = project / "work/build/latter-brilliant/ios/fixture/fixture-evidence/result.txt"
    result = fixture.read_text(encoding="utf-8").strip()
    if result != "PASS LATTER_BRILLIANT_COMPAT_IOS":
        raise ValueError("iOS compatibility fixture incomplete")
    return ipa, symbols, {"bundleId": info["CFBundleIdentifier"], "build": 31, "uuid": paired, "fixture": result}


def kit(platform, installer_name, data, guides, notes):
    name = f"SomJs-DS2-{platform}-{TAG}-Tester.zip"
    members = {installer_name: data, **guides, "release-notes.md": notes}
    members["SHA256SUMS.txt"] = checksums(members)
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        for filename, payload in members.items():
            compression = ZIP_STORED if filename == installer_name else ZIP_DEFLATED
            archive.writestr(ZipInfo(filename), payload, compression)
    data = stream.getvalue()
    with ZipFile(BytesIO(data)) as archive:
        verify_crc(archive)
        if any(archive.read(filename) != payload for filename, payload in members.items()):
            raise ValueError(f"Tester pack member mismatch: {name}")
    return name, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Local workspace with the signed builds")
    parser.add_argument("--ios-sha", required=True)
    parser.add_argument("--symbols-sha", required=True)
    parser.add_argument("--ios-uuid", required=True)
    args = parser.parse_args()
    project = args.project.resolve()
    android, android_meta = android_release(project)
    ipa, symbols, ios_meta = ios_release(project, args.ios_sha, args.symbols_sha, args.ios_uuid)
    guides = {f"DS2-{TAG}-Guide.{lang}.html": guide(lang, TAG) for lang in ("en", "zh-Hans")}
    notes = (ROOT / "docs/versions/r0.9.3-release-notes.md").read_bytes()
    files = {ANDROID: android, IPA: ipa, SYMBOLS: symbols, **guides}
    files.update((kit("Android", ANDROID, android, guides, notes), kit("iOS", IPA, ipa, guides, notes)))
    sha_list = checksums(files)
    dist = project / "deliverables" / TAG
    dist.mkdir(parents=True, exist_ok=True)
    for name, data in {**files, "SHA256SUMS.txt": sha_list}.items():
        dest = dist / name
        if not dest.exists():
            with dest.open("xb") as stream:
                stream.write(data)
        if entry(dest.read_bytes()) != entry(data):
            raise ValueError(f"Delivery readback differs: {name}")
    summary = {"tag": TAG, "title": TAG, "version": VERSION, "channel": "stable", "displayName": "DeadSpace2Port",
               "android": android_meta, "ios": ios_meta, "testControlScheme": PROFILE_LABEL,
               "files": {name: entry(data) for name, data in files.items()}}
    (ROOT / "docs/versions/R0.9.3.json").write_text(json.dumps(summary, indent=2) + "\n",
                                                   encoding="utf-8", newline="\n")
    print(f"{TAG}: {len(files)} verified assets plus checksums")


if __name__ == "__main__":
    main()
