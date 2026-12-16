"""Read-only inventory and per-case copies for the R32 Android load test."""
import argparse, csv, datetime as dt, hashlib, json, os, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT/'work/build/r32-saves'
REPORT = ROOT/'evidence/r32-saves'
OLD = Path('E:/DS2-Severed-Patch/saves-backup')
ACTIVE = Path.home()/'Documents/EA Games/Dead Space 2'
CUTOFF = dt.datetime(2026,6,1)
def sha(data):return hashlib.sha256(data).hexdigest()
def field(b,offset):
    raw = b[offset:offset+256:2].split(b'\0')[0]
    return raw.decode('utf8').replace(' ','')
def examine(src,kind):
    n = int(src.name[8:10])
    stat=src.stat()
    b=src.read_bytes()
    if len(b)!=420288 or b[:8]!=b'RGMH\x01\x00\x00\x00':raise ValueError(src.name+' bad layout')
    if field(b,40)!='DeadSpace2' or field(b,0x828)!=f'DeadSpace2:SG{n}':raise ValueError('slot identity')
    key=b[10328:10360].split(b'\0')[0].decode('ascii')
    if key!=('ds_2' if kind=='main' else 'pdlc1_ch01_mng') or b[10360:10424].split(b'\0')[0]!=key.encode()+b'.str':
        raise ValueError('campaign id '+src.name)
    title=field(b,0x1028)
    time=re.search(r'\d+:\d{2}:\d{2}',field(b,0x1828))[0]
    meta=field(b,0x2034)
    chapter,round_=map(int,re.search(r'章节(\d+)Rd(\d+)',meta).groups())
    if not (meta.startswith('SG'+str(n)+'(') and time in meta and
            (title.startswith('第'+str(chapter)+'章') if chapter else title.startswith('已通关游戏'))):
        raise ValueError('conflicting metadata')
    return dict(case=f'{kind}-{n:02d}',kind=kind,slot=n,filename=src.name,title=title,chapter=chapter,
                round=round_,played=time,world=key,mtime=int(stat.st_mtime),
                date=dt.datetime.fromtimestamp(stat.st_mtime).isoformat(timespec='seconds'),size=len(b),sha256=sha(b))
def prepare(check):
    with (ROOT/'work/build/r31-pre-june/pre-june.csv').open(encoding='utf-8-sig') as f:
        history={row['sha256']:row for row in csv.DictReader(f)}
    samples=[]
    for folder,kind in [(OLD,'main'),(ACTIVE,'dlc')]:
        for src in sorted(folder.glob('ds_slot_??.deadspace2saved')):
            if kind=='dlc' and not src.read_bytes()[10328:10360].startswith(b'pdlc1_'):continue
            case=examine(src,kind)
            if kind=='main':
                assert dt.datetime.fromisoformat(case['date'])<CUTOFF
                prev=history[case['sha256']]
                assert prev['play_time']==case['played'] and Path(prev['path'])==src
            out=BUILD/'cases'/case['case']/src.name
            if not check and not out.exists():
                out.parent.mkdir(parents=True,exist_ok=True)
                with src.open('rb') as s, out.open('xb') as d:shutil.copyfileobj(s,d)
                os.utime(out,(case['mtime'],case['mtime']))
            assert out.is_file() and not src.samefile(out)
            assert sha(out.read_bytes())==case['sha256']==sha(src.read_bytes())
            assert int(out.stat().st_mtime)==case['mtime']
            samples.append(case)
    assert [x['slot'] for x in samples if x['kind']=='main']==list(range(1,21))
    assert [x['slot'] for x in samples if x['kind']=='dlc']==[1,2,3,4]
    assert len({x['sha256'] for x in samples})==len(samples)
    target=REPORT/'cases.json'
    encoded=json.dumps(samples,ensure_ascii=False,indent=2)+'\n'
    if check or target.exists():
        assert encoded==target.read_text(encoding='utf8')
    else:
        REPORT.mkdir(parents=True,exist_ok=True)
        target.write_text(encoded,encoding='utf-8',newline='\n')
        with (REPORT/'cases.csv').open('w',encoding='utf-8-sig',newline='') as f:
            table=csv.DictWriter(f,fieldnames=list(samples[0]))
            table.writeheader()
            table.writerows(samples)
    print('PASS 20 prior main slots + 4 current Severed slots,',sum(s['size'] for s in samples),'bytes')
    for x in samples:
        print(x['case'],x['title'],x['played'],x['sha256'][:12])
    print('cases.json',sha(target.read_bytes()))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true',help='read only, compare all sources and copies to the pinned manifest')
    prepare(ap.parse_args().check)
