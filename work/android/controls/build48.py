"""Assemble Android dev-048 on top of the verified dev-047 application."""
from pathlib import Path
import json,re,shutil,sys,zipfile
from build47 import R,P,v,read,emit,sign
BASE=R/'work/build/dev-047/t6'
OUT=R/'work/build/dev-048'
VERSION='0.2.27-internal'
CODE=29
PIN='7dd3615f7c50c08a71aade201c6e2c2e801a721c8ea04c500ddc2b8c211f79fd'
JAVA=Path(v.ENV['JAVA_HOME'])/'bin'

def storage(src):
    shutil.copyfile(P/'SaveManager.java',src/'SaveManager.java')
    f=src/'SaveStorage.java'
    emit(f,v.change(read(BASE/'src'/f.name),'    /** Returns the number', '''    static File directory(File data,boolean create) throws IOException {
        if (create) prepare(data);
        if (data==null || !data.isDirectory()) throw new IOException("应用存储不可用");
        File dir=data;
        for (int i=0;i<PARTS.length;i++) {
            dir=child(dir,PARTS[i],i!=0);
            if(!dir.exists()) return null;
        }
        return dir;
    }

    /** Returns the number'''))

def source(src):
    shutil.copytree(BASE/'src',src)
    storage(src)
    shutil.copyfile(P/'SaveScreen.java',src/'SaveScreen.java')
    f=src/'MainActivity.java'
    s=v.change(read(f),'Android   ·   0.2.26','Android   ·   '+VERSION.split('-')[0])
    anchor='        settings.addTo(root,this::showSavedSelection);'
    emit(f,v.change(s,anchor,anchor+'''
        LinearLayout savedGames = new LinearLayout(this);
        addButton(savedGames, "存档管理", () -> {
            if (busy || wifiServer!=null || !diagnosticsButton.isEnabled()) {
                toast("请先完成文件操作或停止 Wi-Fi 导入");return;
            }
            startActivity(new Intent(this,SaveScreen.class));
        });
        root.addView(savedGames);'''))
    f=src/'GameActivity.java'
    s=v.change(read(f),'    private boolean started;','    private SaveManager.Lease saveLease;\n    private boolean started;')
    s=v.change(s,'        guard.start();','''        guard.start();
        try {saveLease=new SaveManager.Lease(getFilesDir());}
        catch(java.io.IOException e) {
            android.widget.Toast.makeText(this,e.getMessage(),android.widget.Toast.LENGTH_LONG).show();
            finish();return;
        }''')
    emit(f,v.change(s,'        guard.close();','''        if(!started && saveLease!=null)saveLease.close();
        guard.close();'''))

def assemble(label,base,outroot,pin,version,code,make_source,add_screen,assets=None,*,application_id='io.github.ds2port'):
    assets=assets or {}
    assert re.fullmatch(r't[1-9][0-9]*',label)
    out=outroot/label
    parent=json.loads(read(base/'package.json'))
    old=R/'deliverables'/parent['apk']
    assert v.sha(old)==pin==parent['sha256'] and v.verify(old)==parent['signer']
    out.mkdir(parents=True)
    src=out/'src'
    make_source(src)
    jar=v.SDK/'platforms/android-35/android.jar'
    classes=out/'classes';dex=out/'dex'
    classes.mkdir();dex.mkdir()
    v.run(JAVA/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    v.run(v.BT/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    raw=out/'raw.apk'
    manifest=out/'AndroidManifest.xml'
    if add_screen:
        emit(manifest,v.change(read(base/manifest.name),'</application>','''
        <activity android:name=".SaveScreen" android:exported="false"
            android:windowSoftInputMode="adjustResize"
            android:configChanges="orientation|screenSize|keyboardHidden|keyboard|navigation|screenLayout|uiMode" />
    </application>'''))
    else:
        shutil.copyfile(base/manifest.name,manifest)
    v.run(v.BT/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'--min-sdk-version','29','--target-sdk-version','35','--version-code',code,'--version-name',version)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(old) as before:
        for k in before.namelist():
            if k in assets:z.write(assets[k],k)
            elif k.startswith(('assets/','lib/')):z.writestr(k,before.read(k))
        z.write(dex/'classes.dex','classes.dex')
    meta=sign(out,raw,version,code,application_id=application_id)
    diff={k for k,h in meta['entries'].items() if parent['entries'].get(k)!=h}
    assert parent['signer']==meta['signer'] and set(meta['entries'])==set(parent['entries'])
    assert diff=={'AndroidManifest.xml','classes.dex',*assets}
    badges=v.run(v.BT/'aapt2.exe','dump','badging',out/meta['apk'])
    assert re.findall(r"^uses-permission: name='([^']+)'",badges,re.M)==['android.permission.INTERNET']
    print("PASS",sorted(diff),meta['sha256'])

def build(label):
    assemble(label,BASE,OUT,PIN,VERSION,CODE,source,True)
if __name__=='__main__':build(sys.argv[1])
