"""Build a signed R0.9.1 hold-interaction test on the public Android baseline."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from build_r091_branding import APP_ID, R, SIGNER, sign, v
from build79_clflush import LLVM, link

sys.path.insert(0, str(R / "work/tools"))
from prepare_hold_interact import CLASSIFIER, edit, replace, snapshot


BASE = R / "work/build/r091/android-cover"
BASE_APK = R / "deliverables/R0.9.1/SomJs-DS2-Android-arm64-0.85.1.apk"
BASE_SHA = "4f1b602ddc135faedfe2c1b88ed2d6526d7fe0679f6ac7ee4a3ca1acdf7d751a"
NATIVE_BASE = R / "work/build/d85/t8-release-base"
FILES = R / "work/build/dev-047/t6/native"
LIB_ENTRY = "lib/arm64-v8a/libds2.so"
VERSION = "0.85.1-hold-interact-test"
CODE = 69  # Same signed versionCode as R0.9.1, allowing a return to the public build.


def patch_pad(path):
    source = path.read_text(encoding="utf-8")
    changes = [
        ("    private static final int SHOW_MENU=1;", """    private static final int SHOW_MENU=1;
    private static final int HOLD_MODE=2, WORLD_HOLD_MS=330;
    private static final int HOLD_USE=1, HOLD_WORLD=2, HOLD_RAW=3;"""),
        ("int kind,slot=-1,bit,sector=-1,context,top,epoch,version,catalog;",
         "int kind,slot=-1,bit,sector=-1,context,top,epoch,version,catalog,holdSource;"),
        ("    private void neutral(){\n        panel.clear();",
         "    private void neutral(){\n        releaseHoldInteractions();\n        panel.clear();"),
        ("        fingers.clear();stick.clear();direct.reset(game);cancelPath();releaseKeys();",
         "        releaseHoldInteractions();\n        fingers.clear();stick.clear();direct.reset(game);cancelPath();releaseKeys();"),
        ("        zeroActionUntil=t+520;", "        zeroActionUntil=t+520;releaseHoldInteractions();"),
        ("    private void send(){", """    private boolean holdTarget(){
        return !keepingGameplay&&!zeroMode&&screen==0&&s[0]!=0&&s[4]==0&&s[21]!=0&&s[22]==HOLD_MODE;
    }
    private boolean holdInteractionActive(){
        for(int i=0;i<fingers.size();i++){
            Contact f=fingers.valueAt(i);
            if(f.holdSource!=0&&f.bit==A)return true;
        }
        return false;
    }
    private void startHoldInteraction(Contact f,int source){
        for(int i=0;i<fingers.size();i++){
            Contact other=fingers.valueAt(i);
            if(other!=f&&(other.kind==USE||other.kind==WORLD)){
                releaseHoldInteraction(other);other.bit=0;other.kind=NONE;
            }
        }
        f.holdSource=source;f.context=s[21];f.bit=A;
        pulses[Integer.numberOfTrailingZeros(A)]=0;
        if(q.interactionDisarm)disarm();
        game.nativeHoldInteractTrace(f.context,source,true);
        invalidate();
    }
    private void releaseHoldInteraction(Contact f){
        if(f.holdSource!=0&&f.bit==A){
            f.bit=0;
            game.nativeHoldInteractTrace(f.context,f.holdSource,false);
        }
    }
    private void releaseHoldInteractions(){
        for(int i=0;i<fingers.size();i++)releaseHoldInteraction(fingers.valueAt(i));
    }
    private void send(){"""),
        ("        int sum=s[9]+s[11]+s[13]+s[15];",
         "        int prevUseMode=s[22];\n        int sum=s[9]+s[11]+s[13]+s[15];"),
        ("                if(nearToken!=s[21]){nearToken=s[21];invalidate();}",
         "                if(nearToken!=s[21]||prevUseMode!=s[22]){nearToken=s[21];invalidate();}"),
        ("                    if((q.swipes||zeroMode)&&f.kind==USE&&!f.drag&&!f.held&&t-f.down>=330){f.held=true;buzz(true);invalidate();}",
         """                    if(f.kind==WORLD&&!f.drag&&!f.held&&!f.noSnapshot&&f.holdSource==0&&
                            t-f.down>=WORLD_HOLD_MS&&f.context==s[21]&&worldHit(f.x,f.y)&&!holdInteractionActive()){
                        startHoldInteraction(f,HOLD_WORLD);buzz(true);
                    }
                    if((q.swipes||zeroMode)&&f.kind==USE&&f.holdSource==0&&!f.drag&&!f.held&&t-f.down>=330){f.held=true;buzz(true);invalidate();}"""),
        ("        if(f==null)return;\n        if((!zeroMode&&!q.swipes)",
         "        if(f==null||f.holdSource!=0)return;\n        if((!zeroMode&&!q.swipes)"),
        ('        button(c,USE,(q.swipes||zeroMode)?actionLabel(q.map[0]):txt("交互","Interact"));',
         '        button(c,USE,(holdTarget()||holdInteractionActive())?txt("按住交互","Hold Interact"):\n'
         '                (q.swipes||zeroMode)?actionLabel(q.map[0]):txt("交互","Interact"));'),
        ('+" token="+s[21]+" energy="', '+" token="+s[21]+" mode="+(s[4]==0?s[22]:0)+" energy="'),
        ("        boolean first=!f.drag;\n        // Keep taps distinct",
         """        // A committed A hold owns the contact until release, including after the
        // nearby token disappears. A large finger slip cancels it without a gesture.
        if(f.holdSource!=0){
            if(d>.75f*u)releaseHoldInteraction(f);
            f.x=x;f.y=y;return;
        }
        boolean first=!f.drag;
        // Keep taps distinct"""),
        ("    private void openPanel(int k){\n        expanded=false;",
         "    private void openPanel(int k){\n        releaseHoldInteractions();\n        expanded=false;"),
        ("        int k=f.kind;long held=now()-f.down;", """        int k=f.kind;long held=now()-f.down;
        if(f.holdSource!=0){
            boolean quickTap=f.holdSource==HOLD_RAW&&f.bit==A&&held<86;
            releaseHoldInteraction(f);
            if(quickTap)pulse(A,(int)(98-held));
            return;
        }"""),
        ("if(!f.drag&&held<360&&f.context==s[21]&&worldHit(f.x,f.y))",
         "if(!f.drag&&held<WORLD_HOLD_MS&&f.context==s[21]&&worldHit(f.x,f.y))"),
        ("            if(f.kind==USE&&!q.swipes&&!zeroMode){disarm();f.bit=A;}",
         """            if(f.kind==RIG)releaseHoldInteractions();
            if((f.kind==USE||f.kind==WORLD)&&holdInteractionActive())f.kind=NONE;
            if(f.kind==USE&&holdTarget())startHoldInteraction(f,HOLD_USE);
            else if(f.kind==USE&&!q.swipes&&!zeroMode)startHoldInteraction(f,HOLD_RAW);"""),
    ]
    for old, new in changes:
        source = replace(source, old, new)
    path.write_text(source, encoding="utf-8", newline="\n")


