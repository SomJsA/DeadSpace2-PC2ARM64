"""Unit test the two Android content selectors with their production Java sources."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
P=Path(__file__).resolve().parent
R=P.parents[1]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
src=R/'work/build/r44/final/src'
host=R/'evidence/r44/host'
jdk=Path(v.ENV['JAVA_HOME'])/'bin'
s=(src/'GameActivity.java').read_text(encoding='utf8')
assert 'final java.io.File data = source.getParentFile();' in s
assert 'SaveStorage.prepare(data)' in s
assert 'dataPath = source.getParentFile().getAbsolutePath();' in s
assert 'String data = dataPath;' in s and 'int result = nativeStart(data,' in s
with TemporaryDirectory(dir=P) as td:
    folder=Path(td)
    stub=folder/'Context.java'
    stub.write_text('package android.content; import java.io.File; public final class Context { private final File root; public Context(File r){root=r;} public File getExternalFilesDir(String type) {if(type!=null) throw new AssertionError();return root;} }',encoding='utf8')
    v.run(jdk/'javac.exe','--release','8','-Xlint:-options','-encoding','UTF-8','-d',folder,stub,src/'GameFiles.java',src/'ContentPacks.java',src/'SaveStorage.java',P/'SourcePathTest.java')
    out=v.run(jdk/'java.exe','-cp',folder,'io.github.ds2port.SourcePathTest',folder)
    assert out.count('PASS')==2
    print(out)
    (host/'source-check.txt').write_text(out.replace('\r\n','\n'),encoding='utf8')