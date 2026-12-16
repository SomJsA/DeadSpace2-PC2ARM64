"""Verify trial identity, observed focus and save isolation. UI proof still requires visual review."""
from pathlib import Path
from check_saves import read,get,sha,d,user_hash,root
import hashlib,json,zipfile,re,sys
build=root/'work/build/r41'
ev=d.parent
def receipt(label):
    td=build/label
    record=get(td/'package.json')
    apk=td/record['apk']
    assert sha(apk)==record['sha256']
    with zipfile.ZipFile(apk) as z:
        entries={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if not n.startswith("META-INF/")}
    assert record['sha256'] in read(d/label/'timeline.txt').lower()
    return dict(trial=label,sha256=record['sha256'],dex=entries["classes.dex"],native=entries["lib/arm64-v8a/libds2.so"])
def observed(path):
    assert 'returned after verified original restore' in read(path/'timeline.txt')
    original=read(path/'original-restored.txt').strip().split()
    assert original==['420288','1797417373','2371283',user_hash]
    rt=read(path/'return.txt')
    assert 'no-game-pid' in rt and 'Awake' in rt
    logfile=read(path/'logcat.txt')
    goals=[int(x) for x in re.findall(r'\[pick41\] panel=\d+ page=\d+ target=(\d+)',logfile)]
    moves=[(int(a),int(b)) for a,b in re.findall(r'point ack=1 goal=(\d+) elapsedMs=(\d+)',logfile)]
    confirms=[int(x) for x in re.findall(r'point ack=2 goal=(\d+)',logfile)]
    failed=re.findall(r'ack=-1 goal=(\d+)',logfile)
    return dict(run=str(path.relative_to(d)),guest_focus=goals,acknowledged_ms=moves,buy_request=confirms,timeout=failed,original=original)
def differences(a,b):
    def group(label):
        return {p.name:sha(p) for p in (build/label/'native').iterdir() if p.suffix in {'.h','.c','.inc','.o'}}
    left,right=group(a),group(b)
    assert len(left)>24 and left.keys()==right.keys()
    return [name for name in sorted(left) if left[name]!=right[name]]
def report(final=None):
    a=receipt('t4');b=receipt('t5')
    assert a['dex']==b['dex']
    store=observed(d/'t5/severed')
    assert store['guest_focus'][:4]==[11,23,29,31] and store['buy_request']==[31]
    assert store['timeout']==['4']
    value=dict(horizontal=a,store=b,store_actions=store)
    if final:
        assert re.fullmatch(r't[0-9]+',final)
        last=receipt(final)
        tests=list((d/final).glob('*/original-restored.txt'))
        assert tests
        check=observed(tests[-1].parent)
        assert not check['timeout'] and not check['buy_request']
        assert check['guest_focus']==[5,16,5]
        assert [x[0] for x in check['acknowledged_ms']]==[5,16,5]
        assert last['dex']==b['dex']
        diff=differences('n5','n'+final[1:])
        assert diff==['functions_0363.c','functions_0363.o'],diff
        value.update(bench=last,bench_actions=check,store_to_bench_native_changes=diff)
    return value
if __name__=='__main__':
    result=report(sys.argv[1] if len(sys.argv)>1 else None)
    print('PASS store',result['store_actions']['guest_focus'])
    if 'bench' in result:
        print('PASS bench',result['bench_actions']['acknowledged_ms'],result['store_to_bench_native_changes'])
        if '--write' in sys.argv:
            (ev/'field-checks.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
