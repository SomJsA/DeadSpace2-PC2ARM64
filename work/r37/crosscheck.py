import cv2
import numpy as np
def compare(p):
    ref=cv2.imread(str(DEVICE/'s100f60'/'tail.png'),cv2.IMREAD_GRAYSCALE)
    current=cv2.imread(str(p/'tail.png'),cv2.IMREAD_GRAYSCALE)
    matches={}
    for tag,x,y,w,h in [('arm',693,390,272,300),('terminal',1000,371,436,346),('wall',1475,312,310,300)]:
        m=cv2.matchTemplate(current[y-44:y+h+44,x-44:x+w+44],ref[y:y+h,x:x+w],cv2.TM_CCOEFF_NORMED)
        i,j=np.unravel_index(m.argmax(),m.shape)
        matches[tag]=dict(ncc=round(float(m.max()),4),dx=int(j-44),dy=int(i-44))
    return matches

from audit import *
def validate(items,complete):
    """Cross-check observations with the raw snapshots and the independent on-device report."""
    validated={}
    out={}
    if (DEVICE/'matrix.csv').is_file():
        validated={v['case']:v for v in csv.DictReader(rd(DEVICE/'matrix.csv').splitlines())}
    for row in items:
        k=row['case']
        d=DEVICE/k
        a=compare(d)
        for tag in ['terminal','wall']:
            require(a[tag]['ncc']>.82 and max(abs(a[tag][v]) for v in ['dx','dy'])<18,(k,tag,a[tag]))
        m=validated.get(k)
        if not m and (not complete or k=='s200f45b'):
            if k=='s200f45b':
                out[k]=a
            continue
        require(m and m["sf_periods_ns"]==row["periods_ns"] and abs(float(m['sf_fps'])-row['sf_fps'])<0.002,(k,'sf'))
        require(abs(float(m['gl_fps'])-row['gl_reported_fps'])<.08,(k,'gl'))
        require(abs(float(m['sf_P95_ms'])-row['p95_ms'])<.05,(k,'p95'))
        require(abs(float(m['PSS_MiB'])-row['pss_mib'])<.1 and abs(float(m['RSS_MiB'])-row['rss_mib'])<.1, (k,'memory'))
        require(abs(float(m['temp_start'])-row['before_c'])<.01 and abs(float(m['temp_end'])-row['after_c'])<.01,(k,'temp'))
        sf=list(csv.DictReader(rd(d/'sf-bounds.csv').splitlines()))
        require(len(sf)==row['polls'] and abs((int(sf[-1]['max_present_ns'])-int(sf[0]['max_present_ns']))/1e9-row['sf_seconds'])<.00001,(k,'time bounds'))
        out[k]=a
    print(f'{len(out)} cross-checks passed.')
    if complete:
        require(len(out)==len(CASES),'missing')
        (E/'scene-check.json').write_text(json.dumps(dict(reference='s100f60',comment='Same terminal and right-hand background. The idle character changes pose.',result=out),ensure_ascii=False,indent=2),encoding='utf-8')
        for l in rd(E/'inputs.sha256').splitlines():
            h,f=l.split('  ',1)
            require(digest(E/f)==h,f)
        print('Raw input hashes verified')
    return out

if __name__=='__main__':
    if '--partial' in sys.argv:
        r=[check_case(DEVICE/i)[0] for i in CASES if (DEVICE/i/'timeline.txt').is_file() and 'fully returned' in rd(DEVICE/i/'timeline.txt')]
        validate(r,False)
    else:
        validate(json.loads(rd(E/'verified.json'))['results'],True)
