"""Build a read-only browser inspection sheet, from an explicit per-shot review."""
from regions import *
import csv
review=load(HERE/'review.json')
proof=load(OUT/'capture-proof.json')
research=load(OUT/'ink.json')
short={r['folder']:r['short'] for r in research['tests']}
def verify(k,s):
    path=DEVICE/k/('q%03d.png'%s)
    assert path.is_file(),path
    name=path.relative_to(OUT).as_posix()
    h=digest(path)
    assert any(x['png']==name and x['sha256']==h for run in proof['runs'] for x in run['frames']),name
    return name
def label(k):
    return '原版限制' if k==0 else f'随分辨率 {k/100:g}×'
groups=[]
for g in review['groups']:
    rows=[]
    for entry in g['items']:
        k,sec,information,status,warn=entry
        target='f'+str(k)
        num=int(str(k).replace('seq',''))
        path=verify(target,sec)
        glyph=short[target]['height']
        rows.append(dict(label=(('原版' if not num else (f'{num/100:g}×'))+f' · {sec} 秒') if g.get('timeline') else label(num),path=path,metrics=['约 '+str(glyph)+' px',information],outcome=status,warn=bool(warn),seconds=sec,scale=num))
    assert len(rows)==6 or g.get('timeline')
    groups.append(dict(timeline=bool(g.get('timeline')),title=g['title'],key=g['key'],height=g['height'],conclusion=g['conclusion'],foot=g.get('foot',review['foot']),help=g.get('help',review['help']),rows=rows))
summary=dict(note=review['note'],groups=groups)
(OUT/'observations.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n','utf-8')
print('Verified',len(groups),'groups,',sum(len(r['rows'])for r in groups),'capture references')
