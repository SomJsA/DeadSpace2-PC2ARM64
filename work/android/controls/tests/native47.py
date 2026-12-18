"""Native menu checks on the actual generated header. Uses local GCC or Debian WSL."""
from pathlib import Path
import hashlib, json, os, re, subprocess, sys, tempfile

root = Path(__file__).resolve().parents[4]
label = sys.argv[1]
assert re.fullmatch('[a-z0-9]+',label)
src = root/'work/build/dev-047'/label/'native'
evidence = root/'evidence/dev-047/host'
evidence.mkdir(parents=True,exist_ok=True)
proof = json.loads((src/'proof.json').read_bytes())
snapshot = (src/'som.inc').read_bytes()
assert not proof['probe'] and hashlib.sha256(snapshot).hexdigest() == proof['snapshot']
test = (root/'work/r41/check_native.c').read_text(encoding='utf-8')
# The old fixture only allocated the first 0x30 bytes of each node.
test = test.replace('nodes+0x30*','nodes+0x70*')
marker = ' for(int i=1;i<=18;i++)for(int j=1;j<=18;j++){'
assert test.count(marker)==1
test = test.replace(marker, r'''
 MEM32(p)=0x1b294d0;
 MEM32(p+0x42c)=7;step(33);assert(s[37]==2&&s[38]==7);
 MEM8(nodes+0x34)=1;step(33);assert(s[37]==4);
 MEM32(p+0x42c)=0;step(33);assert(s[37]==3);
 MEM32(nodes+0x2c)=1;step(33);assert(s[37]==1);
 MEM32(p+0x42c)=7;MEM32(nodes+0x2c)=0;MEM8(nodes+0x34)=0;
 MEM32(nodes+0x70+0x2c)=1;
 MEM32(nodes+0x1c)=0x4001;step(33);assert(s[37]==2);
 for(unsigned side=0;side<4;side++){
    MEM32(nodes+12+4*side)=0x4001;step(33);assert(s[37]==4);
    MEM32(nodes+12+4*side)=0;
 }
 MEM32(p)=0;MEM8(nodes+0x34)=1;step(33);assert(s[37]==0);
 MEM32(p)=0x1b294d0;step(33);assert(s[37]==4);
 puts("PASS bench spent, connected, missing, unknown actor, four prerequisites vs direction links");
''' + marker)
marker=' assert(!som_font_enabled()'
assert test.count(marker)==1
test=test.replace(marker, r'''
 MEM32(a)=0x1b28100;MEM32(a+12)=3;
 MEM32(a+0x1c8)=0x17000;MEM32(0x17004)=5;MEM32(a+0x1ec)=25;
 MEM32(a+0x1b8)=MEM32(a+0x1bc)=MEM32(a+0x60)=0;
 MEM32(p+0xbd4)=0x28000;MEM32(p+0xbd8)=1;
 MEM32(0x28004)=0x30010;MEM32(0x30000)=0x1b4f1b8;
 step(200);assert(s[4]==1&&s[22]==3&&s[23]==3&&s[30]==1&&s[31]==25);
 MEM32(a+12)=8;step(33);assert(s[22]==8);
 MEM32(a+12)=9;step(33);assert(s[22]==9);
 MEM32(a+12)=3;MEM32(a+0x1bc)=4;step(33);assert(s[23]==1&&s[30]==5);
 MEM32(a+0x1bc)=0;MEM32(0x28004)=16;step(33);assert(s[23]==1);
 MEM32(0x28004)=0x30010;MEM32(0x30000)=0x1b4f908;step(33);assert(s[23]==5);
 MEM32(p+0xbd8)=999;step(33);assert(!s[23]);
 MEM32(p+0xbd8)=1;MEM32(p+0xbd4)=0x4fffc;step(33);assert(!s[23]);
 MEM32(a)=0x1b27568;step(200);assert(!s[4]&&!s[22]&&!s[23]);
 puts("PASS inventory state, empty and corrupt data, transient pages");
''' + marker)
with tempfile.TemporaryDirectory(dir=evidence) as tmp:
    d=Path(tmp)
    (d/'som.inc').write_bytes(snapshot)
    (d/'check.c').write_text(test,encoding='utf-8')
    prefix=['wsl.exe','-d','Debian','--exec'] if os.name=='nt' else []
    subprocess.run(prefix+['gcc','-std=gnu11','-pthread','-O1','-fno-strict-aliasing','-o','check','check.c','-lm'],cwd=d,check=True)
    result=subprocess.check_output(prefix+['./check'],cwd=d).decode('utf-8')
    (evidence/(label+'-native.txt')).write_text(result,encoding='utf-8')
    print(result)
