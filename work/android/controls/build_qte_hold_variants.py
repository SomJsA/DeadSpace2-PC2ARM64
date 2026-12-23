"""Build mode-aware and grounded-fallback Android QTE candidates."""

import json
from pathlib import Path
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

import build_hold_interact as hold
from build_r091_branding import APP_ID, R, SIGNER, sign, v

BASE = R / "work/build/r091/android-cover"
BASE_APK = R / "deliverables/R0.9.1/SomJs-DS2-Android-arm64-0.85.1.apk"
BASE_SHA = "4f1b602ddc135faedfe2c1b88ed2d6526d7fe0679f6ac7ee4a3ca1acdf7d751a"
LIB_ENTRY = "lib/arm64-v8a/libds2.so"


def replace(path, old, new):
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError(f"source anchor not unique in {path.name}: {old!r}")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def patch_java(src, variant):
    hold.patch_java(src)
    pad = src / "SomPad.java"
    replace(
        pad,
        """            if(f.kind==RIG)releaseHoldInteractions();
            if((f.kind==USE||f.kind==WORLD)&&holdInteractionActive())f.kind=NONE;
            if(f.kind==USE&&holdTarget())startHoldInteraction(f,HOLD_USE);
            else if(f.kind==USE&&!q.swipes&&!zeroMode)startHoldInteraction(f,HOLD_RAW);
            if(f.kind==ALT&&aim&&s[2]!=0&&s[3]==0&&s[16]>0)f.bit=RB;
            fingers.put(id,f);""",
        """            if(f.kind==RIG)releaseHoldInteractions();
            if((f.kind==USE||f.kind==WORLD)&&holdInteractionActive())f.kind=NONE;
            fingers.put(id,f);
            if(f.kind==USE&&holdTarget())startHoldInteraction(f,HOLD_USE);
            else if(f.kind==USE&&!q.swipes&&!zeroMode)startHoldInteraction(f,HOLD_RAW);
            if(f.kind==ALT&&aim&&s[2]!=0&&s[3]==0&&s[16]>0)f.bit=RB;""",
    )
    if variant == "grounded":
        replace(
            pad,
            """    private boolean holdTarget(){
        return !keepingGameplay&&!zeroMode&&screen==0&&s[0]!=0&&s[4]==0&&s[21]!=0&&s[22]==HOLD_MODE;
    }""",
            """    private boolean holdTarget(){
        return !keepingGameplay&&!zeroMode&&screen==0&&s[0]!=0&&s[4]==0&&s[21]!=0;
    }
    private boolean groundedHoldFallback(){
        return !keepingGameplay&&!zeroMode&&screen==0&&s[0]!=0&&s[4]==0;
    }""",
        )
        replace(
            pad,
            """                    if((q.swipes||zeroMode)&&f.kind==USE&&f.holdSource==0&&!f.drag&&!f.held&&t-f.down>=330){f.held=true;buzz(true);invalidate();}""",
            """                    if((q.swipes||zeroMode)&&f.kind==USE&&f.holdSource==0&&!f.drag&&!f.held&&t-f.down>=330){
                        f.held=true;
                        if(groundedHoldFallback())startHoldInteraction(f,HOLD_USE);
                        buzz(true);invalidate();
                    }""",
        )
        replace(
            pad,
            """            fingers.put(id,f);
            if(f.kind==USE&&holdTarget())startHoldInteraction(f,HOLD_USE);
            else if(f.kind==USE&&!q.swipes&&!zeroMode)startHoldInteraction(f,HOLD_RAW);""",
            """            fingers.put(id,f);""",
        )
    replace(
        pad,
        "    private int lastFlags=-1,lx,ly,lastRx,lastRy;",
        """    private int lastFlags=-1,lx,ly,lastRx,lastRy;
    private String lastQteState="";
    private int lastQteButtons=-1;""",
    )
    replace(
        pad,
        """        game.nativeSom(s);
        boolean actor=s[0]!=0&&(s[1]&0x40000000)==0;""",
        """        game.nativeSom(s);
        String qteState="actor="+s[0]+" flags="+Integer.toHexString(s[1])+
                " pane="+s[4]+" gravity="+s[5]+" token="+s[21]+" mode="+s[22];
        if(!qteState.equals(lastQteState)){
            lastQteState=qteState;
            Log.i("SomJs","[qte-state] "+qteState);
        }
        boolean actor=s[0]!=0&&(s[1]&0x40000000)==0;""",
    )
    replace(
        pad,
        """        lastFlags=buttons;lx=stick.x;ly=stick.y;lastRx=zeroRx;lastRy=zeroRy;
        game.nativeOverlayPad(true,buttons&65535,aim?255:0,(buttons&RT)!=0?255:0,lx,ly,zeroRx,zeroRy);""",
        """        lastFlags=buttons;lx=stick.x;ly=stick.y;lastRx=zeroRx;lastRy=zeroRy;
        if(screen==0&&buttons!=lastQteButtons){
            lastQteButtons=buttons;
            Log.i("SomJs","[qte-input] buttons="+Integer.toHexString(buttons)+" token="+s[21]+" mode="+s[22]+" zeroG="+(zeroMode?1:0));
        }
        game.nativeOverlayPad(true,buttons&65535,aim?255:0,(buttons&RT)!=0?255:0,lx,ly,zeroRx,zeroRy);""",
    )
    label = {
        "mode-aware": "DeadSpace2Port   ·   R0.9.1 · QTE mode-aware test",
        "grounded": "DeadSpace2Port   ·   R0.9.1 · QTE grounded A test",
    }[variant]
    replace(src / "MainActivity.java",
            'title.setText("DeadSpace2Port   ·   R0.9.1 · "+UiLang.t("蓄力交互测试","Hold-interact test"));',
            f'title.setText("{label}");')


