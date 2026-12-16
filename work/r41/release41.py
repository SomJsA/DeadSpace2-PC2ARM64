"""R41 Android release checks. Use with a tested trial directory and a matching native build.
python -B check_ui.py
python -B release41.py t6 n6 --build
python -B release41.py t6 n6
"""
from pathlib import Path
import hashlib, subprocess, sys, zipfile, json
import pack
root=pack.ROOT
out=pack.EV
trial=sys.argv[1];native=sys.argv[2]
assert Path(trial).name==trial and Path(native).name==native
v=pack.v
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def record(label):return json.loads((pack.BUILD/label/'package.json').read_text('utf8'))
def check(a,meta):
    assert a.stat().st_size==meta['bytes'] and sha(a)==meta['sha256']
    with zipfile.ZipFile(a) as z:
        assert z.testzip() is None
        so=z.read(v.SO);dex=z.read("classes.dex")
        for mark in (b'[facility] panel=',b'[pick41]',b'[focus41]',b'[near41]',b'[font41]',b'GameActivity_nativeFocus',b'[som] grid focus=',b'GameActivity_nativeSom',b'GameActivity_nativeWheel',b'[launch34]'):
            assert mark in so,mark
        for leak in (b'[r40p]',b'[r40node]',b'[r40tree]',b'[r39p]',b'[s39]',b'r33aa.go',b'r32bench.go',b'DS2_PROBE_'):
            assert leak not in so and leak not in dex,leak
        for cls in ('SomStation','SomDirect','SomGrid','SomPad','SomMeter','SomLayout','SomEditor','TouchPad','LauncherSettings'):
            assert ('Lio/github/ds2port/'+cls+';').encode() in dex
        assert b"focus edge=" in dex and b"point ack=" in dex and b"world tap token=" in dex and b"gesture=" in dex
        assert b"locator start mouse=" not in dex
        config=json.loads(z.read('assets/ds2-settings.json'))
        ft=next(f for f in config['items'] if f['id']=='fontScale')
        assert ft['marker'] and ft['section']=='声音与字幕' and ft['values']==[0,100,110,125,150,175] and ft['default']==100
        field=next(f for f in config['items'] if f['id']=='mode')
        assert field['default']==3 and field['values']==[3,0,1,2] and field['labels'][0]=='SomJs小巧思'
        assert set(z.namelist()).isdisjoint({'game','game.zip','deadspace2.exe','severed.marker'})
        assert not any(f.lower().endswith(('.dat','.sav','.deadspace2saved','.p12','.exe','.ini')) for f in z.namelist())
        assert sha(pack.BUILD/native/'native/libds2.so')==v.sha(so)
    src=pack.BUILD/native/'native'
    assert sha(src/'som.inc')==sha(root/'work/r41/som.inc')
    for part in (432,442):
        t=(src/f'functions_{part:04d}.c').read_text()
        assert t.count(' = som_font_apply(')==2 and t.count('!som_font_enabled()')==2
    return len(so)
start=record(trial)
check(pack.BUILD/trial/start['apk'],start)
if '--check-trial' in sys.argv:
    print('PASS trial',trial,native)
    sys.exit(0)
if '--build' in sys.argv:
    sys.argv=['pack','final','release',trial]
    pack.build('final',False,native)
finished=record('final')
a=root/'deliverables'/finished['apk']
size=check(a,finished)
assert finished['signer']==start['signer'] and finished['code']==21
srcs=pack.BUILD/'final'/'src'
for file in (root/'work/r41').glob('Som*.java'):
    assert sha(srcs/file.name)==sha(file)
assert finished['test_sha256']==start['sha256']
assert start['entries'].keys()==finished['entries'].keys()
same=[n for n in start['entries'] if n!='AndroidManifest.xml' and start['entries'][n]==finished['entries'][n]]
assert len(same)+1==len(start['entries'])
proc=subprocess.run([sys.executable,'-B','check_ui.py'],cwd=Path(__file__).parent,capture_output=True,check=True)
pick=subprocess.run([sys.executable,'-B','check_station.py'],cwd=Path(__file__).parent,capture_output=True,check=True)
proof=dict(compared=trial,native=native,apk=finished["apk"],sha256=sha(a),trial_sha=start['sha256'],
           unchanged=same,matching_signer=True,probe_markers_absent=True,lib_bytes=size,
           host_checks=(proc.stdout+pick.stdout).decode().splitlines(),source={f.name:sha(f) for f in srcs.glob('Som*.java')})
(out/'verification.json').write_text(json.dumps(proof,indent=2),encoding='utf8')
print('PASS release',finished["apk"],sha(a),len(same),proof['host_checks'])
