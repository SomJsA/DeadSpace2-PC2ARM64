"""Offline profile round-trip checks using the packaged source and a local org.json jar."""
from pathlib import Path
import hashlib, os, sys, tempfile
P = Path(__file__).resolve().parents[1]
R = P.parents[2]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v

label = sys.argv[1]
assert label.isalnum()
version='dev-049' if '--dev-049' in sys.argv else 'dev-047'
base = R/'work/build'/version/label/'src'
out = R/'evidence'/version/'host'
out.mkdir(parents=True, exist_ok=True)
java = Path(v.ENV['JAVA_HOME'])/'bin'
jar = Path(sys.argv[2]) if len(sys.argv)>2 and not sys.argv[2].startswith('--') else next((Path.home()/'.gradle/caches/modules-2/files-2.1/org.json/json/20160810').glob('*/json-20160810.jar'))
assert hashlib.sha1(jar.read_bytes()).hexdigest() == 'aca5eb39e2a12fddd6c472b240afe9ebea3a6733'
stubs = {
    'Log.java': 'package android.util; public class Log { public static void w(String k,String m){} }',
    'Context.java': '''package android.content;
public abstract class Context {
    public static final int MODE_PRIVATE=0;
    public abstract SharedPreferences getSharedPreferences(String key, int mode);
    public abstract Assets getAssets();
    public interface Assets { java.io.InputStream open(String p) throws java.io.IOException; }
}''',
    'SharedPreferences.java': '''package android.content;
public interface SharedPreferences {
    java.util.Map<String,?> getAll();
    Editor edit();
    interface Editor {
        Editor putFloat(String k,float value);
        Editor putString(String k,String value);
        boolean commit();
    }
}'''
}
with tempfile.TemporaryDirectory(dir=out) as d:
    d=Path(d)
    files=[P/'tests/ProfileTest.java']
    for name,code in stubs.items():
        (d/name).write_text(code,encoding='utf8')
        files.append(d/name)
    for name in ('SomProfiles.java','SomLayout.java'):
        assert (P/name).read_bytes()==(base/name).read_bytes()
        files.append(base/name)
    v.run(java/'javac.exe','--release','8','-encoding','UTF-8','-cp',jar,'-d',d,*files)
    result=v.run(java/'java.exe','-cp',str(d)+os.pathsep+str(jar),'io.github.ds2port.ProfileTest',P)
    (out/(label+'-profiles.txt')).write_text(result,encoding='utf8')
    print(result)
