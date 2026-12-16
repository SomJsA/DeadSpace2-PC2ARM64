"""Re-check package identity, ABI and the launcher layout before indexing the signed build."""
from pathlib import Path
from settings import ROOT,EV,ASSETS,BUILD,items
import hashlib,zipfile,json,re
def sha(blob):
    return hashlib.sha256(blob).hexdigest()
def check():
    a=json.loads((EV/'android.json').read_bytes())
    old=json.loads((ROOT/'evidence/r34/android.json').read_bytes())
    t=json.loads((BUILD/'t1/package.json').read_bytes())
    assert a['code']==17 and a['version']=='0.2.15-internal' and a['signer']==t['signer']==old['signer']
    assert a['test_sha256']==t['sha256']=='a229d9ad941f15270dc43083fed3dae27fae0a0e7db710091d76f49b34a83ab5'
    assert [k for k in a['entries'] if a['entries'][k]!=t['entries'][k]]==['AndroidManifest.xml']
    d=ROOT/'deliverables'
    apk=d/a['apk']
    assert sha(apk.read_bytes())==a['sha256'] and a['bytes']==apk.stat().st_size
    with zipfile.ZipFile(apk) as z:
        assert not z.testzip() and len(set(z.namelist()))==len(z.namelist())
        for k,h in a['entries'].items():assert h==sha(z.read(k))
        cfg=json.loads(z.read('assets/ds2-settings.json'))
        assert cfg['items']==items and len(items)==31 and cfg['version']==36
        assert [x['id'] for x in items if x['quick']]==['mode','resolution','fps','fxaa']
        assert 'SMAA 1x' in z.read('assets/Notices.txt').decode()
        assert a['entries']['assets/MarkerPatch_Logo.png']==old['entries']['assets/MarkerPatch_Logo.png']
        code=z.read('lib/arm64-v8a/libds2.so')
        assert code[0:4]==b'\x7fELF' and code[4]==2 and int.from_bytes(code[18:20],'little')==183
        assert b'[r36] pipeline ready=' in code and b'smaaLinear' in code
        assert b'ds2.launcher.34' in z.read('classes.dex')
        for field in json.loads((ROOT/'work/r34/assets/ds2-settings.json').read_bytes())['items']:
            candidate=next(v for v in items if v['id']==field['id'])
            assert field['default']==candidate['default'] and set(field['values'])<=set(candidate['values'])
    print(a['version'],a['code'],a['sha256'],a['bytes'])
    return a
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Need verification enabled')
    check()
