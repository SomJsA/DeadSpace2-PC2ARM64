"""Local integrity checks for DS2's ad-hoc, JIT-free arm64 game client."""
import hashlib,plistlib,struct,sys,uuid,zipfile,pefile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
def sha(data):return hashlib.sha256(data).hexdigest()
def verify_data():
    original=(root/'inputs/game/deadspace2.exe').read_bytes()
    data=(root/'generated/input/ds2-globals.bin').read_bytes()
    assert sha(original)=='75e7ee56e867463126a2433e0386926a921dba96498fd439db989b8b8edc4721'
    assert sha(data)=='06604b5b0707f72741883aa94e2e6ba686247db666bdce80161f0e4462743ab6'
    pe=pefile.PE(data=original,fast_load=True)
    image=pe.get_memory_mapped_image()
    magic,base,size,entry,count=struct.unpack_from('<8sIIII',data)
    assert (magic,base,size,entry)==(b'DS2AOT02',0x400000,pe.OPTIONAL_HEADER.SizeOfImage,pe.OPTIONAL_HEADER.AddressOfEntryPoint)
    assert struct.unpack_from('<I',data,48)[0]==len(pe.sections)
    at=52
    for s in pe.sections:
        assert struct.unpack_from('<8sIII',data,at)==(s.Name,s.VirtualAddress,s.Misc_VirtualSize,s.Characteristics)
        at+=20
    last=4096
    for _ in range(count):
        rva,n=struct.unpack_from('<II',data,at);at+=8
        assert last<=rva and 0<n<=size-rva and not rva<=entry<rva+n
        assert data[at:at+n]==image[rva:rva+n]
        last=rva+n;at+=n
    assert at==len(data) and count==935
    print('Verified',count,'AOT ranges, static image bytes',len(data))
    return original,data
def macho(b,constants):
    magic,cpu,sub,kind,n,commands,flags,reserved=struct.unpack_from('<8I',b)
    assert (magic,cpu,kind)==(0xfeedfacf,0x100000c,2) and flags&0x200000
    assert not flags&0x20000 # MH_ALLOW_STACK_EXECUTION
    off=32;deps=[];sections={};platform=None;signature=None;identifier=None
    for _ in range(n):
        cmd,length=struct.unpack_from('<II',b,off)
        assert length>=8 and off+length<=32+commands
        if cmd==0x19:
            name,addr,span,start,size,maxprot,prot,num,options=struct.unpack_from('<16sQQQQIIII',b,off+8)
            assert prot&6!=6 and start+size<=len(b),name
            for j in range(num):
                label,seg,va,sz,pos=struct.unpack_from('<16s16sQQI',b,off+72+j*80)
                sections[label.rstrip(b'\0')]=(pos,sz)
        elif cmd==0x32:
            platform,minimum,sdk=struct.unpack_from('<III',b,off+8)
            assert (platform,minimum)==(2,15<<16),(platform,minimum)
        elif cmd==0x1b:
            identifier=str(uuid.UUID(bytes=b[off+8:off+24])).upper()
        elif cmd==0x1d:
            pos,size=struct.unpack_from('<II',b,off+8)
            signature=b[pos:pos+size]
            assert len(signature)==size and signature[:4]==b'\xfa\xde\x0c\xc0'
        elif cmd in [0xc,0x80000018,0x8000001f]:
            dep=b[off+struct.unpack_from('<I',b,off+8)[0]:off+length].split(b'\0')[0].decode()
            assert dep.startswith(('/usr/lib/','/System/Library/Frameworks/')),dep
            deps.append(dep)
        off+=length
    assert off==32+commands and identifier and platform and signature
    assert all(f+'.framework' in str(deps) for f in ['UIKit','OpenGLES','AVFoundation','AudioToolbox'])
    assert not any(word in signature for word in [b'allow-jit',b'unsigned-executable-memory',b'dynamic-codesigning',b'get-task-allow'])
    assert b'__text' in sections and b'__thread_vars' in sections
    pos,size=sections[b'__ds2globals']
    assert size>=len(constants) and b[pos:pos+len(constants)]==constants
    _,table=sections[b'__void_shims']
    assert table>256*32 and table%32==0
    print('arm64 iOS',minimum>>16,'UUID',identifier,'system dependencies',len(deps))
    print('No RWX, executable stack or JIT entitlement. Shims',table//32,'__text',sections[b'__text'][1])
    return identifier
def verify(path):
    original,constants=verify_data()
    prefix='Payload/DS2Game.app/'
    with zipfile.ZipFile(path) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        for f in z.infolist():
            assert f.filename.startswith(prefix)
            name=f.filename[len(prefix):]
            assert name in ('Info.plist','DS2Game','_CodeSignature/CodeResources') or (name.startswith('Icon') and name.endswith('.png')),name
            if name=='DS2Game':
                assert f.external_attr>>16 & 0o111
                binary=z.read(f)
                assert original not in binary
                ident=macho(binary,constants)
        info=plistlib.loads(z.read(prefix+'Info.plist'))
        shared=path.stem.endswith('-LC')
        assert info['CFBundleIdentifier']==('io.github.ds2port.ios.lc' if shared else 'io.github.ds2port.ios')
        assert info['CFBundleShortVersionString']=='0.2.12' and info['CFBundleVersion']==('2' if shared else '1')
        assert bool(info.get('DS2LCSharedData'))==shared
        if shared:
            assert info['CFBundleDisplayName']=='DS2 LC'
            assert b'DS2-I1-LC.start' in binary and b'DS2_I1_RUN' not in binary
        assert info['MinimumOSVersion']=='15.0' and info['CFBundleExecutable']=='DS2Game'
        assert info['LSSupportsOpeningDocumentsInPlace'] and info['UIFileSharingEnabled']
        assert not ('UIBackgroundModes' in info or 'NSMicrophoneUsageDescription' in info)
        assert prefix+'_CodeSignature/CodeResources' in z.namelist()
    print('No EXE, DAT, VP6, PC modules, provisioning profile or keys in payload.')
    print('IPA',path.stat().st_size,sha(path.read_bytes()),path.name)
    print('arm64 executable',len(binary),sha(binary))
    if len(sys.argv)>2:
        with zipfile.ZipFile(sys.argv[2]) as z:
            assert z.read('objects.txt')==(root/'work/build/ios-r1/mac-verify-a/objects.txt').read_bytes()
            assert len(z.read('objects.txt').splitlines())==806
            raw=z.read('DS2Game.unstripped')
            assert uuid.UUID(ident).bytes in raw[:65536]
            smap=z.read('DS2Game.map')
            for name in (b'_ios_audio_start',b'_ds2_episode_args',b'_void_dispatch_init',b'_void_input_touchpad_set',b'_ios_open_surface'):
                assert name in smap,name
            print('Matched symbols, link map and 806 AOT object names')
if __name__=='__main__':verify(Path(sys.argv[1]))
