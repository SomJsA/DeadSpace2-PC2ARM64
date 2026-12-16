"""Publish documentation and verify the local links and APK for R39 after release39.py."""
from pathlib import Path
import hashlib,json,re
root=Path(__file__).resolve().parents[2]
dest=root/'deliverables'
ev=root/'evidence/r39'
a=json.loads((ev/'android.json').read_text('utf8'))
v=json.loads((ev/'verification.json').read_text('utf8'))
h=hashlib.sha256((dest/a['apk']).read_bytes()).hexdigest()
assert h==v['sha256']==a['sha256'] and a['code']==19
assert v['matching_signer'] and len(v['unchanged'])==9
def links(doc):
    for path in re.findall(r'\]\(([^)]+)\)',doc.read_text('utf8')):
        if path.startswith(('http:', 'https:','#')):continue
        q=(doc.parent/path.split('#')[0]).resolve()
        assert q.is_relative_to(root) and q.is_file(), (doc,q)
def put(f,data):
    if f.exists() and data==f.read_bytes():return
    f.write_bytes(data)
for f in (ev/'RESULT.md',dest/'README-R39.md',root/'work/r39/PROGRESS.md'):
    links(f)
f=dest/'SHA256SUMS.txt'
lines=f.read_bytes()
end=b'\r\n' if b'\r\n' in lines else b'\n'
new=(h+'  '+a['apk']).encode()
matches=[l for l in lines.splitlines() if l.endswith(a['apk'].encode())]
if matches:
    assert matches==[new]
else:
    put(f,lines+(b'' if lines.endswith(b'\n') else end)+new+end)
f=dest/'README.md'
d=f.read_bytes()
end=b'\r\n' if b'\r\n' in d else b'\n'
entry='[安卓 R39 · SomJs小巧思和按键位置编辑](README-R39.md) · [实机记录](../evidence/r39/RESULT.md)'.encode()
if entry not in d:
    assert b'README-R39.md' not in d
    title,rest=d.split(end,1)
    put(f,title+end+end+entry+end+rest)
assert f.read_bytes().count(entry)==1
assert (dest/'SHA256SUMS.txt').read_bytes().splitlines().count(new)==1
print('PASS R39 links, release index, APK SHA256',h)
