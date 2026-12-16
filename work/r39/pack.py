"""Dual-build launcher. Test manifest stays at 18 for same-version device restore."""
from port import *
J=ROOT/'work/android/java/io/github/ds2port'
def java(out):
    out.mkdir(parents=True,exist_ok=True)
    save(out/'LauncherSettings.java',(HERE/'LauncherSettings.java').read_bytes())
    import integrate
    for n in ('RefreshPlan.java','RefreshMatch.java'):
        save(out/n,(HERE/n).read_bytes())
    for f in HERE.glob('Som*.java'):save(out/f.name,f.read_bytes())
    for f in J.glob('*.java'):
        s=f.read_text(encoding='utf8')
        if f.name=='MainActivity.java':
            a='    private SharedPreferences prefs;'
            s=v.change(s,a,a+'\n    private LauncherSettings settings;')
            a='        setContentView(buildUi());'
            s=v.change(s,a,'''        settings=new LauncherSettings(this);
        View front=buildUi();
        setContentView(front);
        LauncherSettings.safeArea(getWindow(),front);''')
            s=v.change(s,r'                postResult("启动自检（ARM64 上执行的原 PC 代码）:\n" + aot.text);','''                postResult(aot.passed==aot.total?"启动自检通过   ·   "+aot.passed+"/"+aot.total:aot.text);''')
            s=v.change(s,'        root.addView(playRow);','        root.addView(playRow);\n        settings.addTo(root,this::showSavedSelection);')
            s=v.change(s,'                ContentPacks packs = ContentPacks.inspect(playable, extra);','                ContentPacks packs = ContentPacks.inspect(playable, extra);\n                settings.patch(packs);')
            s=s.replace('死亡空间 2 · 安卓 ARM64 内部候选','死亡空间 2   /   Android   ·   0.2.17')
            s=s.replace('读取 6 个本体 DAT 和 movies/en。已安装本体可单独导入 Severed、汉化及 MarkerPatch.ini，无需 EXE。','ARM64  ·  启动时应用设置')
            s=s.replace('Color.rgb(18, 20, 24)','Color.rgb(9, 21, 28)')
            s=v.change(s,'        button.setText(text);','''        button.setText(text);
        boolean play="启动游戏".equals(text);
        button.setAllCaps(false);
        button.setTextSize(play?17:13);
        button.setMinimumWidth(0);button.setMinWidth(0);
        button.setPadding(dp(5),dp(7),dp(5),dp(7));
        button.setTextColor(play?0xff07202a:("清理本机".equals(text)?0xffffb29b:0xffc7e1eb));
        android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();
        bg.setColor(play?0xff70e1e6:0xff132833);bg.setCornerRadius(dp(10));button.setBackground(bg);
        if(play)button.setTypeface(Typeface.DEFAULT_BOLD);''')
            s=v.change(s,'''        row.addView(button, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));''','''        LinearLayout.LayoutParams layout=new LinearLayout.LayoutParams(0,ViewGroup.LayoutParams.WRAP_CONTENT,1f);
        if(row.getChildCount()>0)layout.leftMargin=dp(6);
        if(!play)layout.topMargin=dp(6);
        row.addView(button,layout);''')
        if f.name=='ContentPacks.java':
            i=s.index('        if (marker) text +=')
            j=s.index('        return text;',i)
            s=s[:i]+'''        if(marker) text += "\\n已识别 Marker Patch 配置 · 以启动器为准";
'''+s[j:]
        if f.name=='GameActivity.java':
            a='    private native void nativeSurface(Surface surface);'
            s=v.change(s,a,a+'\n    private native boolean nativeSettings(int[] values);')
            a='        nativeContent(extra != null, packs.severed, packs.anisotropy, packs.skipIntro, packs.fixInputHistory);'
            s=v.change(s,a,'''        LauncherSettings config=new LauncherSettings(this);
        config.patch(packs);
        if(!nativeSettings(config.snapshot())){
            android.widget.Toast.makeText(this,"启动器设置读取失败",android.widget.Toast.LENGTH_LONG).show();
            finish();return;
        }
'''+a)
            s=v.change(s,'        pad.setInvertABXY(packs.invertABXY);','''        pad.setInvertABXY(packs.invertABXY);
        pad.configure(config.value("mode"),config.value("sensitivity"),config.value("opacity"));''')
        if f.name=='TouchPad.java':
            s=v.change(s,'    private boolean invertABXY;','''    private boolean invertABXY;
    private boolean flexible=true;
    private float swipeGain=1.f;
    void configure(int mode,int sensitivity,int opacity){
        flexible=mode==0;
        smart=mode!=2;
        controller=true;
        swipeGain=.01f*sensitivity;
        setAlpha(.01f*opacity);
    }''')
            s=v.change(s,'            key(1.46f,.76f,2.1f,smart ?', '            if(flexible)key(1.46f,.76f,2.1f,smart ?')
            s=v.change(s,'game.nativeOverlaySwipe((x-f.x)/getHeight(),(f.y-y)/getHeight());','game.nativeOverlaySwipe((x-f.x)*swipeGain/getHeight(),(f.y-y)*swipeGain/getHeight());')
        if f.name=="GameActivity.java":
            s=integrate.activity(s)
            s=v.change(s,'    private TouchPad pad;',"""    private TouchPad pad;
    native void nativeSom(int[] status);
    native void nativeWheel(int delta);
    SurfaceView somSurface(){return surfaceView;}
    boolean somPointer(float x,float y){return nativePointer(x,y,false);}""")
            s=v.change(s,'pad = new TouchPad(this);','pad = config.value("mode")==3?new SomPad(this):new TouchPad(this);')
        if f.name=='TouchPad.java':
            s=v.change(s,'final class TouchPad','class TouchPad')
        save(out/f.name,s)

