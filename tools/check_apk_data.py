"""Cross-check the linked app payload, including bytes inside its shared objects."""
import hashlib
from pathlib import Path
import struct
import sys
import zipfile
import pefile
root=Path(__file__).resolve().parents[1]
original=(root/'inputs/game/deadspace2.exe').read_bytes()
static=(root/'generated/input/ds2-globals.bin').read_bytes()
pe=pefile.PE(data=original,fast_load=True)
image=pe.get_memory_mapped_image()
magic,base,size,entry,count=struct.unpack_from('<8sIIII',static)
assert (magic,base,size,entry)==(b'DS2AOT02',0x400000,pe.OPTIONAL_HEADER.SizeOfImage,pe.OPTIONAL_HEADER.AddressOfEntryPoint)
sections, = struct.unpack_from('<I',static,48)
assert sections == len(pe.sections)
offset=52
for s in pe.sections:
    assert struct.unpack_from('<8sIII',static,offset)==(s.Name,s.VirtualAddress,s.Misc_VirtualSize,s.Characteristics)
    offset+=20
last=0x1000
for _ in range(count):
    rva,n=struct.unpack_from('<II',static,offset)
    offset+=8
    assert last<=rva and 0<n<=size-rva and not rva<=entry<rva+n
    assert static[offset:offset+n] == image[rva:rva+n]
    last=rva+n
    offset+=n
assert offset==len(static) and count==935
def check_elf(data, name):
    assert data[:6]==b'\x7fELF\x02\x01' and int.from_bytes(data[18:20],'little')==183, name
    start, = struct.unpack_from('<Q',data,32)
    stride,num = struct.unpack_from('<HH',data,54)
    assert stride>=56 and start+stride*num<=len(data)
    text = False
    for i in range(num):
        at=start+i*stride
        kind,flags = struct.unpack_from('<II',data,at)
        if kind==1:
            assert flags & 3 != 3, f'{name}: writable executable segment'
            text |= bool(flags&1)
        elif kind==0x6474e551:
            assert not flags & 1, f'{name}: executable stack'
    assert text, name

with zipfile.ZipFile(sys.argv[1]) as z:
    for name in z.namelist():
        assert not name.lower().endswith(('.exe','.dat','.vp6','.p12','.jks','.keystore'))
        data=z.read(name)
        assert original not in data, name+' contains complete PC executable'
        if name.endswith('.so'):
            check_elf(data,name)
        if name.endswith('/libds2.so'):
            assert static in data
            assert hashlib.sha256(data).digest()==hashlib.sha256((root/'build/android/libds2.so').read_bytes()).digest()
            assert b'ds2-lua' in data and b'void_vm_ctx_barrier' not in data
            print('ARM64 game library',len(data),'bytes, sha256',hashlib.sha256(data).hexdigest())
    assert 'lib/arm64-v8a/libds2.so' in z.namelist()
print('Verified all',count,'data ranges;',len(static),'bytes; no embedded PC executable or external game files.')
