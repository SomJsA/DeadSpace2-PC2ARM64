"""Android R44. Rebuild only the launcher and manifest against the verified 22 payload."""
from pathlib import Path
import sys,os,subprocess,re,zipfile,json,shutil
P=Path(__file__).resolve().parent
R=P.parents[1]
sys.path.insert(0,str(R/'work/r43'))
from audio_fix import v,sign
import build as r43
BASE=R/'work/build/r43/w4'
ART=R/'work/build/r44'
EV=R/'evidence/r44/host'
EXPECTED='388ce2ebecda4a520bd3b1736235f5459d76fd5e6e1aa46f121e161b1c06a3e3'
CODE=23
VERSION='0.2.21-internal'
read,emit=r43.read,r43.emit

def stages(src):
    r43.stages(src)
    assert {p.name:v.sha(p) for p in src.glob('*.java')}=={p.name:v.sha(p) for p in (BASE/'src').glob('*.java')}
    main=src/'MainActivity.java'
    emit(main,v.change(read(main),'Android   ·   0.2.20','Android   ·   0.2.21'))
    f=src/'GameActivity.java'
    s=v.change(read(f),'    private boolean started;','    private boolean started;\n    private String dataPath;')
    s=v.change(s,'        Log.i(TAG, "loading native game library");',read(P/'save_activity.txt').rstrip())
    s=v.change(s,'        String data = getExternalFilesDir(null).getAbsolutePath();','        String data = dataPath;')
    s=v.change(s,'new java.io.File(getExternalFilesDir(null), "env.txt")','new java.io.File(dataPath, "env.txt")')
    assert s.index('SaveStorage.prepare(data)') < s.index('System.loadLibrary("ds2")') < s.index('int result = nativeStart(data,')
    assert 'source.getParentFile().getAbsolutePath()' in s
    emit(f,s)
    shutil.copyfile(P/'SaveStorage.java',src/'SaveStorage.java')

def make(label):
    assert re.fullmatch('[a-z0-9-]+',label)
    out=ART/label
    meta=json.loads(read(BASE/'package.json'))
    old=R/'deliverables'/meta['apk']
    assert v.sha(old)==EXPECTED==meta['sha256']
    assert v.verify(old)==meta['signer']
    assert 'SaveStorage.java sha256 '+v.sha(P/'SaveStorage.java') in read(EV/'storage-check.txt')
    src=out/'src'
    assert not out.exists(),out
    out.mkdir(parents=True)
    stages(src)
    classes=out/'classes';dex=out/'dex'
    classes.mkdir();dex.mkdir()
    bt=v.BT;jar=v.SDK/'platforms/android-35/android.jar'
    jdk=Path(v.ENV['JAVA_HOME'])/'bin'
    v.run(jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    print('javac complete',flush=True)
    v.run(bt/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    manifest=out/'AndroidManifest.xml'
    shutil.copyfile(BASE/'AndroidManifest.xml',manifest)
    raw=out/'raw.apk'
    v.run(bt/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'--min-sdk-version','29','--target-sdk-version','35','--version-code',CODE,'--version-name',VERSION)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(old) as before:
        for k in before.namelist():
            if k.startswith(('assets/','lib/')):z.writestr(k,before.read(k))
        z.write(dex/'classes.dex','classes.dex')
    info=sign(out,raw,VERSION,CODE)
    verify(label)

def verify(label):
    assert re.fullmatch('[a-z0-9-]+',label)
    out=ART/label
    bt=v.BT
    info=json.loads(read(out/'package.json'))
    meta=json.loads(read(BASE/'package.json'))
    apk=out/info['apk']
    assert v.verify(apk)==info['signer']==meta['signer'] and v.sha(apk)==info['sha256']
    assert info['version']==VERSION and info['code']==CODE
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        assert info['entries']=={k:v.sha(z.read(k)) for k in z.namelist() if not k.startswith("META-INF/")}
    for f in ("SaveStorage.java",):
        assert v.sha(P/f)==v.sha(out/'src'/f)
    assert info['signer']==meta['signer']
    assert set(info['entries'])==set(meta['entries'])
    changed=sorted(k for k,m in info['entries'].items() if m!=meta['entries'][k])
    assert changed==['AndroidManifest.xml','classes.dex'],changed
    apk=out/info['apk']
    badges=v.run(bt/'aapt2.exe','dump','badging',apk)
    perms=re.findall(r"^uses-permission: name='([^']+)'",badges,re.M)
    assert perms==['android.permission.INTERNET'],perms
    assert "minSdkVersion:'29'" in badges and "targetSdkVersion:'35'" in badges
    with zipfile.ZipFile(apk) as z:
        code=z.read('classes.dex')
        assert b'SaveStorage;' in code and b'[save44]' in code and b'.ds2-check-' in code and b'SaveStorageTest' not in code
    proof=dict(apk=info['sha256'],parent=EXPECTED,changed=changed,permissions=perms,signer=info['signer'],bytes=info['bytes'],source={p.name:v.sha(p) for p in sorted(P.glob('*.java'))},unchanged=sorted(set(info['entries'])-set(changed)))
    emit(EV/('build-'+label+'.json'),json.dumps(proof,indent=2))
    print('PASS only manifest version and DEX changed, same signer, no new permissions')
if __name__=='__main__':(verify if '--verify' in sys.argv else make)(sys.argv[1])