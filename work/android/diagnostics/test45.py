import hashlib, subprocess, sys, tempfile
from pathlib import Path
P=Path(__file__).resolve().parent
R=P.parents[2]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
ev=R/'evidence/dev-045/host'
ev.mkdir(parents=True,exist_ok=True)
java=Path(v.ENV['JAVA_HOME'])/'bin'
with tempfile.TemporaryDirectory(dir=ev) as tmp:
    sources=[P/n for n in ['GameJournal.java','ReportChoices.java','TraceFrames.java','JournalTest.java']]
    v.run(java/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-d',tmp,*sources)
    sample=list((ev.parent/'device/export/first').glob('*.zip'))
    proof=v.run(java/'java.exe','-cp',tmp,'io.github.ds2port.JournalTest',tmp,*sample[:1])
    print(proof.strip())
    (ev/'tests-b1.txt').write_text(proof+'\n'.join(f'{v.sha(f)}  {f.name}' for f in sources)+'\n',encoding='utf8')
