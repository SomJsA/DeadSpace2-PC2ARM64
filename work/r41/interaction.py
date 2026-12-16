"""Collect local UI event times separately from screenshots and physical latency."""
from pathlib import Path
from datetime import datetime
import argparse,csv,re
root=Path(__file__).resolve().parents[2]
ev=root/'evidence/r41'
def lines(path):
    with path.open(encoding='utf8',errors='replace') as f:
        for row in f:
            m=re.match(r'\d\d-\d\d (\d\d:\d\d:\d\d\.\d+)\s+\d+\s+\d+\s+I (?:SomJs|DS2Port)\s*:\s+(.*)',row)
            if m:yield m.groups()
def old():
    path=root/'evidence/r40/device/t1/bench2/moves.txt'
    t0=None
    for time,body in lines(path):
        m=re.search(r'facility tap panel=2 state=(\d+) from=(\d+) target=(\d+)',body)
        if m:
            state,start,goal=m.groups()
            t0=datetime.strptime(time,'%H:%M:%S.%f')
            steps=0
        if body.startswith('facility from='):steps+=1
        if body=='facility stop focus='+str(goal if t0 else '') and t0:
            dt=datetime.strptime(time,'%H:%M:%S.%f')-t0
            yield ['r40/t1/bench2',time,'directions',state,start,goal,'stop',round(dt.total_seconds()*1000),steps]
            t0=None
def parse(p):
    src=p.parent.relative_to(ev/'device').as_posix()
    page=start=goal=''
    edges=0
    for stamp,b in lines(p):
        if b.startswith(('world tap token=','[near41]','[font41]','actor=','facility drag key=','[pick41]','[r41]','[focus41]','focus edge=')):
            yield [src,stamp,b,'','','','','','']
        if b.startswith('focus edge='):edges+=1
        a=re.match(r'point page=(\d+) from=(\d+) target=(\d+)',b)
        slide=re.match(r'scroll rows=(-?\d+) target=(\d+)',b)
        ack=re.match(r'point ack=(-?\d+) goal=(\d+) elapsedMs=(\d+)',b)
        if a:
            page,start,goal=a.groups()
        if slide:page,start,goal='scroll',*slide.groups()
        if ack:
            result,target,delay=ack.groups()
            yield [src,stamp,'focus' if target==goal else 'unpaired',page,start,target,result,delay,edges]
            edges=0
            page=start=goal=''
        if b.startswith('facility from='):
            yield [src,stamp,b,'','','','','',1]
parser=argparse.ArgumentParser()
parser.add_argument('trial',nargs='+')
parser.add_argument('--write',action='store_true')
args=parser.parse_args()
rows=list(old())
assert len(rows)==3
for trial in args.trial:
    assert re.fullmatch(r't\d+',trial)
    for path in sorted((ev/'device'/trial).rglob('logcat.txt')):
        rows.extend(parse(path))
if args.write:
    with (ev/'interaction.csv').open('w',newline='',encoding='utf-8-sig') as fp:
        w=csv.writer(fp)
        w.writerow(('source','device_time','event','page','from_or_rows','target','ack','ui_ms','navigation_edges'))
        w.writerows(rows)
print('UI log events',len(rows))
for row in rows:
    if row[2] in ('directions','focus','unpaired') or 'world tap' in row[2] or 'drag key=' in row[2]:
        print(*row)
