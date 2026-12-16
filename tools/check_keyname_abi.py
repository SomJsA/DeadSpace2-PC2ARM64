"""Verify the PC key-name call, the host stdcall pop, and the actual arm64 code."""
from pathlib import Path
import os
import re
import struct
import subprocess
import capstone
import pefile

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / 'ext/android-win32-d3d9-host/host'
LIB = ROOT / 'build/android/libds2.so'
NDK = Path(os.environ.get('ANDROID_NDK_HOME', r'D:\AndroidSdkHLEIG\ndk\29.0.14206865'))
BIN = NDK / 'toolchains/llvm/prebuilt/windows-x86_64/bin'
pe = pefile.PE(str(ROOT / 'inputs/game/deadspace2.exe'), fast_load=True)
pe.parse_data_directories(directories=[1])
base = pe.OPTIONAL_HEADER.ImageBase
iat, = [i.address for d in pe.DIRECTORY_ENTRY_IMPORT for i in d.imports if i.name == b'GetKeyNameTextW']
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
ops = list(md.disasm_lite(pe.get_data(0x831183-base, 20), 0x831183))
assert ops[-1][2:] == ('call', f'dword ptr [{iat:#x}]')
argc = sum(op[2] == 'push' for op in ops)
assert argc == 3
source = (HOST/'user32.c').read_text(encoding='utf-8')
symbols = subprocess.check_output([BIN/'llvm-nm.exe', LIB], text=True)
assert 'void_vm_ctx_barrier' not in symbols
for name in ('GetKeyNameTextW', 'GetKeyNameTextA'):
    assert f'WINAPI_EXPORT(U32, {name}, {argc})' in source
    start = int(re.search(r'^([0-9a-f]+) t '+name+'_entry$',symbols,re.M)[1],16)
    code = subprocess.check_output([BIN/'llvm-objdump.exe', '--no-show-raw-insn',
            f'--start-address={start}', f'--stop-address={start+128}', '-d', LIB], text=True)
    # Thread-local CPU.esp has byte offset 12. Follow the register from load to store.
    load = re.search(r'ldr\s+(w\d+), \[(x\d+), #0xc\]',code)
    added = re.search(r'add\s+(w\d+), '+load[1]+r', #0x10\s',code[load.end():])
    assert added and re.search(r'str\s+'+added[1]+r', \['+load[2]+r', #0xc\]',code)
    print(f'{name} compiled ESP increment = {4*(argc+1)} bytes')
# At 0x0043620A ESP must point to saved ESI. One extra stdcall dword leaks the
# adjacent synthetic return address; the next method takes its string at +0x18.
stub = pe.get_data(0x43620a-base, 4)
assert stub == bytes.fromhex('5e c2 0c 00')
stack = struct.pack('<II',0x12345678,0xdead0000)
def field(n):
    return struct.unpack_from('<I',stack,(n-argc)*4)[0]+24
assert field(4) == 0xdead0018 and field(3) == 0x12345690
print('PC IAT and saved ESI regression OK (before 0xDEAD0018, now this+24).')
