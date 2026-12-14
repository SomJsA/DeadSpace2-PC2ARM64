from pathlib import Path

p = Path(r'F:\DS2-Android-DSH\ext\android-port-build\tools\build_android.py')
t = p.read_text(encoding='utf-8')

# 1. Toggle and early return in native_dependencies.
t = t.replace('HOST_DIRS = [port.HOST / "host", ROOT / "android/game"]',
              'HOST_DIRS = [port.HOST / "host", ROOT / "android/game"]\n'
              '# PORT_NO_NATIVE=1 builds the GLES/MojoShader path without DXVK, vkd3d-shader or\n'
              '# OpenAL Soft (audio then goes through the AAudio paths only).\n'
              'NO_NATIVE = __import__("os").environ.get("PORT_NO_NATIVE") == "1"\n'
              '_NO_NATIVE_HOST = {"d3d9_dxvk.c", "hlsl_vkd3d.c", "openal.c"}')

t = t.replace('''def native_dependencies(prepare=False):''',
              '''def native_dependencies(prepare=False):
    if NO_NATIVE:
        return {}, {}, set()''')

# 2. Skip the native-only sources.
t = t.replace('''    return sorted(source for folder in HOST_DIRS for source in folder.glob("*.c")
                  if not (folder == port.HOST / "host" and source.name.startswith("host64")))''',
              '''    return sorted(source for folder in HOST_DIRS for source in folder.glob("*.c")
                  if not (folder == port.HOST / "host" and source.name.startswith("host64"))
                  and not (NO_NATIVE and source.name in _NO_NATIVE_HOST))''')

# 3. Do not pass native include paths for the files that are no longer compiled.
t = t.replace('''        if source.name == "openal.c":
            flags.append("-I" + str(NATIVE / "build/src/openal-soft/include"))
        if source.name == "hlsl_vkd3d.c":
            flags.append("-I" + str(NATIVE / "reference/vkd3d/include"))
        if source.name == "d3d9_dxvk.c":
            flags += ["-I" + str(NATIVE / "dxvk"), "-I" + str(NATIVE / "build/dxvk")]''',
              '''        if not NO_NATIVE and source.name == "openal.c":
            flags.append("-I" + str(NATIVE / "build/src/openal-soft/include"))
        if not NO_NATIVE and source.name == "hlsl_vkd3d.c":
            flags.append("-I" + str(NATIVE / "reference/vkd3d/include"))
        if not NO_NATIVE and source.name == "d3d9_dxvk.c":
            flags += ["-I" + str(NATIVE / "dxvk"), "-I" + str(NATIVE / "build/dxvk")]''')

# 4. Link without the native archives and libc++.
t = t.replace('''                    "@" + str(response), "-o", str(out), "-lm", "-ldl", "-llog", "-landroid",
                    str(NATIVE / "build/dxvk/libport_dxvk.a"),
                    str(NATIVE / "build/vkd3d/libvkd3d_shader.a"), "-Wl,--exclude-libs,libvkd3d_shader.a",
                    "-L" + str(runtime["libc++_shared.so"].parent), "-lc++_shared",
                    "-lEGL", "-lGLESv3", "-laaudio", "-lz"], cwd=ROOT, check=True)''',
              '''                    "@" + str(response), "-o", str(out), "-lm", "-ldl", "-llog", "-landroid",
                    *([] if NO_NATIVE else [
                        str(NATIVE / "build/dxvk/libport_dxvk.a"),
                        str(NATIVE / "build/vkd3d/libvkd3d_shader.a"), "-Wl,--exclude-libs,libvkd3d_shader.a",
                        "-L" + str(runtime["libc++_shared.so"].parent), "-lc++_shared"]),
                    "-lEGL", "-lGLESv3", "-laaudio", "-lz"], cwd=ROOT, check=True)''')

p.write_text(t, encoding='utf-8')
print('patched build_android.py for PORT_NO_NATIVE')
