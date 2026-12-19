"""Exercise the launcher's storage code against isolated copies from both platforms."""
from build48 import R,P,JAVA,OUT,BASE,PIN,storage,source,v,read
import subprocess,tempfile,json,hashlib,sys,re,zipfile
from pathlib import Path
def main():
    OUT.mkdir(exist_ok=True,parents=True)
    rows=json.loads((R/'evidence/r32-saves/cases.json').read_text(encoding='utf8'))
    cases=[R/'work/build/r32-saves/cases'/x['case']/x['filename'] for x in rows]
    assert len(rows)==24 and all(hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256'] for p,x in zip(cases,rows))
    cases.extend(R/'work/build'/base/'ds_slot_01.deadspace2saved' for base in
                 ('r44/phone-saves/final/generated','r41/phone-saves/device-original'))
    with tempfile.TemporaryDirectory(dir=OUT,prefix="test48-") as temp:
        src=Path(temp)
        storage(src)
        subprocess.run([JAVA/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-d',temp,*src.glob('*.java'),P/'tests/SaveTest.java'],check=True)
        args=[]
        if '--device-export' in sys.argv:
            sample=OUT/'phone-saves'/sys.argv[1]
            args.append('-Dds2.device='+str(sample))
        x=subprocess.run([JAVA/'java.exe','-Dfile.encoding=UTF-8','-Dstdout.encoding=UTF-8',*args,'-cp',temp,'io.github.ds2port.SaveTest',temp,*cases],
                         stdout=subprocess.PIPE)
        report=x.stdout.decode('utf8').replace('\r','')
        print(report,end='')
        x.check_returncode()
        if len(sys.argv)>1:
            label=sys.argv[1]
            assert re.fullmatch('t[1-9][0-9]*',label)
            build=OUT/label
            expected=src/'expected'
            source(expected)
            compiled=build/'src'
            assert {p.name for p in expected.glob('*.java')}=={p.name for p in compiled.glob('*.java')}
            assert all(p.read_bytes()==(compiled/p.name).read_bytes() for p in expected.glob('*.java'))
            meta=json.loads(read(build/'package.json'))
            before=json.loads(read(BASE/'package.json'))
            old=R/'deliverables'/before['apk']
            apk=build/meta['apk']
            assert v.sha(old)==PIN and v.sha(apk)==meta['sha256']
            assert v.verify(apk)==before['signer']==meta['signer']
            with zipfile.ZipFile(old) as a,zipfile.ZipFile(apk) as b:
                assert b.testzip() is None
                payload=lambda z:{s for s in z.namelist() if not s.startswith('META-INF/')}
                assert payload(a)==payload(b)
                assert {s for s in payload(a) if a.read(s)!=b.read(s)}=={'classes.dex','AndroidManifest.xml'}
                assert b.read('classes.dex')==(build/'dex/classes.dex').read_bytes()
            receipt='PASS launcher sources, manifest/DEX only, signing, archive '+meta['sha256']
            print(receipt)
            dst=R/'evidence/dev-048/host'
            dst.mkdir(parents=True,exist_ok=True)
            (dst/(label+'-host.txt')).write_text(report+receipt+'\n',encoding='utf8')
if __name__=='__main__':main()
