"""From the previously built AOT root: python3 -u ios/build_ipa.py [--compile-only]."""
from pathlib import Path
import concurrent.futures,hashlib,os,plistlib,shutil,subprocess,sys,zipfile
src=Path(__file__).resolve().parent
root=src.parent
sys.path.insert(0,str(root))
from compile_aot import sdk,base,clang
os.chdir(src)
out=root/'products'
cache=root/'host-obj'
out.mkdir(exist_ok=True)
cache.mkdir(exist_ok=True)
common=base+['-I../runtime','-I../generated','-Ihost','-Igame','-Ireference/mojoshader','-I.','-Wno-deprecated-declarations','-fblocks','-ferror-limit=6']
hdr=hashlib.sha256(repr(common).encode()+sdk('clang','--version').encode())
for folder in [Path('host'),Path('game'),Path('reference'),Path('.'),Path('../runtime')]:
    for f in sorted(folder.rglob('*') if folder!=Path('.') else folder.glob('*')):
        if f.suffix in ('.h','.inc') or f.name=='malloc.c': hdr.update(f.read_bytes())
hdr.update(Path('input/ds2-globals.bin').read_bytes())
def compile_one(f):
    flags=common[:]
    if f.parts[0]=='reference':
        flags+=['-w','-DMOJOSHADER_FLIP_RENDERTARGET','-DMOJOSHADER_DEPTH_CLIPPING']
        flags+=['-DSUPPORT_PROFILE_'+p+'=0' for p in ['HLSL','ARB1','ARB1_NV','METAL','SPIRV','GLSPIRV','GLSL120']]
    else:
        flags+=['-include','ios_host.h']
    if f.suffix=='.m': flags+=['-fobjc-arc']
    tag=hashlib.sha256(hdr.digest()+repr(flags).encode()+f.read_bytes()).hexdigest()[:16]
    obj=cache/(f.name+'-'+tag+'.o')
    if not obj.is_file():
        p=subprocess.run(flags+['-c',str(f),'-o',str(obj)+'.tmp'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (cache/(f.name+'.txt')).write_bytes(p.stdout)
        if p.returncode:
            print('FAIL',str(f),flush=True)
            return None
        os.replace(str(obj)+'.tmp',obj)
    return obj
sources=sorted(list(Path('host').glob('*.c'))+list(Path('game').glob('*.c'))+list(Path('reference/mojoshader').rglob('*.c'))+list(Path('.').glob('*.c'))+list(Path('.').glob('*.m')))
with concurrent.futures.ThreadPoolExecutor(int(os.environ.get('JOBS','3'))) as pool:
    objects=list(pool.map(compile_one,sources))
log=b''.join((cache/(f.name+'.txt')).read_bytes() for f in sources if (cache/(f.name+'.txt')).is_file())
(out/'host-compile.txt').write_bytes(log)
if None in objects:
    print('\n'.join(x[:200] for x in log.decode(errors='replace').splitlines() if 'error:' in x)[:4500])
    sys.exit(1)
print('HOST_READY',len(objects),flush=True)
if '--compile-only' in sys.argv: sys.exit(0)
aot=(root/'objects.txt').read_text().splitlines()
assert len(aot)==len(set(aot))==806
app=out/'Payload/DS2Game.app'
app.mkdir(exist_ok=True,parents=True)
raw=out/'DS2Game.unstripped'
binary=app/'DS2Game'
response=out/'ios.rsp'
response.write_text(''.join('"'+str(o)+'"\n' for o in objects+[root/o for o in aot]))
args=[clang,'-target','arm64-apple-ios15.0','-isysroot',sdk('--show-sdk-path'),'@'+str(response),'-o',str(raw),'-lz','-fobjc-arc','-Wl,-map,'+str(out/'DS2Game.map'),'-Wl,-no_adhoc_codesign']
for fw in ['Foundation','UIKit','QuartzCore','OpenGLES','AVFoundation','AudioToolbox','CoreGraphics','UniformTypeIdentifiers']:
    args+=['-framework',fw]
subprocess.run(args,check=True)
subprocess.run([sdk('-f','strip'),'-x','-S','-o',binary,raw],check=True)
with Path('Info.plist').open('rb') as fp: info=plistlib.load(fp)
info.update({'DTPlatformName':'iphoneos','DTSDKName':'iphoneos'+sdk('--show-sdk-version'),'CFBundleSupportedPlatforms':['iPhoneOS']})
with (app/'Info.plist').open('wb') as fp: plistlib.dump(info,fp,fmt=plistlib.FMT_BINARY)
for f in Path('.').glob('Icon*.png'):shutil.copyfile(f,app/f.name)
subprocess.run(['codesign','-f','-s','-','--timestamp=none',app],check=True)
subprocess.run(['codesign','--verify','--strict','--verbose=2',app],check=True)
suffix='-LC' if info.get('DS2LCSharedData') else ''
ipa=out/('DS2Game-arm64-iOS-0.2.12-I1'+suffix+'.ipa')
symbols=out/('DS2-iOS-I1'+suffix+'-symbols.zip')
with zipfile.ZipFile(ipa,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in sorted(app.rglob('*')):
        if f.is_file(): z.write(f,f.relative_to(out))
with zipfile.ZipFile(symbols,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
    for f in [raw,out/'DS2Game.map',response,root/'objects.txt']:z.write(f,f.name)
with (out/'verify.txt').open('w') as fp:
    for command in [['file',binary],['otool','-L',binary],['xcrun','vtool','-show-build',binary],['xcrun','dwarfdump','--uuid',binary,raw],['codesign','-dvv',app]]:
        subprocess.run(command,stdout=fp,stderr=fp,check=True)
    for f in [ipa,raw,binary,symbols]:
        print(f.name, f.stat().st_size,hashlib.sha256(f.read_bytes()).hexdigest(),file=fp)
print((out/'verify.txt').read_text()[-595:])
