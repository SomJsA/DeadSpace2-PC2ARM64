"""Index the verified release without changing previous release records."""
from release import *
from audit import LABELS,folder
def finish():
    a=check()
    p=ROOT/'deliverables'
    doc=p/'README-R36.md'
    title='[安卓 R36 · SMAA、超采样与锐化](README-R36.md) · [实机原图滑动对照](../evidence/r36/index.html)'
    info=p/'README.md'
    txt=info.read_bytes()
    nl=b'\r\n' if b'\r\n' in txt else b'\n'
    assert doc.is_file() and (EV/'index.html').is_file()
    for f in [doc,EV/'RESULT.md']:
        for link in re.findall(r'\]\(([^)]+)\)',f.read_text('utf8')):
            assert (f.parent/link).is_file(),link
    if b'(README-R36.md)' not in txt:
        head,body=txt.split(nl,1)
        info.write_bytes(head+nl+nl+title.encode('utf8')+nl+body)
    checksum=p/'SHA256SUMS.txt'
    txt=checksum.read_bytes()
    nl=b'\r\n' if b'\r\n' in txt else b'\n'
    line=a['sha256']+'  '+a['apk']
    if a['apk'].encode() not in txt:
        checksum.write_bytes(txt+(b'' if txt.endswith(b'\n') else nl)+line.encode('ascii')+nl)
    assert checksum.read_text('utf8').splitlines().count(line)==1
    print('Indexed',a['apk'])
if __name__=='__main__':finish()
