"""Check the signed R64 and I19 build products and prepare their tester kits."""

import json
import plistlib
import re
from zipfile import ZipFile

from package_i14_r62 import DIST, release_files, write_record
from package_ios_i13 import APP, ROOT, entry
from patch_ds2_clflush import verify_fixed


BUILD = ROOT / "work/build"
ANDROID = "SomJs-DS2-Android-arm64-0.2.64.apk"
IOS = "SomJs-DS2-arm64-iOS-0.2.40-I19-LC.ipa"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def edit(html, before, after):
    assert html.count(before) == 1, before
    return html.replace(before, after)


def android():
    build = BUILD / "d84/t1"
    previous = DIST / "R62"
    meta = read_json(build / "package.json")
    prior = read_json(ROOT / "docs/versions/R62.json")
    artifact = build / meta["apk"]
    payload = {ANDROID: artifact.read_bytes()}
    assert entry(payload[ANDROID]) == {key: meta[key] for key in ("bytes", "sha256")}
    assert (meta["version"], meta["code"], meta["signer"]) == ("0.2.64", 66, prior["signer"])
    native = "lib/arm64-v8a/libds2.so"
    signature = {"META-INF/DS2.SF", "META-INF/DS2.RSA", "META-INF/MANIFEST.MF"}
    with ZipFile(artifact) as archive, ZipFile(previous / ANDROID.replace(".64", ".62")) as old:
        assert archive.testzip() is None and set(archive.namelist()) == set(old.namelist())
        payload_names = set(archive.namelist()) - signature
        assert meta["entries"] == {name: entry(archive.read(name))["sha256"] for name in payload_names}
        changed = {name for name in payload_names if archive.read(name) != old.read(name)}
        assert changed == {"AndroidManifest.xml", "classes.dex", native}, changed
        verify_fixed(archive.read(native))

    guides = ("DS2-Android-R64-English-Guide.html", "DS2-Android-R64-Controls.zh-Hans.html")
    for name in guides:
        html = (previous / name.replace("R64", "R62")).read_text(encoding="utf-8")
        html = html.replace("R62", "R64").replace("0.2.62 (64)", "0.2.64 (66)")
        if name.endswith(".zh-Hans.html"):
            html = edit(html, "刚打开商店时也能识别这一对点按。", "")
            html = edit(html, "<h2>R64 操作改动</h2>", "<h2>第一章逃亡与情景按键</h2>"
                        "<p>被束缚或暂时没有武器时，左侧继续移动，右侧继续转视角。进入实际暂停页才显示菜单十字键和 A/B。"
                        "背包、工作台和商店有各自的情景按键。页面状态暂时读不到时，沿用当前面板，确认待状态恢复后再接受。</p>")
        else:
            html = edit(html, "Swipe up from Interact for Recenter or down to land.",
                        "Preferences also offers optional Recenter and Land swipe actions.")
            html = edit(html, "<h2>R64 touch controls</h2>", "<h2>Chapter 1 escape and menus</h2>"
                        "<p>While restrained or unarmed, drag left to move and swipe right to look. The D-pad and A/B appear "
                        "when the game opens a menu. The inventory, workbench and shop use their own controls. If a panel "
                        "briefly stops reporting its state, it stays on screen and confirmation waits for fresh state.</p>")
        payload[name] = html.encode("utf-8")

    record = {
        "tag": "R64", "appId": prior["appId"], "displayName": prior["displayName"],
        "version": meta["version"], "code": meta["code"], "signer": meta["signer"],
        "nativeSha256": meta["entries"][native], "physicalEscapeTested": False,
        "hostTouchChecksPerProfile": 31, "missingOrRestrictedSampleSeconds": 16,
    }
    record["files"] = release_files(DIST / "R64", "SomJs-DS2-Android-R64-Tester.zip", ANDROID, guides, payload,
                                    "DS2 Android R64 0.2.64 (66)\nOpen either HTML guide. Use your own PC game data.\n")
    write_record("R64", record)


def ios_build(round_number):
    base = BUILD / f"ios-touch/i{round_number}/mac-out"
    version = f"0.2.{round_number + 21}"
    name = f"SomJs-DS2-arm64-iOS-{version}-I{round_number}-LC.ipa"
    symbols = f"SomJs-DS2-iOS-I{round_number}-LC-symbols.zip"
    files = {file: entry((base / file).read_bytes()) for file in (name, symbols)}
    if round_number <= 17:
        pins = read_json(base / "verified-build.json")
        if "ipa" in pins:
            assert pins["ipa"] == {"file": name, **files[name]}
            assert pins["symbols"] == {"file": symbols, **files[symbols]}
        else:
            assert pins["assets"] == [{"file": file, **meta} for file, meta in files.items()]
    else:
        pins = read_json(base / "artifact-sha256.json")
        assert all(pins[file] == meta for file, meta in files.items())

    with ZipFile(base / name) as archive:
        assert archive.testzip() is None
        info = plistlib.loads(archive.read(APP + "Info.plist"))
        assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
        assert info["CFBundleShortVersionString"] == version and int(info["CFBundleVersion"]) == round_number + 3
        assert info["MinimumOSVersion"] == "15.0" and info["CFBundleDisplayName"] == "DS2 iOS"
    with ZipFile(base / symbols) as archive:
        assert archive.testzip() is None
    report = (base / "verify.txt").read_text(encoding="utf-8-sig")
    uuids = re.findall(r"(?im)^UUID:\s+([0-9a-f-]{36})", report)
    assert len(uuids) >= 2 and len(set(uuids)) == 1
    if "uuid" in pins:
        assert uuids[0] == pins["uuid"]
    return base, name, {
        "version": version, "build": round_number + 3, "bundleId": info["CFBundleIdentifier"],
        "displayName": info["CFBundleDisplayName"], "minimumIOS": info["MinimumOSVersion"],
        "uuid": uuids[0], "files": files,
    }


