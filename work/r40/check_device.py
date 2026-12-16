"""Recheck device selection against observed state as of each screenshot.
Pass the two paths underneath evidence/r40/device and the package name(s), e.g.
  python -B check_device.py t1/bench t1/shop t1
This script is local and does not connect to ADB.
"""
from pathlib import Path
from hashlib import sha256
import sys,json,re,struct
home=Path(__file__).resolve().parents[2]
ev=home/'evidence/r40'
device=ev/'device'
def read(f):return f.read_text('utf-8',errors='replace')
def digest(f):return sha256(f.read_bytes()).hexdigest()
def state(folder,name):
    fields=[line for line in read(folder/(name+'.probe')).splitlines() if line.startswith('[facility] ')]
    assert fields,(folder,name)
    return {k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',fields[-1])}
def verify(path,trial,kind):
    folder=(device/path).resolve()
    assert folder.is_relative_to(device) and Path(trial).name==trial
    meta=json.loads(read(home/'work/build/r40'/trial/'package.json'))
    timeline=read(folder/'timeline.txt')
    assert 'fully returned' in timeline and meta['sha256'] in timeline
    obs=read(folder/'worker.txt')
    hud=read(folder/'logcat.txt')
    panel=2 if kind=='bench' else 3
    result=dict(folder=path,trial_sha256=meta['sha256'],isolated_slot_sha256=json.loads(read(folder/'slot.json'))[-1],shots={})
    def check(name,page,tab,focus=None,pair=None,tap=None):
        snap=state(folder,name)
        actual=(snap['panel'],snap['state'],snap['list'],snap['valid'])
        assert actual==(panel,page,tab,1),(path,name,actual)
        if pair:
            assert (snap['cols'],snap['rows'])==(6,3)
            assert (snap['topOrSize']+snap['focus'],snap['colOrNodes'])==pair,(name,pair,snap)
            if tab==0:assert snap['extent']==16
        if focus is not None:
            assert (snap['focus'],snap['colOrNodes'])==(focus,18),(name,snap)
        if tap:
            x,y,target=tap
            assert 'tap %d %d'%(x,y) in obs,(name,x,y)
            expr=rf'facility tap panel={panel} state={page} from=\d+ target={target}\b'
            assert re.search(expr,hud),(name,target)
        f=folder/(name+'.png')
        assert struct.unpack('>II',f.read_bytes()[16:24])==(2376,1080)
        result['shots'][name]=dict(sha256=digest(f),state=snap,input=tap)
    if kind=='bench':
        check('list',4,1)
        check('rig',4,4,tap=(1260,500,5))
        check('tree',11,4,1)
        check('air',11,4,16,tap=(1095,366,16))
        check('life',11,4,5,tap=(1581,572,5))
    else:
        check('list',8,0,pair=(0,0))
        check('item11',8,0,pair=(1,4),tap=(1552,441,11))
        check('item13',8,0,pair=(2,0),tap=(1072,544,13))
        check('blank',8,0,pair=(2,0),tap=(1680,553,0))
        check('page',8,1,pair=(0,0))
        check('cell4',8,1,pair=(0,3),tap=(1440,326,4))
    print('PASS',path,len(result['shots']),'frames plus input targets and app hash')
    return result
if __name__=='__main__':
    assert 4<=len(sys.argv)<=5
    report={key:verify(sys.argv[idx],sys.argv[idx+2] if len(sys.argv)==5 else sys.argv[3],key)
            for idx,key in ((1,'bench'),(2,'shop'))}
    (ev/'touches.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
