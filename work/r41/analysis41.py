from pathlib import Path
import re,struct,sys,pefile,capstone as c,json,collections
root=Path(__file__).resolve().parents[2];g=root/'generated/deadspace2';out=root/'work/build/r41/analysis'
p=pefile.PE(str(root/'inputs/game/deadspace2.exe'),fast_load=True)
def raw(a,n):return p.get_data(a-0x400000,n)
def u(a):return int.from_bytes(raw(a,4),'little')
def dump(a,n=80,filter='.',end=None):
 d=c.Cs(c.CS_ARCH_X86,c.CS_MODE_32)
 for i,ins in enumerate(d.disasm(raw(a,n*14),a)):
    line=('%x %s %s'%(ins.address,ins.mnemonic,ins.op_str)).strip()
    if end and ins.address>=end:break
    if re.search(filter,line):print(line)
    if i+1>=n:break
def index():
 out.mkdir(exist_ok=True,parents=True)
 db={}
 for i in [*range(346,380),*range(468,501),626]:
    f=g/('functions_%04d.c'%i)
    s=f.read_text()
    for m in re.finditer(r'void sub_(\w+)\(void\) \{(.*?)(?=\nvoid sub_|\Z)',s,re.S):
        a=m[1].lstrip('0').lower()
        rows=re.findall(r'/\* 0x0*([\dA-F]+): (.*?) \*/',m[2])
        db[a]=[i,[(b.lower(),c) for b,c in rows]]
 (out/'d.json').write_text(json.dumps(db,separators=(',',':')))
 print(len(db))
def search(expr,lo=0,hi=0x1ffffff,limit=100,skip=0):
 n=0
 for a,(i,lines) in db.items():
    if not(lo<=int(a,16)<hi):continue
    matches=[f'{b} {l}' for b,l in lines if re.search(expr,l)]
    if matches:
        if n>=skip:print(i,a,len(matches),*matches[:2])
        n+=1
        if n-skip>=limit:break
def show(a,f='.',i=0,j=None):
 if isinstance(a,int):a='%x'%a
 k,rows=db[a]
 print(k,a,len(rows))
 for b,s in rows[i:j]:
    if re.search(f,b+' '+s):print(b,s)
if __name__=='__main__' and 'index' in sys.argv:index()
elif (out/'d.json').exists():db=json.loads((out/'d.json').read_text())