def intermediate():
    descriptions = {
        15: "Light-flare and application PCM diagnostics",
        16: "Interim touch policy with a 1.2 second sample-loss hold",
        17: "Shared native menu detection with no sample-loss timeout",
        18: "AudioQueue buffering follows the hardware I/O period",
    }
    for number, description in descriptions.items():
        _, _, record = ios_build(number)
        tag = f"dev-{number + 53:03}"
        record.update(tag=tag, stage=description, releaseAssetsPublished=False,
                      physicalLCGameplayTested=False)
        if number == 16:
            android = read_json(BUILD / "d83/t1/package.json")
            package = BUILD / "d83/t1" / android["apk"]
            metadata = entry(package.read_bytes())
            assert metadata == {key: android[key] for key in ("bytes", "sha256")}
            record["intermediateAndroid"] = {"version": android["version"], "code": android["code"],
                                             "file": package.name, **metadata}
        write_record(tag, record)


def ios():
    base, name, record = ios_build(19)
    assert name == IOS
    artifacts = record.pop("files")
    previous = DIST / "IOS-I14"
    with ZipFile(base / name) as archive, ZipFile(previous / IOS.replace(".40-I19", ".35-I14")) as old:
        assert set(archive.namelist()) == set(old.namelist())
        executable = archive.read(APP + "DS2Game")
        verify_fixed(executable)
        for marker in (b"[ios-vertex] invariant gl_Position enabled", b"[DSaudio-period]", b"nativeMenu=%u"):
            assert marker in executable
        for suffix in ("", ".en"):
            settings = json.loads(archive.read(APP + f"ds2-settings{suffix}.json"))
            defaults = {item["id"]: item.get("default") for item in settings["items"]}
            assert {key: defaults[key] for key in ("mode", "resolution", "fps", "fxaa")} == {
                "mode": 3, "resolution": 0, "fps": 30, "fxaa": 1,
            }
    objects = read_json(base / "object-verification.json")
    assert objects["aot_count"] == 806 and objects["aot_unchanged"] is True and objects["host_count"] == 71
    assert set(objects["host_changes"]) == {"DS2Preferences.m", "d3d9_shader.c", "ios_main.m"}

    guide = "DS2-iOS-I19-English-Guide.html"
    html = (previous / guide.replace("I19", "I14")).read_text(encoding="utf-8").replace("I14", "I19")
    html = edit(html, "The shared <code>ds2DOCUM</code> folder contains the English game data and the Severed expansion.",
                "Use your own PC game data. If you already have a <code>ds2DOCUM</code> folder, use its <code>game</code> subfolder.")
    html = edit(html, "Download <code>ds2DOCUM/game</code> and keep its contents together. It is about 13 GB.",
                "Keep your <code>game</code> folder together. A full copy with the Severed expansion is about 13 GB.")
    html = edit(html, "The Chapter 1 interrogation artifacts can still occur. For a comparison, keep the same resolution and change only FXAA.",
                "In an iPhone SE (3rd generation) comparison, the large moving black patches were substantially reduced. "
                "Some small dark areas still need checking. Please include timestamps if periodic audio clicks remain audible.")
    html = edit(html, "<h2>I19 touch controls</h2>", "<h2>I19 touch controls</h2>"
                "<p>During the opening escape, drag left to move and swipe right to look. Temporary loss of player data "
                "keeps those controls active. An actual pause or front-end screen displays the D-pad and A/B.</p>")
    payload = {name: (base / name).read_bytes(), guide: html.encode("utf-8")}
    record.update(tag="dev-072", aotObjects=806, hostObjects=71, defaultResolution="native",
                  releaseChannel="prerelease", physicalLCGameplayTested=False,
                  independentSE3InterrogationFrames=16, periodicSpeakerNoiseResolved=None)
    record["localSymbols"] = {file: meta for file, meta in artifacts.items() if file != name}
    record["files"] = release_files(DIST / "IOS-I19", "SomJs-DS2-iOS-I19-Tester.zip", name, (guide,), payload,
                                    "DS2 iOS I19 0.2.40 (22)\nOpen the English guide for LiveContainer and game data setup.\n")
    write_record("dev-072", record)


if __name__ == "__main__":
    intermediate()
    android()
    ios()
