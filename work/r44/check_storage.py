from pathlib import Path
import os,sys,tempfile,subprocess as sp,json,hashlib
P=Path(__file__).resolve().parent
R=P.parents[1]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
E=R/'evidence/r44/host'
E.mkdir(parents=True,exist_ok=True)
jdk=Path(v.ENV['JAVA_HOME'])/'bin'
with tempfile.TemporaryDirectory(dir=P) as base:
    d=Path(base)
    v.run(jdk/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-d',d,P/'SaveStorage.java',P/'SaveStorageTest.java')
    stock=R/'work/build/r43/w4/src/GameActivity.java'
    native=(R/'work/build/r41/n6/native/files.c').read_text('utf8')
    assert '"%s/Documents", data' in native and 'AppData/Local/EA Games/Dead Space 2' in native
    assert 'Documents/EA Games/Dead Space 2' not in native and 'EA Games' not in stock.read_text('utf8')
    result=v.run(jdk/'java.exe','-cp',d,'io.github.ds2port.SaveStorageTest',d)
    assert result.count('PASS')==3
    print(result,end='')
    (E/'storage-check.txt').write_text(result+'SaveStorage.java sha256 '+v.sha(P/'SaveStorage.java')+'\n',encoding='utf8')