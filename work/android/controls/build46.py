"""Assemble the two Java input profiles over the checked dev-045 game without changing its ABI."""
import json, os, re, sys, shutil, zipfile
from pathlib import Path
P=Path(__file__).resolve().parent
R=P.parents[2]
sys.path.insert(0,str(R/'work/android/diagnostics'))
import build45 as old
import gamepad46
from build45 import v,sign,read,emit
BASE=old.OUT/'b1'
OUT=R/'work/build/dev-046'
VERSION='0.2.24-internal'
CODE=26
PIN='bea9df368678df9b43560e406f38e707a3c6b3cfb23edb9af4f3216e357ce047'
FILES=['SomProfiles','SomLayout','SomArt','SomEditor','SomPad','LauncherSettings','RunWatch','GamepadState','HardwarePad','SessionExit']
PRESETS=['somjs','dv']
def source(src):
    old.source(src)
    assert {p.name:v.sha(p) for p in src.glob('*.java')}=={p.name:v.sha(p) for p in (BASE/'src').glob('*.java')}
    for name in FILES:
        shutil.copyfile(P/(name+'.java'),src/(name+'.java'))
    f=src/'MainActivity.java'
    emit(f,v.change(read(f),'Android   ·   0.2.23','Android   ·   0.2.24'))
    f=src/'GameActivity.java'
    s=v.change(read(f),'config.value("mode")==3?new SomPad(this)', 'SomProfiles.supports(config.value("mode"))?new SomPad(this,config.value("mode")==SomProfiles.DV)')
    s=v.change(s,'Diagnostics.prepare(this,source.getParentFile(),source,extra,packs.severed);',
        'guard.observe(Diagnostics.prepare(this,source.getParentFile(),source,extra,packs.severed));')
    s=v.change(s,'    private GamePower guard;', '''    private GamePower guard;
    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if(guard!=null)guard.trim(level);
    }''')
    emit(f,s)
    f=src/'Diagnostics.java'
    s=v.change(read(f),'static void prepare(Context c','static RunWatch prepare(Context c')
    s=v.change(s,'new GameJournal(data,c.getFilesDir()).beforeStart(stamp+profile(c));',
        '''stamp+=profile(c);
            new GameJournal(data,c.getFilesDir()).beforeStart(stamp);
            return new RunWatch(c,stamp);''')
    s=v.change(s,'Log.w(TAG,"Could not preserve previous run",e);','Log.w(TAG,"Could not preserve previous run",e);return null;')
    emit(f,s)
    f=src/'GamePower.java'
    s=v.change(read(f),'    private volatile long pausedAt, lockedAt;', '''    private volatile long pausedAt, lockedAt;
    private volatile RunWatch observe;
    private volatile int lastTemp=-1;
    void observe(RunWatch r){if(r!=null)r.temp=lastTemp;observe=r;}
    void trim(int level){RunWatch r=observe;if(r!=null)r.trim=level;}''')
    s=v.change(s,'        if (value < 0 || scale', '''        lastTemp=temp;
        RunWatch sample=observe;if(sample!=null)sample.temp=temp;
        if (value < 0 || scale''')
    s=v.change(s,'stop("background");','stop("background");\n        RunWatch r=observe;if(r!=null)r.tick(background!=0);')
    s=v.change(s,'        // Before killing the process,','        RunWatch w=observe;if(w!=null)w.stop(why);\n        // Before killing the process,')
    emit(f,s)
    gamepad46.patch(src,v,read,emit)

def schema(data):
    o=json.loads(data)
    fields={r['id']:r for r in o['items']}
    mode=fields['mode']
    assert mode['values']==[3,0,1,2] and mode['default']==3
    mode['values'].insert(1,4)
    mode['labels'].insert(1,'DV机的小巧思')
    mode['values'].insert(2,5)
    mode['labels'].insert(2,'纯手柄 · 无虚拟按键')
    mode['note']='SomJs 双指，DV 三指，分别保存。手柄输入自动隐藏屏幕按键，断开后恢复。纯手柄始终隐藏。'
    fields['sensitivity']['note']='设置基础滑动速度。两套小巧思可以再单独调节瞄准灵敏度。'
    return (json.dumps(o,ensure_ascii=False,indent=1)+'\n').encode('utf-8')

def build(label):
    assert re.fullmatch('[a-z0-9-]+',label)
    out=OUT/label
    parent=json.loads(read(BASE/'package.json'))
    previous=R/'deliverables'/parent['apk']
    assert parent['sha256']==v.sha(previous)==PIN and v.verify(previous)==parent['signer']
    out.mkdir(parents=True, exist_ok=False)
    src=out/'src'
    source(src)
    classes=out/'classes'; dex=out/'dex'
    classes.mkdir();dex.mkdir()
    jar=v.SDK/'platforms/android-35/android.jar'
    java=Path(v.ENV['JAVA_HOME'])/'bin'
    v.run(java/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    v.run(v.BT/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    manifest=out/'AndroidManifest.xml'
    emit(manifest,gamepad46.separate_game(read(BASE/manifest.name),v))
    raw=out/'raw.apk'
    v.run(v.BT/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'--min-sdk-version','29','--target-sdk-version','35','--version-code',CODE,'--version-name',VERSION)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(previous) as before:
        for k in before.namelist():
            if k=='assets/ds2-settings.json':z.writestr(k,schema(before.read(k)))
            elif k.startswith(('assets/','lib/')):z.writestr(k,before.read(k))
        for item in PRESETS:
            z.write(P/(item+'.json'),'assets/controls/'+item+'.json')
        z.write(dex/'classes.dex','classes.dex')
    meta=sign(out,raw,VERSION,CODE)
    assert parent['signer']==meta['signer'] and set(parent['entries'])|{'assets/controls/'+k+'.json' for k in PRESETS}==set(meta['entries'])
    assert {k for k,m in parent['entries'].items() if meta['entries'][k]!=m}=={'AndroidManifest.xml','classes.dex','assets/ds2-settings.json'}
    apk=out/meta['apk']
    badges=v.run(v.BT/'aapt2.exe','dump','badging',apk)
    assert re.findall(r"^uses-permission: name='([^']+)'",badges,re.M)==['android.permission.INTERNET']
    with zipfile.ZipFile(apk) as z:
        code=z.read('classes.dex')
        assert all(x in code for x in (b'Diagnostics;',b'ReportChoices;',b'TraceFrames;',b'GameJournal;',b'SomProfiles;',b'RunWatch;',b'HardwarePad;',b'nativeGamepad',b'SaveStorage;',b'ds2-crash.txt'))
        assert b'JournalTest' not in code
    print('PASS unchanged native code, same signing certificate, no new permission')
if __name__=='__main__': build(sys.argv[1])
