"""Build the input-context candidate against the exact R62 device package."""

import json
from pathlib import Path
import shutil
import sys

import build77_touch_state as controls


ROOT = controls.ROOT
BASE = ROOT / "work/build/d82/t1"
OUT = ROOT / "work/build/d83"
VERSION = "0.2.63"
PARENT_SHA = "a86a5f798d665f21f78ff4b49b288eab74e963eeb0aaea1b1a0799a91fec087a"


def source(destination):
    shutil.copytree(BASE / "src", destination)
    shutil.copyfile(Path(__file__).with_name("SomPad.java"), destination / "SomPad.java")
    activity = destination / "MainActivity.java"
    text = activity.read_text(encoding="utf-8")
    assert text.count("Android   ·   0.2.62") == 2
    activity.write_text(text.replace("Android   ·   0.2.62", "Android   ·   " + VERSION),
                        encoding="utf-8", newline="\n")


def build(label):
    stage = OUT / "r62-input"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    parent = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert parent["sha256"] == PARENT_SHA
    parent["apk"] = "R62/SomJs-DS2-Android-arm64-0.2.62.apk"
    (stage / "package.json").write_text(json.dumps(parent, indent=2) + "\n", encoding="utf-8")
    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage, OUT, PARENT_SHA, VERSION, 65, source, False,
                      application_id="com.somjs.ds2.android")
    output = OUT / label
    shutil.copyfile(output / f"DS2Game-arm64-{VERSION}.apk",
                    output / f"SomJs-DS2-Android-arm64-{VERSION}-InputTest.apk")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t1")
