"""Prepare a Mac build delta for the R0.9.1 iOS branding update."""

import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "work/build/r091/ios"
BEFORE = OUT / "preimage"
NAME = "DeadSpace2Port"
VERSION = "0.85.1"
RELEASE = "R0.9.1"

sys.path.insert(0, str(ROOT / "tools"))
from render_port_icon import render


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare(cover):
    base = json.loads((BEFORE / "baseline-manifest.json").read_text(encoding="utf-8"))
    changes = {}
    expected = dict(base["preimages"])
    expected.update({path: meta for path, meta in base["png_assets"].items() if meta["kind"] == "app icon"})

    def edit(name, replacements):
        path = f"ios/{name}"
        data = (BEFORE / path).read_bytes()
        assert sha(data) == expected[path]["sha256"], path
        source = data.decode("utf-8")
        for old, new in replacements:
            if source.count(old) != 1:
                raise ValueError(f"Unexpected source for {name}: {old}")
            source = source.replace(old, new)
        changes[path] = source.encode("utf-8")

    edit("Info.plist", (
        ("<string>DS2 iOS</string>", f"<string>{NAME}</string>"),
        ("<key>CFBundleName</key>\n\t<string>DS2Game</string>",
         f"<key>CFBundleName</key>\n\t<string>{NAME}</string>"),
        ("<string>0.85</string>", f"<string>{VERSION}</string>"),
        ("<key>CFBundleVersion</key>\n\t<string>24</string>", "<key>CFBundleVersion</key>\n\t<string>25</string>"),
    ))
    edit("ios_main.m", (
        ("iOS   /   R0.9 LC   ·   0.85", f"iOS   /   {RELEASE} LC   ·   {VERSION}"),
        ("iOS   /   R0.9   ·   0.85", f"iOS   /   {RELEASE}   ·   {VERSION}"),
        ('_logo=label(@"DEAD\\nSPACE 2",45', f'_logo=label(@"{NAME}",40'),
        ("[ios] DS2 R0.9 0.85 launch", f"[ios] {NAME} {RELEASE} {VERSION} launch"),
    ))
    edit("DS2Preferences.m", (("DS2 iOS   /   0.85 · R0.9", f"{NAME}   ·   {RELEASE}"),))
    edit("DS2GitHub.m", (
        (r'R[0-9]{1,4}(\\.[0-9]{1,4})?', r'R[0-9]{1,4}(\\.[0-9]{1,4}){0,2}'),
        ("选择现有 DS2 iOS。", f"选择现有 {NAME}。"),
        ("select the existing DS2 iOS.", f"select the existing {NAME}."),
        ('@"DS2 iOS " stringByAppendingString:version', f'@"{NAME} " stringByAppendingString:version'),
    ))
    edit("build_ipa.py", (
        ("SomJs-DS2-arm64-iOS-0.85-SavePageTest", f"SomJs-DS2-arm64-iOS-{VERSION}-{RELEASE}"),
        ("SomJs-DS2-iOS-SavePageTest", f"SomJs-DS2-iOS-{RELEASE}"),
    ))
    old_info = plistlib.loads((BEFORE / "ios/Info.plist").read_bytes())
    new_info = plistlib.loads(changes["ios/Info.plist"])
    assert {key for key in old_info if old_info[key] != new_info[key]} == {
        "CFBundleDisplayName", "CFBundleName", "CFBundleShortVersionString", "CFBundleVersion"}

    icon = OUT.parent / "icon"
    render(cover, icon)
    for path, meta in expected.items():
        if path.endswith(".png"):
            source = icon / path
            with Image.open(source) as png:
                assert png.size == tuple(meta["dimensions"]) and png.mode == "RGB", path
            changes[path] = source.read_bytes()
    assert changes.keys() == expected.keys()
    manifest = {path: {"before": expected[path]["sha256"], "after": sha(data)}
                for path, data in changes.items()}
    assert all(entry["before"] != entry["after"] for entry in manifest.values())
    product = OUT / "ios-r091-branding-delta-cover.zip"
    with ZipFile(product, "w", ZIP_DEFLATED) as package:
        package.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        for path, data in changes.items():
            package.writestr(path, data)
    print(product, product.stat().st_size, sha(product.read_bytes()))


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("cover", type=Path)
    prepare(arguments.parse_args().cover)
