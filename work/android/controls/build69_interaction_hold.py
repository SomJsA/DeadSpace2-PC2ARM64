"""Android R48 with fixed-displacement camera response and launcher cleanup."""
from pathlib import Path
import hashlib, json, re, shutil, subprocess, sys
from build48 import R, P, v, assemble, read, emit

BASE = R / "work/build/d68/t3"
OUT = R / "work/build/d69"
VERSION = "0.2.49-interaction-hold"
CODE = 51
PIN = "7d7b7a0549aa591a7f6e46b1bf26dcdd0d7c3577f6bd8934ede0a633a43d18d0"
NATIVE_OUT = OUT / "native"
CLANG = Path(r"D:/AndroidSdkHLEIG/ndk/29.0.14206865/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe")


def build_native():
    NATIVE_OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((R / "build/android/libds2.json").read_text(encoding="utf-8"))
    source = R / "ext/android-win32-d3d9-host/host/input.c"
    obj = NATIVE_OUT / "input_fixed_swipe.o"
    flags = list(meta["cflags"])+["-DPORT_ANDROID_APP", "-std=gnu11", "-Wall",
                                  "-Wno-unused-function", "-Wno-unused-variable"]
    v.run(CLANG, *flags, "-I" + str(source.parent), "-c", source, "-o", obj)

    base_rsp = R / "work/build/dev-047/t6/native/link.rsp"
    rsp = NATIVE_OUT / "link.rsp"
    text = base_rsp.read_text(encoding="utf-8")
    pattern = r'"[^"]*[/\\]ext[/\\]android-win32-d3d9-host[/\\]host[/\\]input\.o"'
    replaced, count = re.subn(pattern, '"' + obj.as_posix() + '"', text)
    if count != 1:
        raise RuntimeError(f"input.o link entry count {count}")
    rsp.write_text(replaced, encoding="utf-8")
    lib = NATIVE_OUT / "libds2.so"
    v.run(CLANG, "--target=aarch64-linux-android29", "-Wl,-z,max-page-size=16384",
          "-shared", "-Wl,-z,defs", "@" + str(rsp), "-o", lib,
          "-lm", "-ldl", "-llog", "-landroid", "-lEGL", "-lGLESv3", "-laaudio", "-lz")
    digest = hashlib.sha256(lib.read_bytes()).hexdigest()
    emit(NATIVE_OUT / "manifest.json", json.dumps({
        "source": str(source.relative_to(R)),
        "mode": "fixed displacement response",
        "input_object": str(obj.relative_to(R)),
        "libds2.so": digest,
        "bytes": lib.stat().st_size,
    }, ensure_ascii=False, indent=2) + "\n")
    return lib


def source(src):
    shutil.copytree(BASE / "src", src)
    for name in ("SomPad.java", "SomLayout.java", "SomProfiles.java", "SomEditor.java",
                 "UiLang.java", "LauncherSettings.java", "MainActivity.java"):
        shutil.copyfile(P / name, src / name)
    f = src / "MainActivity.java"
    text = read(f)
    for old in ("0.2.47-contextual-controls", "0.2.38-internal", "0.2.45-zero-rig-aim"):
        text = text.replace(old, VERSION)
    emit(f, text)


if __name__ == "__main__":
    native = build_native()
    ASSETS = {
        "assets/ds2-settings.json": P / "ds2-settings.json",
        "assets/controls/somjs.json": P / "somjs.json",
        "assets/controls/dv.json": P / "dv.json",
    }
    assemble(sys.argv[1] if len(sys.argv) > 1 else "t1", BASE, OUT, PIN, VERSION, CODE, source, False, ASSETS)


