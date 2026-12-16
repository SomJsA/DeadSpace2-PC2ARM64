"""Reproducible R43 Android-only build. No generated game code, keys or game files are copied to delivery."""
from audio_fix import *
sys.path.insert(0,str(R/'work/r41'))
import pack as prev
def read(path):return path.read_text('utf-8')
def emit(p,t):p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(t.encode('utf-8'))
def stages(src):
    prev.java(src)
    for old in (BASE/'src').glob('*.java'):
        assert read(old)==read(src/old.name),old.name
    # Keep the same validation and backup swap for both folder import and Wi-Fi.
    f=src/'DataImport.java'
    s=read(f)
    pos=s.index('        if (base == null && !ContentPacks.complete(stage))')
    s=s[:pos]+'''        String answer=activate(stage,destination,base);
        stage=null;
        return answer;
    }
    static String activate(File stage,File destination,File base)throws IOException {
'''+s[pos:].replace('        stage = null;\n','',1)
    emit(f,s)
    f=src/'WifiImportServer.java'
    old=read(f)
    ip=old[old.index('    private String localIpv4()'):old.index('    private void acceptLoop()')]
    emit(f,v.change(read(P/f.name),'    /*IP_SELECTOR*/',ip))
    emit(src/'ResumeImport.java',read(P/'ResumeImport.java'))
    f=src/'MainActivity.java'
    s=v.change(read(f),'Android   ·   0.2.19','Android   ·   0.2.20')
    s=v.change(s,'        root.addView(row3);','''        forgetWifi=addButton(row3,"清除断点",this::forgetIncomplete);
        forgetWifi.setVisibility(View.GONE);
        root.addView(row3);''')
    s=v.change(s,'    private void showSavedSelection() {','''    private void showSavedSelection() {
        if(wifiServer!=null)return;''')
    replace='Wi-Fi 导入只在局域网内监听，关闭后端口即释放。'
    s=v.change(s,replace,'传输中断后，重新开启同一导入模式，选择原文件夹即可续传。')
    s=s[:s.index('    private void startWifiImport(File base)')]+read(P/'wifi_ui.txt')+'\n'+s[s.index('    // --------------------------------------------------------- AOT checks'):]
    assert 'adb reverse' not in s
    emit(f,s)
def native_audio():
    lib=B/'sound1/native/libds2.so'
    if not lib.exists():return native(B/'sound1',source())
    assert v.sha(lib)==json.loads(read(lib.parent/'proof.json'))['lib']
    assert read(lib.parent/'dsound.c')==source()
    return lib
def build(label):
    assert re.fullmatch(r'[a-z0-9-]+',label)
    assert v.sha(OLD)==OLD_SHA
    out=B/label;src=out/'src'
    assert not (out/'package.json').exists()
    stages(src)
    lib=native_audio()
    classes=out/'classes';dex=out/'dex';assets=out/'assets'
    for d in (classes,dex,assets):d.mkdir(parents=True,exist_ok=True)
    assert not list(classes.glob('**/*.class'))
    page=(P/'wifi.html').read_bytes()
    assert page.count(b'__PATCH__')==1
    (assets/'ds2-wifi.html').write_bytes(page)
    assert json.loads(read(prev.ASSETS/'ds2-settings.json'))==prev.manifest()
    bt=v.BT;jar=v.SDK/'platforms/android-35/android.jar'
    jdk=Path(v.ENV['JAVA_HOME'])/'bin'
    v.run(jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    print('javac complete',flush=True)
    v.run(bt/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    manifest=out/'AndroidManifest.xml'
    shutil.copyfile(BASE/'AndroidManifest.xml',manifest)
    raw=out/'raw.apk'
    v.run(bt/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'-A',R/'work/android/assets','-A',prev.ASSETS,'-A',assets,'--min-sdk-version','29','--target-sdk-version','35','--version-code',22,'--version-name','0.2.20-internal')
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(OLD) as old:
        z.write(dex/'classes.dex','classes.dex')
        z.write(lib,v.SO)
        for k in old.namelist():
            if k.startswith('lib/') and k!=v.SO:z.writestr(k,old.read(k))
    info=sign(out,raw,'0.2.20-internal',22)
    before=json.loads(read(BASE/'package.json'))['entries']
    after=info['entries']
    assert after['assets/ds2-wifi.html']==v.sha(page)
    assert set(after)==set(before)|{'assets/ds2-wifi.html'}
    assert {k for k,j in before.items() if after[k]!=j}=={'AndroidManifest.xml','classes.dex','assets/ds2-settings.json',v.SO}
    assert after[v.SO]==v.sha(lib)
    with zipfile.ZipFile(OLD) as z:opts=json.loads(z.read('assets/ds2-settings.json'))
    one=lambda x:next(k for k in x['items'] if k['id']=='fontScale')
    one(opts)['note']=one(prev.manifest())['note']
    assert opts==prev.manifest()
    print('PASS matched audio / launcher schema / file set')
if __name__=='__main__': build(sys.argv[1])