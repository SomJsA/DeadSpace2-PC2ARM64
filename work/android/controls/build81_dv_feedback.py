"""Build Android R61 on signed R60 with the DV compact-control follow-ups."""
import json
from pathlib import Path
import shutil
import sys
import zipfile

import build77_touch_state as controls

ROOT = controls.ROOT
BASE = ROOT / "work/build/d80/t2"
OUT = ROOT / "work/build/d81"
VERSION = "0.2.61"
APK = "SomJs-DS2-Android-arm64-0.2.61.apk"
PARENT = "R60/SomJs-DS2-Android-arm64-0.2.60.apk"
PIN = "85739c0c72d1c1f5eb5beae7d4ab7632d8c09682807e282de1da3df153d2d9a9"
HERE = Path(__file__).resolve().parent
FILES = ("SomLayout.java", "SomEditor.java", "SomProfiles.java", "SomPad.java", "SomDirect.java", "LauncherSettings.java")
DV_PROFILE = "assets/controls/dv.json"


def source(dst):
    shutil.copytree(BASE / "src", dst)
    for name in FILES:
        shutil.copyfile(HERE / name, dst / name)
    main = dst / "MainActivity.java"
    text = main.read_text(encoding="utf-8")
    old = "Android   ·   0.2.60"
    assert text.count(old) == 2
    main.write_text(text.replace(old, "Android   ·   " + VERSION), encoding="utf-8", newline="\n")


def build(label):
    stage = OUT / "r60-input"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    meta = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == PIN
    meta["apk"] = PARENT
    (stage / "package.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    with zipfile.ZipFile(ROOT / "deliverables" / PARENT) as archive:
        dv = archive.read(DV_PROFILE).replace(b"\r\n", b"\n")
    assert dv.count(b'"rigLocator": false') == 1
    dv_file = stage / "dv.json"
    dv_file.write_bytes(dv.replace(b'"rigLocator": false', b'"rigLocator": true'))
    assets = {DV_PROFILE: dv_file}
    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage, OUT, PIN, VERSION, 63, source, False, assets, application_id="com.somjs.ds2.android")
    out = OUT / label
    package = out / f"DS2Game-arm64-{VERSION}.apk"
    with zipfile.ZipFile(package) as current, zipfile.ZipFile(ROOT / "deliverables" / PARENT) as prior:
        assert current.testzip() is None
        diff = {name for name in prior.namelist() if not name.startswith("META-INF/") and current.read(name) != prior.read(name)}
        assert diff == {"AndroidManifest.xml", "classes.dex", *assets}, diff
    shutil.copyfile(package, out / APK)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t1")
