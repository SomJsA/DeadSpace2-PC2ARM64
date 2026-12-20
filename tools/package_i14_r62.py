"""Verify I14 or R62 and assemble the matching tester package and release metadata."""

import io
import json
from pathlib import Path
import plistlib
import re
import sys
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from package_ios_i13 import APP, ROOT, checksums, entry
from patch_ds2_clflush import verify_fixed

DIST = ROOT / "deliverables"
IOS_BASE = "SomJs-DS2-arm64-iOS-0.2.34-I13-LC.ipa"
ANDROID_BASE = "SomJs-DS2-Android-arm64-0.2.61.apk"


def release_files(directory, kit_name, package_name, guide_names, payload, readme):
    directory.mkdir(parents=True, exist_ok=True)
    packaged = {name: payload[name] for name in (package_name, *guide_names)}
    packaged["Read Me.txt"] = readme.encode("utf-8")
    packaged["SHA256SUMS.txt"] = checksums(packaged)
    kit = io.BytesIO()
    with ZipFile(kit, "w") as archive:
        for name, data in packaged.items():
            archive.writestr(ZipInfo(name), data, ZIP_STORED if name == package_name else ZIP_DEFLATED)
    with ZipFile(kit) as archive:
        assert archive.testzip() is None and archive.namelist() == list(packaged)
        assert all(archive.read(name) == data for name, data in packaged.items())
    payload[kit_name] = kit.getvalue()
    for name, data in payload.items():
        (directory / name).write_bytes(data)
    (directory / "SHA256SUMS.txt").write_bytes(checksums(payload))
    return {name: entry(data) for name, data in payload.items()}


def write_record(tag, record):
    (ROOT / "docs/versions" / (tag + ".json")).write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(record))


def ios():
    root = ROOT / "work/build/ios-touch/i14"
    build = root / "mac-out"
    prior = DIST / "IOS-I13"
    ipa = IOS_BASE.replace("0.2.34-I13", "0.2.35-I14")
    symbols = "SomJs-DS2-iOS-I14-LC-symbols.zip"
    guide = "DS2-iOS-I14-English-Guide.html"
    verified = json.loads((build / "verified-build.json").read_text(encoding="utf-8"))
    payload = {}
    for name, field in ((ipa, "ipa"), (symbols, "symbols")):
        payload[name] = (build / name).read_bytes()
        assert verified[field] == {"file": name, **entry(payload[name])}
    with ZipFile(build / ipa) as current, ZipFile(prior / IOS_BASE) as previous, \
            ZipFile(root / "i14-native-thermal.zip") as delta:
        assert current.testzip() is None and set(current.namelist()) == set(previous.namelist())
        info = plistlib.loads(current.read(APP + "Info.plist"))
        expected = plistlib.loads(previous.read(APP + "Info.plist"))
        expected.update(CFBundleShortVersionString="0.2.35", CFBundleVersion="17")
        assert info == expected and info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
        executable = current.read(APP + "DS2Game")
        verify_fixed(executable)
        for marker in ("[ios-mrt] frame=%u disabled=0x%x shared=0x%x", "[power] %s thermal=%ld battery=%.03f cap=%u",
                       "low_battery", "thermal_critical"):
            assert marker.encode("ascii") in executable
        files = {"ds2-settings.json", "ds2-settings.en.json"}
        changed = {name for name in current.namelist() if not name.startswith(APP + "_CodeSignature/")
                   and current.read(name) != previous.read(name)}
        assert changed == {APP + name for name in {"Info.plist", "DS2Game", *files}}, changed
        for name in files:
            assert current.read(APP + name) == delta.read("ios/" + name)
            before = json.loads(previous.read(APP + name))
            field = next(item for item in before["items"] if item["id"] == "resolution")
            assert field["default"] == 720
            field["default"] = 0
            assert json.loads(current.read(APP + name)) == before

    with ZipFile(build / symbols) as current, ZipFile(prior / symbols.replace("I14", "I13")) as previous:
        assert current.testzip() is None and current.read("objects.txt") == previous.read("objects.txt")
        assert len(set(current.read("objects.txt").decode().splitlines())) == 806
    verify = (build / "verify.txt").read_text(encoding="utf-8")
    uuid = re.findall(r"(?im)^UUID:\s+([a-f0-9-]{36})", verify)
    assert len(uuid) >= 2 and set(uuid) == {verified["uuid"]}
    assert verified["host_objects"] == 70 and verified["unchanged_aot_link_objects"] == 806
    assert set(verified["changed_host_objects"]) == {"DS2Preferences.m", "d3d9_gl.c", "ios_main.m"}
    assert (root / "power-smoke.txt").read_text(encoding="utf-8-sig").strip().startswith("PASS I14")

    html = (prior / guide.replace("I14", "I13")).read_text(encoding="utf-8")
    html = html.replace("I13", "I14").replace("0.2.34", "0.2.35")
    html = html.replace("This build corrects the GLES fallback for zero write masks on color attachments. The Chapter 1 interrogation artifacts still need on-device comparison.",
                        "The Chapter 1 interrogation artifacts can still occur. For a comparison, keep the same resolution and change only FXAA.")
    section = """
<section>
<h2>Resolution and temperature</h2>
<p>New settings default to Native 1:1. Existing installations use their saved resolution. During high system thermal pressure, the game temporarily runs at a maximum of 20 FPS and returns to the selected limit as iOS cools. A critical thermal state or a battery level at or below 5% stops the game and displays the reason.</p>
</section>
"""
    assert html.count("</main>") == 1
    payload[guide] = html.replace("</main>", section + "</main>").encode("utf-8")
    record = {
        "version": "0.2.35", "build": 17, "tag": "dev-067", "bundleId": info["CFBundleIdentifier"],
        "displayName": info["CFBundleDisplayName"], "uuid": uuid[0], "aotObjects": 806, "hostObjects": 70,
        "defaultResolution": "native", "seriousThermalLimitFps": 20, "physicalGameplayTested": False,
    }
    record["files"] = release_files(DIST / "IOS-I14", "SomJs-DS2-iOS-I14-Tester.zip", ipa, (guide,), payload,
                                    f"DS2 iOS I14 0.2.35 (17)\nOpen {guide} for installation, controls and troubleshooting.\n")
    write_record("dev-067", record)


