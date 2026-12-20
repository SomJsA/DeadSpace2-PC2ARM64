"""Build R60 on the signed R59 payload, keeping all native entries byte-identical."""
import json
from pathlib import Path
import shutil
import sys
import zipfile

import build77_touch_state as controls

ROOT = controls.ROOT
BASE = ROOT / "work/build/d79/t1"
OUT = ROOT / "work/build/d80"
VERSION = "0.2.60"
APK = "SomJs-DS2-Android-arm64-0.2.60.apk"
PARENT = "R59/SomJs-DS2-Android-arm64-0.2.59.apk"
PIN = "ecc45c5641232f5019c27e125e60477aee4e32717ac8f9ff0954233e463e87ad"

FILES = ("SomLayout.java", "SomEditor.java", "LauncherSettings.java", "LauncherGitHub.java")


def source(dst):
    shutil.copytree(BASE / "src", dst)
    for name in FILES:
        shutil.copyfile(Path(__file__).with_name(name), dst / name)
    main = dst / "MainActivity.java"
    text = main.read_text(encoding="utf-8")
    old = "Android   ·   0.2.59"
    assert text.count(old) == 2
    main.write_text(text.replace(old, "Android   ·   " + VERSION), encoding="utf-8", newline="\n")


def build(label):
    stage = OUT / "r59-input"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    meta = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == PIN
    meta["apk"] = PARENT
    (stage / "package.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage, OUT, PIN, VERSION, 62, source, False, application_id="com.somjs.ds2.android")
    out = OUT / label
    package = out / f"DS2Game-arm64-{VERSION}.apk"
    with zipfile.ZipFile(package) as current, zipfile.ZipFile(ROOT / "deliverables" / PARENT) as prior:
        assert current.testzip() is None
        diff = {name for name in prior.namelist() if not name.startswith("META-INF/") and current.read(name) != prior.read(name)}
        assert diff == {"AndroidManifest.xml", "classes.dex"}, diff
    shutil.copyfile(package, out / APK)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t1")