def patch_java(src):
    patch_pad(src / "SomPad.java")
    edit(src / "GameActivity.java", "    native void nativeSom(int[] status);",
         "    native void nativeSom(int[] status);\n    native void nativeHoldInteractTrace(int target,int source,boolean down);")
    edit(src / "MainActivity.java", 'title.setText("DeadSpace2Port   ·   R0.9.1");',
         'title.setText("DeadSpace2Port   ·   R0.9.1 · "+UiLang.t("蓄力交互测试","Hold-interact test"));')
    guide = src / "LauncherSettings.java"
    edit(guide, "长按交互松手默认起飞或降落。", "普通目标长按交互松手默认起飞或降落。")
    edit(guide, "Hold Interact and release to take off or land by default.",
         "For ordinary targets, hold and release Interact to take off or land by default.")
    edit(guide, '            title(UiLang.t("手势和开关","Gestures and switches"));',
         '''            paragraph(UiLang.t("蓄力交互时按键会显示「按住交互」。按住直到游戏进度完成，松手即释放 A。也可原地长按画面中央青色交互角标约三分之一秒后持续输入 A。",
                    "For charge interactions, the button reads Hold Interact. Keep it pressed until the game completes the progress. Releasing it releases A. You can also keep the cyan interaction marker in the center pressed for about a third of a second to start holding A."));
            title(UiLang.t("手势和开关","Gestures and switches"));''')
    edit(guide, "两个小巧思默认把交互键长按设为起飞/落地，在无重力状态可直接使用。",
         "两个小巧思在普通交互目标默认把长按动作设为起飞/落地，在无重力状态可直接使用。")
    edit(guide, "Both compact schemes default the interaction hold to take-off/landing, which works directly in zero-G.",
         "For ordinary targets, both compact schemes default the hold gesture to take-off/landing, which works directly in zero-G.")


