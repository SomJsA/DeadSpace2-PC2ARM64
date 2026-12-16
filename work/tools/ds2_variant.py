"""Build single-library variants of the internally signed R32 package. Reuse a verified local object cache, never rebuild or replace the installed release here."""
import hashlib,json,os,sys,struct,re,subprocess,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

R=Path(__file__).resolve().parents[2]
B=R/'build/android'
H=R/'ext/android-win32-d3d9-host/host'
G=R/'generated/deadspace2'
PROBE=R/'work/build/r32-near/bench'
SDK=Path('D:/AndroidSdkHLEIG')
BT=SDK/'build-tools/35.0.0'
CC=SDK/'ndk/29.0.14206865/toolchains/llvm/prebuilt/windows-x86_64/bin/clang.exe'
APK=R/'deliverables/DS2Game-arm64-0.2.12-internal.apk'
SO='lib/arm64-v8a/libds2.so'
META=json.loads((B/'libds2.json').read_text())
ENV=dict(os.environ,JAVA_HOME=r'C:\Program Files\Microsoft\jdk-21.0.12.101-hotspot')
KEYS=R/'work/keys'
def sha(f):
    if isinstance(f,bytes):return hashlib.sha256(f).hexdigest()
    return sha(f.read_bytes())
def run(*args):
    r=subprocess.run(list(map(str,args)),cwd=R,capture_output=True,env=ENV)
    if r.returncode:raise RuntimeError(str(args[0])+' failed\n'+(r.stdout+r.stderr).decode(errors='replace')[-1500:])
    return r.stdout.decode(errors='replace')
def change(s,a,b,n=1):
    if s.count(a)!=n:raise ValueError((a,s.count(a),n))
    return s.replace(a,b)
def compile_obj(pair):
    source,txt=pair
    dest=OUT/source.name
    obj=dest.with_suffix('.o')
    dest.write_text(txt,encoding='utf8')
    flags=META['generated_cflags'] if source.parent==G else META['cflags']+['-DPORT_ANDROID_APP','-std=gnu11','-Wall','-Wno-unused-function','-Wno-unused-variable']
    run(CC,*flags,'-I'+str(source.parent),'-c',dest,'-o',obj)
    print('compiled',obj.name,flush=True)
    return (B/'obj'/source.relative_to(R)).with_suffix('.o'),obj
def verify(apk):
    v=run(BT/'apksigner.bat','verify','--verbose','--print-certs','--min-sdk-version','29',apk)
    assert 'v3 scheme (APK Signature Scheme v3): true' in v
    return re.search(r'certificate SHA-256 digest: (\w+)',v).group(1)
def build(files,label,extra,folder=PROBE):
    global OUT
    assert re.fullmatch(r'[a-z0-9-]+',label)
    OUT=folder/label
    OUT.mkdir(exist_ok=True,parents=True)
    if (OUT/('DS2-R32-'+label+'.apk')).exists():raise FileExistsError('probe label already used')
    assert sha(APK)=='0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
    assert META['shared'] and not META['native_dependencies'] and not json.loads((R/'android/game/build.json').read_text())['wraps']
    assert sha(B/'libds2.so')==META['sha256']
    for f,x in extra.items():(OUT/f).write_bytes(x)
    response=(B/'link.rsp').read_text()
    objects=[Path(x.strip('"')) for x in response.splitlines()]
    assert len(objects)==META['sources'] and all(f.is_file() for f in objects)
    with ThreadPoolExecutor(4) as p:
        for old,obj in p.map(compile_obj,files.items()):
            response=change(response,old.as_posix(),obj.as_posix())
    (OUT/'link.rsp').write_text(response)
    lib=OUT/'libds2.so'
    run(CC,'--target=aarch64-linux-android29','-Wl,-z,max-page-size=16384','-shared','-Wl,-z,defs','@'+str(OUT/'link.rsp'),'-o',lib,'-lm','-ldl','-llog','-landroid','-lEGL','-lGLESv3','-laaudio','-lz')
    print('linked',lib.stat().st_size,flush=True)
    apk=OUT/('DS2-R32-'+label+'.apk')
    if apk.exists():raise FileExistsError('use a new label to preserve the earlier probe')
    package(OUT,apk)
    return audit(apk,files,objects)

def package(OUT,apk,manifest=None,debug_dex=None):
    lib=OUT/'libds2.so' if debug_dex is None else B/'libds2.so'
    assert not apk.exists()
    with zipfile.ZipFile(APK) as a,zipfile.ZipFile(OUT/'base.apk','w') as z:
        assert sha(a.read(SO))==META['sha256']
        for e in a.infolist():
            if e.filename.startswith('META-INF/'):continue
            data=lib.read_bytes() if e.filename==SO else a.read(e)
            if manifest and e.filename=='AndroidManifest.xml':data=manifest
            z.writestr(e,data,compresslevel=2)
        if debug_dex is not None:z.writestr('classes2.dex',debug_dex,compress_type=zipfile.ZIP_DEFLATED)
    run(BT/'zipalign.exe','-f','-P','16','4',OUT/'base.apk',OUT/'aligned.apk')
    run(BT/'apksigner.bat','sign','--ks',KEYS/'ds2-internal.p12','--ks-key-alias','ds2',
        '--ks-pass','file:'+str(KEYS/'keystore.pass'),
        '--min-sdk-version','29','--v1-signing-enabled','true','--v2-signing-enabled','true',
        '--v3-signing-enabled','true','--v4-signing-enabled','false','--out',apk,OUT/'aligned.apk')
    run(BT/'zipalign.exe','-c','-P','16','4',apk)

def audit(apk,files,objects):
    OUT=apk.parent
    lib=OUT/'libds2.so'
    cert=verify(apk)
    assert cert==verify(APK)
    def entries(a):return {n:sha(a.read(n)) for n in a.namelist() if not n.startswith('META-INF/')}
    with zipfile.ZipFile(APK) as a,zipfile.ZipFile(apk) as b:
        x,y=entries(a),entries(b)
        assert b.testzip() is None and x.keys()==y.keys() and [k for k in x if x[k]!=y[k]]==[SO]
        assert sha(lib)==y[SO]
    m=dict(apk=str(apk),sha256=sha(apk),bytes=apk.stat().st_size,signer=cert,
        baseline=sha(APK),lib=sha(lib),base_so=META['sha256'],objects=len(objects),files=[f.name for f in files],other_entries_identical=len(x)-1)
    (OUT/'manifest.json').write_text(json.dumps(m,indent=2))
    print(json.dumps(m))
    return m