def build(label,trial=True,native='n1'):
    resources()
    out=BUILD/label
    lib=BUILD/native/'native/libds2.so'
    assert v.sha(lib)==json.loads((lib.parent/'native.json').read_text())['lib']
    files,extras=code()
    assert all((lib.parent/f.name).read_text()==s for f,s in files.items())
    assert all((lib.parent/n).read_bytes()==t for n,t in extras.items())
    classes=out/'classes';dex=out/'dex';src=out/'src'
    bt=v.BT;jar=v.SDK/'platforms/android-35/android.jar'
    jdk=Path(v.ENV['JAVA_HOME'])/'bin'
    version='0.2.16-internal' if trial else '0.2.17-internal'
    vc=18 if trial else 19
    apk=out/f'DS2Game-arm64-{version}.apk'
    assert not apk.exists()
    java(src)
    classes.mkdir(exist_ok=True);dex.mkdir(exist_ok=True)
    v.run(jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    v.run(bt/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    manifest=out/'AndroidManifest.xml'
    save(manifest,(ROOT/'work/android/AndroidManifest.xml.in').read_text(encoding='utf8').replace('</application>','<activity android:name=".SomEditor" android:exported="false" android:screenOrientation="sensorLandscape" android:theme="@android:style/Theme.DeviceDefault.NoActionBar.Fullscreen" /></application>').replace('@DEBUGGABLE@',' android:debuggable="true"'))
    aapt=bt/'aapt2.exe'
    raw=out/'raw.apk'
    v.run(aapt,'link','-o',raw,'-I',jar,'--manifest',manifest,'-A',ROOT/'work/android/assets','-A',ASSETS,'--min-sdk-version','29','--target-sdk-version','35','--version-code',vc,'--version-name',version)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(v.APK) as old:
        z.write(dex/'classes.dex','classes.dex')
        z.write(lib,v.SO)
        for n in old.namelist():
            if n.startswith('lib/') and n!=v.SO:z.writestr(n,old.read(n))
    aligned=out/'aligned.apk'
    v.run(bt/'zipalign.exe','-f','-P','16','4',raw,aligned)
    v.run(bt/'apksigner.bat','sign','--ks',v.KEYS/'ds2-internal.p12','--ks-key-alias','ds2','--ks-pass','file:'+str(v.KEYS/'keystore.pass'),'--min-sdk-version','29',
        '--v1-signing-enabled','true','--v2-signing-enabled','true','--v3-signing-enabled','true','--v4-signing-enabled','false','--out',apk,aligned)
    cert=v.verify(apk)
    assert cert==v.verify(v.APK)
    v.run(bt/'zipalign.exe','-c','-P','16','4',apk)
    badging=v.run(aapt,'dump','badging',apk)
    assert "name='io.github.ds2port'" in badging and f"versionCode='{vc}'" in badging and f"versionName='{version}'" in badging
    with zipfile.ZipFile(apk)as z,zipfile.ZipFile(v.APK)as old:
        assert z.testzip() is None
        entries={n:v.sha(z.read(n))for n in z.namelist()if not n.startswith('META-INF/')}
        base={n for n in old.namelist() if not n.startswith('META-INF/')}
        assert set(entries)==base|{'assets/'+f.name for f in ASSETS.iterdir() if f.is_file()},entries.keys()
        for f in ASSETS.iterdir():assert entries['assets/'+f.name]==v.sha(f)
        for n in base-{'classes.dex','AndroidManifest.xml',v.SO}:assert entries[n]==v.sha(old.read(n))
        assert b'LauncherSettings' in z.read('classes.dex') and b'nativeSettings' in z.read('classes.dex')
    meta=dict(apk=apk.name,version=version,code=vc,signer=cert,sha256=v.sha(apk),bytes=apk.stat().st_size,entries=entries)
    if not trial:
        tested=json.loads((BUILD/sys.argv[3]/'package.json').read_text())
        assert [k for k in entries if entries[k]!=tested['entries'][k]]==['AndroidManifest.xml']
        meta['test_sha256']=tested['sha256']
        final=ROOT/'deliverables'/apk.name
        assert not final.exists()
        shutil.copyfile(apk,final)
        assert v.sha(final)==meta['sha256']
        save(EV/'android.json',json.dumps(meta,indent=2))
    save(out/'package.json',json.dumps(meta,indent=2))
    print(apk,meta['bytes'],meta['sha256'])
if __name__=='__main__':build(sys.argv[1],sys.argv[2]=='trial')