def native(out):
    out.mkdir()
    with ZipFile(BASE_APK) as apk:
        expected = v.sha(apk.read(LIB_ENTRY))
    assert v.sha(NATIVE_BASE / "libds2.so") == expected
    original = (NATIVE_BASE / "link.rsp").read_text(encoding="utf-8").splitlines()
    assert len(original) == 868
    assert sum(entry.endswith('/files.o"') for entry in original) == 1
    assert f'"{(FILES / "files.o").as_posix()}"' in original

    # Establish cache identity before replacing a single host object.
    replay = out / "baseline-replay.so"
    link(NATIVE_BASE / "link.rsp", replay)
    assert v.sha(replay) == expected, "R0.9.1 native inputs changed"
    for name in ("r34_profile.inc", "r34_schema.h", "ds2_smart_display.h", "scale.inc"):
        shutil.copyfile(FILES / name, out / name)
    shutil.copyfile(CLASSIFIER, out / CLASSIFIER.name)
    (out / "som.inc").write_text(snapshot((FILES / "som.inc").read_text(encoding="utf-8")),
                                 encoding="utf-8", newline="\n")
    source = out / "files.c"
    shutil.copyfile(FILES / "files.c", source)
    with source.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write('''
#ifdef PORT_ANDROID_APP
#include <jni.h>
JNIEXPORT void JNICALL PORT_JNI(GameActivity,nativeHoldInteractTrace)(JNIEnv *env,jobject self,
                                                                jint target,jint source,jboolean down)
{
    (void)env;(void)self;
    if(source>=1&&source<=3)
        void_log("[hold-interact] input=%s source=%d target_id=%u",down?"down":"up",(int)source,(unsigned)target);
}
#endif
''')

    obj = out / "files.o"
    flags = json.loads((R / "build/android/libds2.json").read_text(encoding="utf-8"))["cflags"]
    result = subprocess.run([LLVM / "clang.exe", *flags, "-DPORT_ANDROID_APP", "-std=gnu11", "-Wall",
                             "-Wno-unused-function", "-Wno-unused-variable",
                             "-c", source, "-o", obj], cwd=R, capture_output=True)
    (out / "compile.log").write_bytes(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-5000:])
    response = out / "link.rsp"
    response.write_text("\n".join(f'"{obj.as_posix()}"' if entry.endswith('/files.o"') else entry
                                 for entry in original)+"\n", encoding="utf-8", newline="\n")
    library = out / "libds2.so"
    link(response, library)
    contents = library.read_bytes()
    assert b"[hold-interact] target_id=%u mode=%u" in contents
    assert b"[hold-interact] input=%s source=%d target_id=%u" in contents
    assert all(f"[clflush] no-op site={pc}".encode() in contents for pc in ("00853E70", "00853E77"))
    (out / "verification.json").write_text(json.dumps({
        "baseNativeSha256": expected, "replaySha256": v.sha(replay), "nativeSha256": v.sha(library),
        "linkObjects": len(original), "changedObject": "files.o", "candidateObjectSha256": v.sha(obj),
        "snapshotSha256": v.sha(out / "som.inc"), "classifierSha256": v.sha(CLASSIFIER),
    }, indent=2)+"\n", encoding="utf-8")
    return library


def build(out):
    assert v.sha(BASE_APK) == BASE_SHA and v.verify(BASE_APK) == SIGNER
    out.mkdir(parents=True, exist_ok=False)
    src = out / "src"
    shutil.copytree(BASE / "src", src)
    patch_java(src)
    library = native(out / "native")

    sdk = v.SDK / "platforms/android-35/android.jar"
    java = Path(v.ENV["JAVA_HOME"]) / "bin"
    classes, dex = out / "classes", out / "dex"
    classes.mkdir()
    dex.mkdir()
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
          "--min-sdk-version", "29", "--target-sdk-version", "35", "--version-code", CODE,
          "--version-name", VERSION, BASE / "resources.zip")
    with ZipFile(raw, "a", compression=ZIP_DEFLATED, compresslevel=3) as current, ZipFile(BASE_APK) as prior:
        for name in prior.namelist():
            if name == LIB_ENTRY:
                current.write(library, name, compress_type=prior.getinfo(name).compress_type)
            elif name.startswith(("assets/", "lib/")):
                current.writestr(name, prior.read(name), compress_type=prior.getinfo(name).compress_type)
        current.write(dex / "classes.dex", "classes.dex")
    metadata = sign(out, raw, VERSION, CODE, application_id=APP_ID)
    assert metadata["signer"] == SIGNER
    apk = out / metadata["apk"]
    with ZipFile(BASE_APK) as prior, ZipFile(apk) as current:
        baseline = {name: v.sha(prior.read(name)) for name in prior.namelist() if not name.startswith("META-INF/")}
        assert current.testzip() is None and set(metadata["entries"]) == set(baseline)
        changed = sorted(name for name, digest in metadata["entries"].items() if digest != baseline[name])
        assert set(changed) == {"AndroidManifest.xml", "classes.dex", LIB_ENTRY}, changed
    candidate = out / f"SomJs-DS2-Android-arm64-{VERSION}.apk"
    apk.rename(candidate)
    metadata.update(apk=candidate.name, baseApkSha256=BASE_SHA, changedEntries=changed)
    (out / "package.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    print(candidate, metadata["sha256"], flush=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
