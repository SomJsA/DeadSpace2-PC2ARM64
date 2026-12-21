"""Apply the R0.9.1 app name and icon to the verified D85 Android build."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from build47 import R, sign, v


SOURCE = R / "work/build/d85/t8"
BASE = R / "deliverables/R0.9/SomJs-DS2-Android-arm64-0.85.apk"
PIN = "661ff265bee33f90c15dbf0ae3898c715c622ea074dee821cee224508692c896"
SIGNER = "b1131e0bc8aa0d121b259ed7e67829bfd241bd8a48764b37675487ddac720956"
APP_ID = "com.somjs.ds2.android"
LABEL = "DeadSpace2Port"
VERSION = "0.85.1"
RELEASE = "R0.9.1"
CODE = 69

sys.path.insert(0, str(R / "tools"))
from render_port_icon import render


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError(f"Unexpected source for {path.name}: {old}")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def branding(src, manifest):
    edit(src / "MainActivity.java",
         'title.setText(UiLang.t("死亡空间 2   /   Android   ·   0.85 · R0.9", '
         '"Dead Space 2   /   Android   ·   0.85 · R0.9"));',
         f'title.setText("{LABEL}   ·   {RELEASE}");')
    edit(src / "LauncherSettings.java", 'title("软件依赖与致谢");',
         f'title("{LABEL}   ·   {RELEASE}");\n                title("软件依赖与致谢");')
    launcher = src / "LauncherGitHub.java"
    edit(launcher, r'R[0-9]{1,4}(?:\\.[0-9]{1,4})?', r'R[0-9]{1,4}(?:\\.[0-9]{1,4}){0,2}')
    edit(launcher, 't("DS2 Android 更新","DS2 Android update")',
         f't("{LABEL} 更新","{LABEL} update")')
    edit(manifest, 'android:label="DS2 Android"',
         f'android:label="{LABEL}"\n        android:icon="@mipmap/port_icon"\n'
         '        android:roundIcon="@mipmap/port_icon"')


def compile_resources(out, manifest, jar, cover):
    icon = out / "icon"
    render(cover, icon)
    resources = out / "res"
    for kind in ("mipmap-nodpi", "drawable-nodpi", "mipmap-anydpi-v26"):
        (resources / kind).mkdir(parents=True)
    shutil.copyfile(icon / "android/port_icon.png", resources / "mipmap-nodpi/port_icon.png")
    for name in ("port_icon_background", "port_icon_foreground"):
        shutil.copyfile(icon / f"android/{name}.png", resources / f"drawable-nodpi/{name}.png")
    (resources / "mipmap-anydpi-v26/port_icon.xml").write_text(
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@drawable/port_icon_background" />\n'
        '    <foreground android:drawable="@drawable/port_icon_foreground" />\n'
        '</adaptive-icon>\n', encoding="utf-8")
    compiled = out / "resources.zip"
    v.run(v.BT / "aapt2.exe", "compile", "--dir", resources, "-o", compiled)
    raw = out / "raw.apk"
    v.run(v.BT / "aapt2.exe", "link", "-o", raw, "-I", jar, "--manifest", manifest,
          "--min-sdk-version", "29", "--target-sdk-version", "35",
          "--version-code", CODE, "--version-name", VERSION, compiled)
    return raw


def build(out, cover):
    assert v.sha(BASE) == PIN and v.verify(BASE) == SIGNER
    out.mkdir(parents=True, exist_ok=False)
    src = out / "src"
    shutil.copytree(SOURCE / "src", src)
    manifest = out / "AndroidManifest.xml"
    shutil.copyfile(SOURCE / manifest.name, manifest)
    branding(src, manifest)

    jar = v.SDK / "platforms/android-35/android.jar"
    java = Path(v.ENV["JAVA_HOME"]) / "bin"
    classes = out / "classes"
    dex = out / "dex"
    classes.mkdir()
    dex.mkdir()
    v.run(java / "javac.exe", "-encoding", "UTF-8", "--release", "8", "-Xlint:-options",
          "-classpath", jar, "-d", classes, *sorted(src.glob("*.java")))
    archive = out / "classes.jar"
    with ZipFile(archive, "x") as bundle:
        for bytecode in sorted(classes.rglob("*.class")):
            bundle.write(bytecode, bytecode.relative_to(classes).as_posix())
    v.run(v.BT / "d8.bat", "--release", "--min-api", "29", "--lib", jar, "--output", dex, archive)

    raw = compile_resources(out, manifest, jar, cover)
    with ZipFile(raw, "a", compression=ZIP_DEFLATED, compresslevel=3) as package, ZipFile(BASE) as prior:
        for name in prior.namelist():
            if name.startswith(("assets/", "lib/")):
                package.writestr(name, prior.read(name))
        package.write(dex / "classes.dex", "classes.dex")
    metadata = sign(out, raw, VERSION, CODE, application_id=APP_ID)
    apk = out / metadata["apk"]
    badge = v.run(v.BT / "aapt2.exe", "dump", "badging", apk)
    assert f"application-label:'{LABEL}'" in badge
    assert "application-icon-" in badge and "port_icon" in badge
    assert "launchable-activity: name='io.github.ds2port.MainActivity'" in badge
    assert re.findall(r"^uses-permission: name='([^']+)'", badge, re.M) == ["android.permission.INTERNET"]
    assert metadata["signer"] == SIGNER
    with ZipFile(apk) as current, ZipFile(BASE) as prior:
        protected = lambda package: {name: hashlib.sha256(package.read(name)).hexdigest()
                                     for name in package.namelist() if name.startswith(("assets/", "lib/"))}
        assert protected(current) == protected(prior)
        resources = [name for name in current.namelist() if name.startswith("res/")]
        assert len(resources) == 4 and all("port_icon" in name for name in resources), resources
    (out / "badging.txt").write_text(badge, encoding="utf-8")
    final = out / f"SomJs-DS2-Android-arm64-{VERSION}.apk"
    apk.rename(final)
    metadata.update(apk=final.name, appId=APP_ID, displayName=LABEL, release=RELEASE,
                    iconSourceSha256=v.sha(cover))
    (out / "package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"{RELEASE} Android: {final.name} {metadata['sha256']}")


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("cover", type=Path)
    build(R / "work/build/r091/android-cover", arguments.parse_args().cover)
