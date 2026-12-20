"""Android-only real playback endpoint, one changed object against the retained R41 link."""
from pathlib import Path
import sys,re,os,json,zipfile,uuid,shutil
P=Path(__file__).resolve().parent
R=P.parents[1]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
OLD=R/'deliverables/DS2Game-arm64-0.2.19-internal.apk'
OLD_SHA='8831913ee49ebd984472010e0b6513a7ad3039b4962ec4fe06e7ef4a401912e7'
B=R/'work/build/r43'
EV=R/'evidence/r43'
N=R/'work/build/r41/n6/native'
BASE=R/'work/build/r41/final'
def source():
    # WIN32 default render device maps to one logical mixer; AAudio chooses the physical route.
    guid=uuid.uuid5(uuid.NAMESPACE_DNS,'io.github.ds2port.android.aaudio.default')
    ids='static const uint8_t ds_android_endpoint[16]={' + ','.join('0x%02x'%k for k in guid.bytes_le)+'};\n'
    ids+='static const uint8_t ds_default_playback[16]={0x00,0x00,0xf0,0xde,0x6d,0x9c,0xed,0x47,0xaa,0xf1,0x4d,0xda,0x8f,0x2b,0x5c,0x03};\n'
    s=(v.H/'dsound.c').read_text('utf-8')
    # Do not link an accidental silent fallback in an APK.
    s,n=re.subn(r'__attribute__\(\(weak\)\) (.*?void_audio_output.*?\)) \{.*?\}',r'extern \1;',s)
    assert n==2
    tag='static uint32_t ds_enum_string('
    s=v.change(s,tag,ids+tag)
    s=v.change(s,'    void_call_guest(callback, 4, args, 1);','''    if (void_call_guest(callback, 4, args, 1)) {
        uint32_t id = void_galloc(16);
        if (id) {
            memcpy(GPTR(id), ds_android_endpoint, 16);
            args[0] = id;
            void_call_guest(callback, 4, args, 1);
            void_gfree(id);
        }
    }''')
    a=s.index('    /* No concrete endpoint GUID')
    b=s.index('\n}\n\nstatic uint32_t ds_capture_enumerate',a)
    s=s[:a]+'''    if (memcmp(GPTR(source), ds_default_playback, 16) &&
        memcmp(GPTR(source), ds_android_endpoint, 16)) return 0x88780078u;
    memcpy(GPTR(destination), ds_android_endpoint, 16);
    static int logged;
    if (!__atomic_exchange_n(&logged,1,__ATOMIC_RELAXED))
        void_log("[dsound] default playback resolved to Android AAudio");
    return DS_OK;'''+s[b:]
    return s
def link(rsp,lib):
    v.run(v.CC,'--target=aarch64-linux-android29','-Wl,-z,max-page-size=16384','-shared','-Wl,-z,defs','@'+str(rsp),'-o',lib,'-lm','-ldl','-llog','-landroid','-lEGL','-lGLESv3','-laaudio','-lz')
def native(dest,source_text):
    na=dest/'native';na.mkdir(parents=True,exist_ok=True)
    assert v.sha(OLD)==OLD_SHA
    stock=(N/'link.rsp').read_text()
    objects=[Path(t.strip('"')) for t in stock.splitlines()]
    assert len(objects)==867 and all(x.exists() for x in objects)
    assert v.sha(N/'libds2.so')==json.loads((BASE/'package.json').read_text())['entries'][v.SO]
    lib=na/'libds2.so'
    link(N/'link.rsp',lib)
    assert v.sha(lib)==v.sha(N/'libds2.so'),'cache differs'
    v.OUT=na
    orig,new=v.compile_obj((v.H/'dsound.c',source_text))
    rsp=na/'link.rsp'
    rsp.write_text(v.change(stock,orig.as_posix(),new.as_posix()))
    link(rsp,lib)
    assert b'default playback resolved to Android AAudio' in lib.read_bytes()
    (na/'proof.json').write_text(json.dumps(dict(previous=v.sha(N/'libds2.so'),source=v.sha(na/'dsound.c'),lib=v.sha(lib),identical_relink=True,reused=866),indent=2))
    return lib
def sign(dest,raw,version,code,*,application_id='io.github.ds2port'):
    bt=v.BT
    apk=dest/('DS2Game-arm64-'+version+'.apk')
    aligned=dest/'aligned.apk'
    assert not apk.exists()
    v.run(bt/'zipalign.exe','-f','-P','16','4',raw,aligned)
    v.run(bt/'apksigner.bat','sign','--ks',v.KEYS/'ds2-internal.p12','--ks-key-alias','ds2','--ks-pass','file:'+str(v.KEYS/'keystore.pass'),'--min-sdk-version','29',
        '--v1-signing-enabled','true','--v2-signing-enabled','true','--v3-signing-enabled','true','--v4-signing-enabled','false','--out',apk,aligned)
    cert=v.verify(apk)
    assert cert==v.verify(OLD)
    v.run(bt/'zipalign.exe','-c','-P','16','4',apk)
    badge=v.run(bt/'aapt2.exe','dump','badging',apk)
    assert f"package: name='{application_id}'" in badge and f"versionCode='{code}'" in badge and f"versionName='{version}'" in badge
    with zipfile.ZipFile(apk)as z:
        assert z.testzip() is None
        entries={n:v.sha(z.read(n)) for n in z.namelist() if not n.startswith('META-INF/')}
    meta=dict(apk=apk.name,version=version,code=code,sha256=v.sha(apk),signer=cert,bytes=apk.stat().st_size,entries=entries)
    (dest/'package.json').write_text(json.dumps(meta,indent=2))
    print(str(apk),meta['bytes'],meta['sha256'])
    return meta
def audioOnly(label):
    dest=B/label
    lib=native(dest,source())
    raw=dest/'raw.apk'
    with zipfile.ZipFile(OLD) as old,zipfile.ZipFile(raw,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
        for key in old.namelist():
            if not key.startswith('META-INF/'):
                if key==v.SO:z.write(lib,key)
                else:z.writestr(key,old.read(key),compress_type=old.getinfo(key).compress_type)
    meta=sign(dest,raw,'0.2.19-internal',21)
    log=json.loads((BASE/'package.json').read_text())
    assert set(meta['entries'])==set(log['entries'])
    assert [k for k,a in meta['entries'].items() if log['entries'][k]!=a]==[v.SO]
    print('Audio only, unchanged launcher and assets, v3 certificate matched.')
if __name__=='__main__':audioOnly('sound1')