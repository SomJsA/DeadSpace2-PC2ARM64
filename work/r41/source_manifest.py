"""Offline source integrity manifest. Never imports files into git or stages user data."""
from pathlib import Path
from hashlib import sha256
import sys,json
here=Path(__file__).resolve().parent
root=here.parents[1]
dest=root/'evidence/r41/code-sha256.json'
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
def source_list():
    # Explicit source-only allowlist. Build intermediates, packages, saves, credentials
    # and artwork intentionally have no catches through work/build or deliverables.
    local=[p for p in here.iterdir() if p.suffix in ('.c','.java','.py','.inc','.h','.txt')]
    glue=[root/f for f in ('work/tools/ds2_variant.py','work/tools/build_r33.py','work/ios/prepare_host.py','work/ios/prepare_aot.py','work/android/AndroidManifest.xml.in')]
    glue.extend((root/'work/android/java/io/github/ds2port').glob('*.java'))
    for p in local+glue:
        assert p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root)
        yield p
def snapshot():
    return {f.relative_to(root).as_posix():digest(f) for f in sorted(source_list())}
src=snapshot()
if '--create' in sys.argv:
    if dest.exists(): raise SystemExit('Snapshot already exists, preserving '+str(dest))
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(src,indent=2,sort_keys=True)+'\n',encoding='utf8')
expected=json.loads(dest.read_text('utf8'))
diff=[f for f in set(src)|set(expected) if src.get(f)!=expected.get(f)]
if diff: raise SystemExit('Source mismatch: '+', '.join(sorted(diff)))
print('PASS R41 local input hashes',len(src),digest(dest))
