"""Build the Android diagnostics launcher over the exact dev-044 game libraries."""
import json, os, re, sys, shutil, zipfile
from pathlib import Path
P=Path(__file__).resolve().parent
R=P.parents[2]
sys.path.insert(0,str(R/'work/r44'))
import package44 as old
from audio_fix import sign,v
BASE=R/'work/build/r44/final'
OUT=R/'work/build/dev-045'
SRC=['GameJournal.java','TraceFrames.java','ReportChoices.java','Diagnostics.java']
VERSION='0.2.23-internal'
CODE=25
PIN='7d74bb80ca99056a9546a2cf2a60e15eae24db57861807078110aef096319211'
read,emit=old.read,old.emit

def source(src):
    old.stages(src)
    assert {p.name:v.sha(p) for p in src.glob('*.java')}=={p.name:v.sha(p) for p in (BASE/'src').glob('*.java')}
    for name in SRC:
        shutil.copyfile(P/name,src/name)
    f=src/'MainActivity.java'
    s=v.change(read(f),'Android   ·   0.2.21','Android   ·   0.2.23')
    s=v.change(s,'    private Button pickButton;', '    private final Diagnostics logPicker=new Diagnostics();\n    private Button diagnosticsButton;\n    private Button pickButton;')
    s=v.change(s,'        root.addView(row3);','''        root.addView(row3);

        LinearLayout diagnostics = new LinearLayout(this);
        diagnosticsButton=addButton(diagnostics,"导出闪退日志",()->{
            if (busy || wifiServer!=null) {toast("请先完成文件操作或停止 Wi-Fi 导入");return;}
            logPicker.ask(this,diagnosticsButton,worker);
        });
        root.addView(diagnostics);''')
    s=v.change(s,'        super.onActivityResult(requestCode, resultCode, data);','''        super.onActivityResult(requestCode, resultCode, data);
        if(requestCode==Diagnostics.CREATE) {
            logPicker.finishPicker(this,diagnosticsButton,worker,
                    resultCode==RESULT_OK && data!=null ? data.getData() : null);
            return;
        }''')
    s=v.change(s,'        addButton(playRow, "启动游戏", () -> {','''        addButton(playRow, "启动游戏", () -> {
            if (!diagnosticsButton.isEnabled()) {toast("请等待日志导出完成");return;}''')
    emit(f,s)
    f=src/'GameActivity.java'
    s=v.change(read(f),'        nativeContent(extra != null, packs.severed,','''        Diagnostics.prepare(this,source.getParentFile(),source,extra,packs.severed);
        nativeContent(extra != null, packs.severed,''')
    assert s.index('Diagnostics.prepare(') < s.index('int result = nativeStart(data,')
    emit(f,s)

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
    shutil.copyfile(BASE/manifest.name,manifest)
    raw=out/'raw.apk'
    v.run(v.BT/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'--min-sdk-version','29','--target-sdk-version','35','--version-code',CODE,'--version-name',VERSION)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(previous) as before:
        for k in before.namelist():
            if k.startswith(('assets/','lib/')):z.writestr(k,before.read(k))
        z.write(dex/'classes.dex','classes.dex')
    meta=sign(out,raw,VERSION,CODE)
    assert parent['signer']==meta['signer'] and set(parent['entries'])==set(meta['entries'])
    assert sorted(k for k,m in meta['entries'].items() if m!=parent['entries'][k])==['AndroidManifest.xml','classes.dex']
    apk=out/meta['apk']
    badges=v.run(v.BT/'aapt2.exe','dump','badging',apk)
    assert re.findall(r"^uses-permission: name='([^']+)'",badges,re.M)==['android.permission.INTERNET']
    with zipfile.ZipFile(apk) as z:
        code=z.read('classes.dex')
        assert all(x in code for x in (b'Diagnostics;',b'ReportChoices;',b'TraceFrames;',b'GameJournal;',b'SaveStorage;',b'ds2-crash.txt'))
        assert b'JournalTest' not in code
    print('PASS unchanged native code/assets, same signing certificate, no new permission')
if __name__=='__main__': build(sys.argv[1])
