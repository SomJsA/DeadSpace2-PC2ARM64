"""Prepare I12 distribution files and verify that only the intended iOS payload changed."""
from pathlib import Path
import hashlib
import json
import plistlib
import re
import sys
import zipfile

from patch_ds2_clflush import verify_fixed

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch/i12/mac-out"
PREVIOUS = ROOT / "deliverables/IOS-I11"
DIST = ROOT / "deliverables/IOS-I12"
IPA = "SomJs-DS2-arm64-iOS-0.2.33-I12-LC.ipa"
SYMBOLS = "SomJs-DS2-iOS-I12-LC-symbols.zip"
GUIDE = "DS2-iOS-I12-English-Guide.html"
KIT = "SomJs-DS2-iOS-I12-Tester.zip"
APP = "Payload/DS2Game.app/"


def entry(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def run(fixture_passed):
    verify = (BUILD / "verify.txt").read_text(encoding="utf-8")
    payload = {}
    for name in (IPA, SYMBOLS):
        data = (BUILD / name).read_bytes()
        match = re.search(r"(?m)^" + re.escape(name) + r" (\d+) ([\da-f]{64})$", verify)
        assert match and entry(data) == {"bytes": int(match[1]), "sha256": match[2]}, name
        payload[name] = data

    with zipfile.ZipFile(BUILD / IPA) as current, zipfile.ZipFile(PREVIOUS / IPA.replace("0.2.33-I12", "0.2.32-I11")) as prior:
        assert current.testzip() is None and set(current.namelist()) == set(prior.namelist())
        info = plistlib.loads(current.read(APP + "Info.plist"))
        expected = plistlib.loads(prior.read(APP + "Info.plist"))
        expected.update(CFBundleShortVersionString="0.2.33", CFBundleVersion="15")
        assert info == expected and info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
        verify_fixed(current.read(APP + "DS2Game"))
        for name in current.namelist():
            if name not in {APP + "Info.plist", APP + "DS2Game"} and not name.startswith(APP + "_CodeSignature/"):
                assert current.read(name) == prior.read(name), name

    with zipfile.ZipFile(BUILD / SYMBOLS) as current, zipfile.ZipFile(PREVIOUS / SYMBOLS.replace("I12", "I11")) as prior:
        assert current.testzip() is None
        assert current.read("objects.txt") == prior.read("objects.txt")
        assert len(set(current.read("objects.txt").decode().splitlines())) == 806
    uuid = re.findall(r"(?im)^UUID:\s+([a-f0-9-]{36})", verify)
    assert len(uuid) >= 2 and len(set(uuid)) == 1, uuid

    payload[GUIDE] = (PREVIOUS / GUIDE.replace("I12", "I11")).read_text(encoding="utf-8").replace("I11", "I12").encode("utf-8")
    DIST.mkdir(parents=True, exist_ok=True)
    for name, data in payload.items():
        (DIST / name).write_bytes(data)
    kit_contents = {name: payload[name] for name in (IPA, GUIDE)}
    kit_contents["Read Me.txt"] = ("DS2 iOS I12 0.2.33 (15)\n"
                                   f"Open {GUIDE} for installation, updates and community controls.\n"
                                   "Select the existing DS2 iOS app if prompted by LiveContainer. Use without JIT.\n").encode()
    kit_contents["SHA256SUMS.txt"] = checksums(kit_contents)
    kit_path = DIST / KIT
    if not kit_path.exists():
        with zipfile.ZipFile(kit_path, "x") as archive:
            for name, data in kit_contents.items():
                archive.writestr(name, data, zipfile.ZIP_STORED if name == IPA else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(kit_path) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(kit_contents)
        assert all(archive.read(name) == data for name, data in kit_contents.items())
    payload[KIT] = (DIST / KIT).read_bytes()
    (DIST / "SHA256SUMS.txt").write_bytes(checksums(payload))
    if not fixture_passed:
        return
    record = {
        "version": "0.2.33", "build": 15, "tag": "dev-065",
        "bundleId": info["CFBundleIdentifier"], "displayName": info["CFBundleDisplayName"],
        "uuid": uuid[0], "aotObjects": 806, "hostObjects": 70,
        "uiFixture": "pass", "physicalDeviceTested": False,
        "files": {name: entry(data) for name, data in payload.items()},
    }
    (ROOT / "docs/versions/dev-065.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(record))


def checksums(files):
    return "".join(f"{entry(data)['sha256']}  {name}\n" for name, data in files.items()).encode("ascii")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Supply --stage or the path to the I12 UIKit fixture success log")
    fixture_passed = sys.argv[1] != "--stage"
    if fixture_passed:
        assert b"I12_FIXTURE_PASS" in Path(sys.argv[1]).read_bytes()
    run(fixture_passed)