def android():
    build = ROOT / "work/build/d82/t1"
    prior = DIST / "R61"
    apk = ANDROID_BASE.replace("0.2.61", "0.2.62")
    guides = ("DS2-Android-R62-English-Guide.html", "DS2-Android-R62-Controls.zh-Hans.html")
    meta = json.loads((build / "package.json").read_text(encoding="utf-8"))
    old = json.loads((ROOT / "docs/versions/R61.json").read_text(encoding="utf-8"))
    payload = {apk: (build / apk).read_bytes()}
    assert entry(payload[apk]) == {"bytes": meta["bytes"], "sha256": meta["sha256"]}
    assert meta["version"] == "0.2.62" and meta["code"] == 64 and meta["signer"] == old["signer"]
    with ZipFile(build / apk) as current, ZipFile(prior / ANDROID_BASE) as previous:
        assert current.testzip() is None and set(current.namelist()) == set(previous.namelist())
        changed = {name for name in current.namelist() if not name.startswith("META-INF/")
                   and current.read(name) != previous.read(name)}
        assert changed == {"AndroidManifest.xml", "classes.dex"}, changed
    assert meta["entries"]["lib/arm64-v8a/libds2.so"] == old["nativeSha256"]
    checks = (ROOT / "evidence/r62/host/java-input.txt").read_text(encoding="utf-8")
    assert "PASS 72 compact-control checks" in checks
    for name in guides:
        html = (prior / name.replace("R62", "R61")).read_text(encoding="utf-8")
        html = html.replace("R61", "R62").replace("0.2.61 (63)", "0.2.62 (64)")
        if name.endswith(".zh-Hans.html"):
            old_text = "商店单点查看，快速双击同一件商品会在焦点到位后打开游戏的购买确认。"
            new_text = "商店单点查看。快速双击同一件商品，等该商品高亮后会打开游戏的购买确认。刚打开商店时也能识别这一对点按。"
            assert old_text in html
            html = html.replace(old_text, new_text)
        payload[name] = html.encode("utf-8")
    record = {"appId": old["appId"], "displayName": old["displayName"], "version": meta["version"], "code": meta["code"],
              "tag": "R62", "signer": meta["signer"], "nativeSha256": old["nativeSha256"], "hostTouchChecks": 72}
    record["files"] = release_files(DIST / "R62", "SomJs-DS2-Android-R62-Tester.zip", apk, guides, payload,
                                    "DS2 Android R62 0.2.62 (64)\nUse the English setup guide or the Chinese controls table.\n")
    write_record("R62", record)


if __name__ == "__main__":
    {"ios": ios, "android": android}[sys.argv[1]]()
