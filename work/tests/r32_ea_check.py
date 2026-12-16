"""Read-only comparison of the EA installation with the R32 test data."""
import csv, hashlib, concurrent.futures, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'evidence/r32-ea'
EA=Path(r'C:\Program Files\EA Games\Dead Space 2')
BASE=ROOT/'inputs/game'
ADD=ROOT/'work/build/DS2-phone/Addons'

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as src:
        for chunk in iter(lambda:src.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()

def files(d):
    dat=[f for f in d.glob('*') if re.fullmatch(r'(ds2dat[01236789]\.dat|markerpatch\.ini)',f.name,re.I)]
    return {p.relative_to(d).as_posix().lower():p for p in dat+list((d/'movies/en').glob('*.vp6'))}

def measure(d):
    m=files(d)
    return {k:(p.stat().st_size,digest(p)) for k,p in sorted(m.items())}

def check(a,b,name):
    rows=[]
    for k in sorted(set(a)|set(b)):
        x,y=a.get(k,('','')),b.get(k,('',''))
        rows.append([k,*x,*y,x==y])
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['path','EA_bytes','EA_SHA256','R32_bytes','R32_SHA256','match'])
        w.writerows(rows)
    print(name,len(rows),'matches',sum(r[5] for r in rows),'EA bytes',sum(v[0] for v in a.values()),'delta',[r[0] for r in rows if not r[5]][:8],flush=True)
    return all(r[5] for r in rows)
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        original,reference,patch=pool.map(measure,[EA,BASE,ADD])
    ok=check(original,reference,'base')
    known={f.lower():(int(n),sha) for f,n,sha in re.findall(r'^(\S+) (\d+) ([a-f0-9]{64})',(ROOT/'evidence/r32-host/data.txt').read_text(encoding='utf-8-sig'),re.M)}
    print('Addons consistent with R32 manifest',known==patch,'count',len(patch))
    patched=check({**original,**patch},{**reference,**known},'patched')
    if not (ok and patched and len(original)==69 and len(known)==4 and patch==known):raise SystemExit(1)