def build_variant(label, variant, version, code, root):
    out = root / label
    out.mkdir(parents=True, exist_ok=False)
    src = out / "src"
    shutil.copytree(BASE / "src", src)
    patch_java(src, variant)
    library = hold.native(out / "native")

    sdk = v.SDK / "platforms/android-35/android.jar"
    java = Path(v.ENV["JAVA_HOME"]) / "bin"
    classes, dex = out / "classes", out / "dex"
    classes.mkdir(); dex.mkdir()
    v.run(java / "javac.exe", "-encoding", "UTF-8", "--release", "8", "-Xlint:-options",
          "-classpath", sdk, "-d", classes, *sorted(src.glob("*.java")))
    archive = out / "classes.jar"
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as jar:
        for bytecode in sorted(classes.rglob("*.class")):
            jar.write(bytecode, bytecode.relative_to(classes).as_posix())
    v.run(v.BT / "d8.bat", "--release", "--min-api", "29", "--lib", sdk, "--output", dex, archive)

    manifest = out / "AndroidManifest.xml"
    shutil.copyfile(BASE / manifest.name, manifest)
    raw = out / "raw.apk"
    v.run(v.BT / "aapt2.exe", "link", "-o", raw, "-I", sdk, "--manifest", manifest,
          "--min-sdk-version", "29", "--target-sdk-version", "35", "--version-code", code,
          "--version-name", version, BASE / "resources.zip")
    with ZipFile(raw, "a", compression=ZIP_DEFLATED, compresslevel=3) as current, ZipFile(BASE_APK) as prior:
        for name in prior.namelist():
            if name == LIB_ENTRY:
                current.write(library, name, compress_type=prior.getinfo(name).compress_type)
            elif name.startswith(("assets/", "lib/")):
                current.writestr(name, prior.read(name), compress_type=prior.getinfo(name).compress_type)
        current.write(dex / "classes.dex", "classes.dex")
    metadata = sign(out, raw, version, code, application_id=APP_ID)
    assert metadata["signer"] == SIGNER
    apk = out / metadata["apk"]
    with ZipFile(BASE_APK) as prior, ZipFile(apk) as current:
        baseline = {name: v.sha(prior.read(name)) for name in prior.namelist() if not name.startswith("META-INF/")}
        assert current.testzip() is None and set(metadata["entries"]) == set(baseline)
        changed = sorted(name for name, digest in metadata["entries"].items() if digest != baseline[name])
        assert set(changed) == {"AndroidManifest.xml", "classes.dex", LIB_ENTRY}, changed
    candidate = out / f"SomJs-DS2-Android-arm64-{version}.apk"
    apk.rename(candidate)
    metadata.update(apk=candidate.name, baseApkSha256=BASE_SHA, changedEntries=changed,
                    variant=variant, diagnosticMarkers=["[qte-state]", "[qte-input]", "[hold-interact]"])
    (out / "package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(candidate, metadata["sha256"], flush=True)


def main():
    if v.sha(BASE_APK) != BASE_SHA or v.verify(BASE_APK) != SIGNER:
        raise RuntimeError("R0.9.1 base APK verification failed")
    root = (R / "work/build/qte-hold").resolve()
    root.mkdir(parents=True, exist_ok=True)
    build_variant("mode-aware", "mode-aware", "0.85.1-qte-mode-aware-test", 70, root)
    build_variant("grounded-fallback", "grounded", "0.85.1-qte-grounded-test", 71, root)


if __name__ == "__main__":
    main()
