"""Build R59 from R58 while replacing the regressed native CLFLUSH object."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import build77_touch_state as controls


ROOT = controls.ROOT
BASE = ROOT / "work/build/d78/t2"
OUT = ROOT / "work/build/d79"
APPL_ID = "com.somjs.ds2.android"
VERSION = "0.2.59"
CODE = 61
R58_APK = "R58/SomJs-DS2-Android-arm64-0.2.58.apk"
R58_SHA256 = "11cfa11b7b585c0feed376bfe0d155ffa36adc51395b843dd34db9991a4bb839"
R58_NATIVE_SHA256 = "422ab54416a13110566baf2306d28542fda0ceb29b349caaf4b5c3455238ee4d"
LIB_ENTRY = "lib/arm64-v8a/libds2.so"
LLVM = Path("D:/AndroidSdkHLEIG/ndk/29.0.14206865/toolchains/llvm/prebuilt/windows-x86_64/bin")
SITES = {"00853E70": "2086d00", "00853E77": "2086f00"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def patch_generated(text):
    include = '#include "functions.h"'
    text = controls.patch(text, include, include + '\nextern void void_log(const char *format, ...);')
    for address, operand in SITES.items():
        trap = f'    void_lift_trap(0x{address}u, "clflush byte ptr [eax + 0x{operand}]");'
        replacement = f'''    {{
        /* The guest flush of coherent host memory needs no ARM operation. */
        static uint64_t hits_{address};
        uint64_t hit = __atomic_fetch_add(&hits_{address}, 1u, __ATOMIC_RELAXED);
        if (hit < 4u) void_log("[clflush] no-op site={address}");
    }}'''
        text = controls.patch(text, trap, replacement)
    return text


def verify_fixed(data):
    for address, operand in SITES.items():
        assert f"clflush byte ptr [eax + 0x{operand}]".encode() not in data, address
        assert data.count(f"[clflush] no-op site={address}".encode()) == 1, address


def link(response, output):
    subprocess.run([
        LLVM / "clang.exe", "--target=aarch64-linux-android29", "-Wl,-z,max-page-size=16384",
        "-shared", "-Wl,-z,defs", "@" + str(response), "-o", output,
        "-lm", "-ldl", "-llog", "-landroid", "-lEGL", "-lGLESv3", "-laaudio", "-lz",
    ], cwd=ROOT, check=True)


def native():
    stage = OUT / "native"
    stage.mkdir(parents=True, exist_ok=True)
    old_response = ROOT / "work/build/d75/native/link.rsp"
    response_text = old_response.read_text(encoding="utf-8")
    parent_lib = ROOT / "work/build/d75/native/libds2.so"
    assert digest(parent_lib.read_bytes()) == R58_NATIVE_SHA256

    replay = stage / "r58-replay.so"
    link(old_response, replay)
    assert digest(replay.read_bytes()) == R58_NATIVE_SHA256, "R58 link inputs drifted"

    original = ROOT / "generated/deadspace2/functions_0354.c"
    generated = stage / original.name
    generated.write_text(patch_generated(original.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    obj = stage / generated.with_suffix(".o").name
    flags = json.loads((ROOT / "build/android/libds2.json").read_text(encoding="utf-8"))["generated_cflags"]
    subprocess.run([LLVM / "clang.exe", *flags, "-I" + str(original.parent), "-c", generated, "-o", obj], cwd=ROOT, check=True)
    verify_fixed(obj.read_bytes())

    replacements = [entry for entry in response_text.splitlines() if entry.endswith('/functions_0354.o"')]
    assert len(replacements) == 1
    response = stage / "link.rsp"
    response.write_text(controls.patch(response_text, replacements[0], f'"{obj.as_posix()}"'), encoding="utf-8", newline="\n")
    output = stage / "libds2.so"
    link(response, output)
    new_data = output.read_bytes()
    verify_fixed(new_data)
    proof = {
        "parentNativeSha256": R58_NATIVE_SHA256,
        "parentReplayed": True,
        "nativeSha256": digest(new_data),
        "changedObject": "functions_0354.o",
        "objectSha256": digest(obj.read_bytes()),
        "retainedNativeInput": "work/build/d75/native/input_fixed_swipe.o",
        "replacedFatalSites": list(SITES),
        "diagnosticMarkersPerSite": 4,
    }
    (stage / "verification.json").write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    return output


def stage_parent():
    stage = OUT / "r58-input"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    meta = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == R58_SHA256 and meta["entries"][LIB_ENTRY] == R58_NATIVE_SHA256
    meta["apk"] = R58_APK
    (stage / "package.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return stage


def source(dst):
    shutil.copytree(BASE / "src", dst)
    main = dst / "MainActivity.java"
    text = main.read_text(encoding="utf-8")
    label = "Android   ·   0.2.58"
    assert text.count(label) == 2
    main.write_text(text.replace(label, "Android   ·   " + VERSION), encoding="utf-8", newline="\n")

    journal = dst / "GameJournal.java"
    text = controls.patch(
        journal.read_text(encoding="utf-8"),
        "source=filtered ds2.log; zero means no matching diagnostic marker was captured",
        "source=ds2.log; marker count capped at four per site; zero means no matching marker was captured",
    )
    journal.write_text(text, encoding="utf-8", newline="\n")


def build(label):
    lib = native()
    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage_parent(), OUT, R58_SHA256, VERSION, CODE, source, False,
                      {LIB_ENTRY: lib}, application_id=APPL_ID)
    out = OUT / label
    package = out / f"DS2Game-arm64-{VERSION}.apk"
    with zipfile.ZipFile(package) as current, zipfile.ZipFile(ROOT / "deliverables" / R58_APK) as prior:
        assert current.testzip() is None
        changed = {name for name in prior.namelist() if not name.startswith("META-INF/") and prior.read(name) != current.read(name)}
        assert changed == {"AndroidManifest.xml", "classes.dex", LIB_ENTRY}, changed
        data = current.read(LIB_ENTRY)
        assert digest(data) == digest(lib.read_bytes())
        verify_fixed(data)
        assert b"clflush-counters.txt" in current.read("classes.dex")
    apk = out / f"SomJs-DS2-Android-arm64-{VERSION}.apk"
    shutil.copyfile(package, apk)
    print("R59_APK", apk, digest(apk.read_bytes()))


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t1")
