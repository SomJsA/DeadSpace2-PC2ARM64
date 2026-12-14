"""The bridge's direct calls for the device's hot slots: each slot is the method the pinned header puts there, goes
through the generic dispatch (no special method), and behaves exactly as that dispatch does (test_dxvk_hot_slots.cpp,
run on Windows); the bridge still compiles strictly for Android."""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'build/dxvk-hot-slots'
HOT = {57: 'SetRenderState', 65: 'SetTexture', 69: 'SetSamplerState', 82: 'DrawIndexedPrimitive',
       87: 'SetVertexDeclaration', 92: 'SetVertexShader', 94: 'SetVertexShaderConstantF', 100: 'SetStreamSource',
       104: 'SetIndices', 107: 'SetPixelShader', 109: 'SetPixelShaderConstantF'}
METHOD = re.compile(r'STDMETHOD(?:_\(([^,]+),\s*(\w+)\)|\((\w+)\))\s*\(THIS(_)?\s*(.*?)\)\s*PURE;', re.S)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def device_methods(header):
    block = re.search(r'DECLARE_INTERFACE_\(IDirect3DDevice9,\s*IUnknown\)\s*\{(.*?)\n\};', header, re.S).group(1)
    return [(match, (match.group(1) or 'HRESULT').strip(), match.group(2) or match.group(3)) for match in METHOD.finditer(block)]


def section(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


class HotSlotsTest(unittest.TestCase):
    def test_hot_slots_match_generic_dispatch(self):
        load('generate_dxvk_bridge', ROOT / 'tools/generate_dxvk_bridge.py').main()
        source = (ROOT / 'dxvk/bridge.cpp').read_text()
        hot = source[source.index('bool hot_device_call('):]
        hot = hot[:hot.index('\n}\n') + 3]
        cases = dict((int(slot), name) for slot, name in re.findall(r'case (\d+):result=uint32_t\(d->(\w+)\(', hot))
        self.assertEqual(cases, HOT)
        # The pinned DXVK header and the Windows SDK's header put the same method in each hot slot.
        pinned = [name for _, _, name in device_methods((ROOT / 'reference/dxvk/include/native/directx/d3d9.h').read_text(encoding='utf-8'))]
        sdk_root = Path(r'C:\Program Files (x86)\Windows Kits\10\Include')
        sdk_header = sorted(sdk_root.iterdir())[-1] / 'shared/d3d9.h'
        sdk = device_methods(sdk_header.read_text(encoding='utf-8', errors='replace'))
        self.assertEqual(len(pinned), 119)
        self.assertEqual([name for _, _, name in sdk], pinned)
        for slot, name in HOT.items():
            self.assertEqual(pinned[slot], name)
        # Every hot slot is generically dispatched and none of them is a special method.
        dispatch = (ROOT / 'build/dxvk/bridge_dispatch.inc').read_text().splitlines()
        special = (ROOT / 'build/dxvk/bridge_special_names.inc').read_text().splitlines()
        device = lambda lines: lines[lines.index('case Kind::IDirect3DDevice9: switch(slot) {') + 1:]
        device_dispatch, device_special = device(dispatch), device(special)
        device_dispatch = device_dispatch[:device_dispatch.index('default: break;}break;')]
        device_special = device_special[:device_special.index('default: break;}break;')]
        rows = []
        for slot, name in HOT.items():
            row = f'case {slot}: return invoke(c,&IDirect3DDevice9::{name},"{name}");'
            self.assertIn(row, device_dispatch)
            self.assertFalse([line for line in device_special if line.startswith(f'case {slot}:')])
            rows.append(row)
        for slot, name in HOT.items():
            self.assertNotIn(f'"{name}"', section(source, 'uint32_t special(Context &c', 'template<class T>uint32_t private_data('))
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / 'hot_dispatch.inc').write_text('\n'.join(rows) + '\n')
        (OUT / 'hot_slots.inc').write_text(','.join(map(str, HOT)) + '\n')
        metadata = (ROOT / 'build/dxvk/bridge_metadata.inc').read_text().splitlines()
        (OUT / 'hot_kind.inc').write_text('\n'.join(line for line in metadata if line.startswith(('enum class Kind', 'template<class T> struct KindOf', 'template<> struct KindOf'))) + '\n')
        fixture = []
        for slot, (match, result, name) in enumerate(sdk):
            parameters = match.group(5).strip() if match.group(4) else ''
            declared, names = [], []
            for index, parameter in enumerate(parameters.split(',') if parameters else []):
                parameter = parameter.strip()
                if len(re.findall(r'\w+', re.sub(r'\bCONST\b|\bconst\b', '', parameter))) < 2 or parameter.endswith('*'):
                    parameter += f' p{index}'  # the header leaves this parameter unnamed
                declared.append(parameter)
                names.append(re.findall(r'\w+', parameter)[-1])
            if slot in HOT:
                body = '{return record(' + ','.join([str(slot)] + names) + ');}'
            else:
                body = '{}' if result == 'void' else '{return 0;}'
            head = match.group(0)[:match.group(0).index('(THIS')]
            fixture.append(head + '(' + ('THIS_ ' + ','.join(declared) if declared else 'THIS') + ') override ' + body)
        (OUT / 'hot_device.inc').write_text('\n'.join(fixture) + '\n')
        actual = [section(source, 'template<class T>T *memory(', 'uint32_t narrow_size('),
                  section(source, 'template<class T>T *object(', '\n'), '\n',
                  section(source, 'struct Context{', '\n'), '\n',
                  section(source, 'size_t elements(', 'template<class T,class=void>struct IsInterface:'),
                  section(source, 'template<class T,class=void>struct IsInterface:', 'D3DPRESENT_PARAMETERS native_parameters('), hot]
        (OUT / 'hot_actual.inc').write_text(''.join(actual))
        host = load('hot_host', ROOT / 'tests/host_environment.py')
        env, linker = host.environment('x64')
        commands = [[str(linker.parent / 'cl.exe'), '/nologo', '/O2', '/std:c++17', '/EHs', '/W3', '/I' + str(OUT), '/c',
                     str(ROOT / 'tests/test_dxvk_hot_slots.cpp'), '/Fo' + str(OUT / 'test.obj')],
                    [str(linker), '/nologo', str(OUT / 'test.obj'), '/OUT:' + str(OUT / 'test.exe')], [str(OUT / 'test.exe')]]
        for command in commands:
            result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, timeout=120)
            output = (result.stdout + result.stderr).decode(errors='replace')
            self.assertEqual(result.returncode, 0, output)
        print(output.strip())
        # The production bridge with the hot slots compiles for the device with warnings as errors.
        llvm = Path(os.environ.get('ANDROID_SDK_ROOT', Path.home() / 'AppData/Local/Android/Sdk')) / 'ndk/27.2.12479018/toolchains/llvm/prebuilt/windows-x86_64/bin'
        command = [str(llvm / 'clang++.exe'), '--target=aarch64-linux-android29', '-std=c++17', '-O2', '-fPIC', '-Wall', '-Wextra', '-Werror',
                   '-Wno-extern-c-compat', '-Wno-missing-field-initializers']
        for path in ['reference/dxvk/include/native/windows', 'reference/dxvk/include/native/directx', 'reference/dxvk/include/vulkan/include', 'build/dxvk']:
            command += ['-I', str(ROOT / path)]
        command += ['-c', str(ROOT / 'dxvk/bridge.cpp'), '-o', str(OUT / 'bridge-strict.o')]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=120)
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors='replace'))


if __name__ == '__main__':
    unittest.main()
