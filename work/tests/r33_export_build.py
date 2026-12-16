from pathlib import Path
import sys,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import ds2_variant as v
R=v.R
d=R/'work/build/r33/verify/export'
d.mkdir(exist_ok=True,parents=True)
jdk=Path(v.ENV['JAVA_HOME'])/'bin'
jar=v.SDK/'platforms/android-35/android.jar'
aapt=v.BT/'aapt2.exe'
apk=d/'DS2FrameVerify.apk'
assert not apk.exists()
xml=d/'AndroidManifest.xml'
src=(R/'work/android/AndroidManifest.xml.in').read_text(encoding='utf8').replace('@DEBUGGABLE@',' android:debuggable="true"')
src=v.change(src,'    </application>','''        <activity android:name=".FrameExportActivity" android:exported="true" android:noHistory="true"
            android:permission="android.permission.DUMP" android:excludeFromRecents="true" android:theme="@android:style/Theme.NoDisplay" />
    </application>''')
xml.write_text(src,encoding='utf8')
v.run(jdk/'javac.exe','-encoding','UTF-8','--release','8','-classpath',jar,'-d',d,R/'work/tests/FrameExportActivity.java')
v.run(v.BT/'d8.bat','--release','--min-api','29','--lib',jar,'--output',d,d/'io/github/ds2port/FrameExportActivity.class')
v.run(aapt,'link','-o',d/'res.apk','-I',jar,'--manifest',xml,'-A',R/'work/android/assets',
    '--min-sdk-version','29','--target-sdk-version','35','--version-code','14','--version-name','0.2.12-internal')
with zipfile.ZipFile(d/'res.apk')as z:
    v.package(d,apk,z.read('AndroidManifest.xml'),debug_dex=(d/'classes.dex').read_bytes())
assert v.verify(apk)==v.verify(v.APK)
with zipfile.ZipFile(apk) as a,zipfile.ZipFile(v.APK)as b:
    extra={n for n in a.namelist() if not n.startswith('META-INF/') and (n not in b.namelist() or a.read(n)!=b.read(n))}
    assert extra=={'AndroidManifest.xml','classes2.dex'} and a.testzip() is None
print(v.sha(apk),apk.stat().st_size)