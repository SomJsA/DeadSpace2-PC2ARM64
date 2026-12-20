"""Stage the SE 3 position-invariance fix on the exact I18 audio candidate."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from prepare_ios_i13 import BUILD, sha


PARENT = BUILD / "i18/i18-audio-period.zip"
RENDER = BUILD / "i16/se3-probe/i16-se3-position-invariance.zip"
OUTPUT = BUILD / "i19/i19-position-invariance.zip"


def version(source):
    return source.replace("I18", "I19").replace("0.2.39", "0.2.40").replace(
        "<key>CFBundleVersion</key>\n\t<string>21</string>",
        "<key>CFBundleVersion</key>\n\t<string>22</string>")


def stage():
    payload, manifest = {}, {}
    with ZipFile(PARENT) as archive:
        pins = json.loads(archive.read("manifest.json"))
        for name in ("ios/Info.plist", "ios/ios_main.m", "ios/DS2Preferences.m", "ios/build_ipa.py"):
            before = archive.read(name)
            assert sha(before) == pins[name]["after"]
            after = version(before.decode()).encode()
            assert after != before
            payload[name] = after
            manifest[name] = {"before": sha(before), "after": sha(after)}

    name = "ios/host/d3d9_shader.c"
    with ZipFile(RENDER) as archive:
        actual = json.loads(archive.read("manifest.json"))[name]
        after = archive.read(name)
        assert sha(after) == actual["after"]
        payload[name] = after
        manifest[name] = actual

    info = plistlib.loads(payload["ios/Info.plist"])
    assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
    assert info["CFBundleVersion"] == "22" and info["CFBundleShortVersionString"] == "0.2.40"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w") as archive:
        for name, data in {"manifest.json": (json.dumps(manifest, indent=2) + "\n").encode(), **payload}.items():
            archive.writestr(ZipInfo(name), data, ZIP_DEFLATED)
    print(OUTPUT, sha(OUTPUT.read_bytes()), OUTPUT.stat().st_size)


if __name__ == "__main__":
    stage()
