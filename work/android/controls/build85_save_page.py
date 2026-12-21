"""Build an Android save-station candidate from the verified R0.85 release inputs."""

from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import subprocess
import sys
from zipfile import ZipFile

import build77_touch_state as controls
import build79_clflush as native


ROOT = controls.ROOT
sys.path.insert(0, str(ROOT / "tools"))
from prepare_mobile_menu_context import edit, sha

BASE = ROOT / "work/build/r09/android/t2"
OUT = ROOT / "work/build/d85"
APK = "R0.85/SomJs-DS2-Android-arm64-0.85.apk"
PIN = "81193ef35849d81816f5c4d233a160bc33ec9faeca3f28e1919e1de400e9a9f4"
LIB = "lib/arm64-v8a/libds2.so"
VERSION = "0.2.65"
CODE = 67
GUEST_HOOKS = {
    "work/build/r41/n6/native/functions_0488.c": ("0x00EC4592", "0x100u"),
    "generated/deadspace2/functions_0491.c": ("0x00ED28C4", "ecx"),
}


def som_pad(source):
    return edit(source, (
        ("        boolean on=(touchContext&SHOW_MENU)==0;",
         "        int savePage=(touchContext>>>12)&3;\n"
         "        setSavePage(savePage);\n"
         "        boolean on=savePage==0&&(touchContext&SHOW_MENU)==0;"),
        ("            if(manual&&action==MotionEvent.ACTION_DOWN",
         "            if(manual&&!savePageOpen()&&action==MotionEvent.ACTION_DOWN"),
    ))


def touch_pad(source):
    return edit(source, (
        ("    private boolean openingMinimal;", """    private boolean openingMinimal;
    private static final int SAVE_OPENING=1, SAVE_READY=2;
    private int savePage;

    void setSavePage(int page) {
        if(savePage==page)return;
        savePage=page;
        // A pointer held during opening, closing or the interaction cannot enter the next screen.
        resetTouchPad();
        layoutKeys();
        invalidate();
    }

    boolean savePageOpen() { return savePage!=0; }

    private boolean menuKeys() { return controller&&(openingMinimal||savePage!=0); }
"""),
        ("        if (controller && openingMinimal) {", "        if (menuKeys()) {"),
        ("            key(right-3.35f,y,1.65f,t(\"取消 B\",\"Cancel B\"),0x2000);",
         "            key(right-3.35f,y,1.65f,t(\"取消 B\",\"Cancel B\"),0x2000);\n"
         "            if(savePage!=0)key(right-2.35f,y+1.08f,2.18f,t(\"删除 Y\",\"Delete Y\"),0x8000);"),
        ("        boolean menu=controller&&openingMinimal&&!collapsed;",
         "        boolean menu=menuKeys()&&!collapsed;"),
        ("keyArt.cross(c,2.26f*unit,getHeight()-2.12f*unit,1.06f*unit,15,hot);",
         "if(savePage!=SAVE_OPENING)keyArt.cross(c,2.26f*unit,getHeight()-2.12f*unit,1.06f*unit,15,hot);"),
        ("k.name,false,pressed,false);", "k.name,false,pressed,savePage==SAVE_OPENING&&k.code>0);"),
        ("    void reset() {\n        if (controller) {",
         "    void reset() { resetTouchPad(); }\n\n    private void resetTouchPad() {\n        if (controller) {"),
        ("            if (collapsed) return true;\n            fingers.put(e.getPointerId(idx),f);",
         "            if (collapsed || (savePage!=0&&(savePage!=SAVE_READY||key<=0))) return true;\n"
         "            fingers.put(e.getPointerId(idx),f);"),
        ("action==MotionEvent.ACTION_MOVE && !smart", "action==MotionEvent.ACTION_MOVE && !smart && savePage==0"),
    ))


def source(destination):
    shutil.copytree(BASE / "src", destination)
    for name, patch in (("SomPad.java", som_pad), ("TouchPad.java", touch_pad)):
        path = destination / name
        path.write_text(patch(path.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


def compile_guest(stage, flags, name):
    original = ROOT / name
    pc, event = GUEST_HOOKS[name]
    lines = original.read_text(encoding="utf-8").splitlines(keepends=True)
    sites = [idx for idx, line in enumerate(lines) if f"/* {pc}: mov " in line]
    assert len(sites) == 1, (name, pc, sites)
    lines.insert(sites[0] + 1,
                 f"    {{ extern void ds2_game_save_page_event(uint32_t, unsigned); "
                 f"ds2_game_save_page_event(esi, {event}); }}\n")
    guest = stage / original.name
    guest.write_text("".join(lines), encoding="utf-8", newline="\n")
    obj = guest.with_suffix(".o")
    subprocess.run([native.LLVM / "clang.exe", *flags, "-I" + str(ROOT / "generated/deadspace2"),
                    "-c", guest, "-o", obj], cwd=ROOT, check=True)
    return obj


def build(label, trace=False):
    baseline = ROOT / "work/build/d84/native"
    stage = OUT / (label + "-release-base")
    stage.mkdir(parents=True, exist_ok=True)
    metadata = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert metadata["sha256"] == PIN
    assert sha((baseline / "libds2.so").read_bytes()) == metadata["entries"][LIB]
    metadata["apk"] = APK
    (stage / "package.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")

    source_file = ROOT / "work/host/ds2_menu_context.c"
    obj = stage / "ds2_menu_context.o"
    flags = json.loads((ROOT / "build/android/libds2.json").read_text(encoding="utf-8"))
    diagnostics = ["-DDS2_SAVE_TRACE"] if trace else []
    subprocess.run([native.LLVM / "clang.exe", *flags["cflags"], *diagnostics, "-DPORT_ANDROID_APP", "-std=gnu11",
                    "-Werror", "-c", source_file, "-o", obj], cwd=ROOT, check=True)
    inputs = (baseline / "link.rsp").read_text(encoding="utf-8").splitlines()
    with ThreadPoolExecutor(max_workers=3) as pool:
        guest_objects = list(pool.map(lambda name: compile_guest(stage, flags["generated_cflags"], name), GUEST_HOOKS))
    for replacement in (obj, *guest_objects):
        matches = [idx for idx, entry in enumerate(inputs) if entry.endswith(f'/{replacement.name}"')]
        assert len(matches) == 1, replacement.name
        inputs[matches[0]] = f'"{replacement.as_posix()}"'
    response = stage / "link.rsp"
    response.write_text("\n".join(inputs) + "\n", encoding="utf-8", newline="\n")
    library = stage / "libds2.so"
    native.link(response, library)
    assert all(f"[clflush] no-op site={pc}".encode() in library.read_bytes() for pc in ("00853E70", "00853E77"))

    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage, OUT, PIN, VERSION, CODE, source, False, {LIB: library},
                      application_id="com.somjs.ds2.android")
    product = OUT / label / f"DS2Game-arm64-{VERSION}.apk"
    with ZipFile(product) as archive:
        assert archive.testzip() is None and sha(archive.read(LIB)) == sha(library.read_bytes())
    variant = "SavePageTrace" if trace else "SavePageTest"
    candidate = product.with_name(f"SomJs-DS2-Android-arm64-{VERSION}-{variant}.apk")
    shutil.copyfile(product, candidate)
    print(candidate, sha(candidate.read_bytes()))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t8", "--trace" in sys.argv[2:])
