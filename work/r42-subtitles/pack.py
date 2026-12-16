"""Local-only comparison pack. Only rendered PNGs are included."""
from measure import *
import zipfile
def build():
    index=load(OUT/'observations.json')
    target=OUT/'DS2-Android-subtitles-R42.zip'
    bundles=[]
    for i,g in enumerate(index['groups'],1):
        path=OUT/(g['key']+'.png')
        thumb=OUT/(g['key']+'-preview.jpg')
        assert thumb.is_file() and thumb.stat().st_size<400000,(thumb,thumb.stat().st_size)
        assert struct.unpack('>II',path.read_bytes()[16:24])[0]==2472
        assert len(g['rows'])>=3
        bundles.append((path,f'{i:02d} '+g['title']+'.png'))
    for p in [OUT/'RESULT.md']:
        links=re.findall(r'\]\(([^)]+)\)',txt(p))
        for link in links:
            assert not link.startswith(('http','file:'))
            f=(p.parent/link).resolve()
            assert f.is_file() and f.is_relative_to(ROOT),f
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_STORED) as z:
        for p,name in bundles:z.write(p,name)
    with zipfile.ZipFile(target) as z:
        assert len(z.namelist())==len(bundles) and not z.testzip()
        for p,name in bundles:assert digest(p)==hashlib.sha256(z.read(name)).hexdigest()
    files=[p for p,_ in bundles]+[OUT/p for p in ['index.html','capture-proof.json','ink.json','RESULT.md','observations.json']]+[target]
    (OUT/'sha256.txt').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in files),'utf8')
    print('PASS',len(bundles),'sheets, report links, archive size',target.stat().st_size)
if __name__=='__main__':build()
