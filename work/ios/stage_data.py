"""Local-only, one-pass merged Files folder. No executables and no saves."""
from pathlib import Path
import hashlib, os, shutil
ROOT=Path(__file__).resolve().parents[2]
base=ROOT/'inputs/game'
extra=ROOT/'work/build/DS2-phone/Addons'
parent=ROOT/'work/build/DS2-iOS'
final=parent/'game'
temp=parent/'game.partial'
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as file:
        for chunk in iter(lambda:file.read(4194304),b''): h.update(chunk)
    return h.hexdigest()
def plan():
    files=[base/('DS2DAT%d.DAT'%i) for i in (1,6,7,8,9)]
    files += [extra/f for f in ('DS2DAT0.DAT','DS2DAT2.DAT','DS2DAT3.DAT','MarkerPatch.ini')]
    for f in files: yield f,Path(f.name)
    movies=sorted((base/'movies/en').glob('*.vp6'))
    assert len(movies)==63
    for f in movies: yield f,Path('movies/en')/f.name
def main():
    assert not final.exists() and not temp.exists()
    files=list(plan())
    assert len(files)==len(set(dst for _,dst in files))==72
    n=sum(f.stat().st_size for f,_ in files)
    assert shutil.disk_usage(ROOT).free>n+(2<<30)
    temp.mkdir(parents=True)
    sums=[]
    for f,name in files:
        path=temp/name
        path.parent.mkdir(parents=True,exist_ok=True)
        h=hashlib.sha256()
        with f.open('rb') as src,path.open('xb') as dst:
            for chunk in iter(lambda:src.read(4<<20),b''):
                dst.write(chunk); h.update(chunk)
        assert sha(path)==h.hexdigest()
        sums.append(h.hexdigest()+'  '+name.as_posix())
        if name.suffix.lower()=='.dat': print(name,path.stat().st_size,flush=True)
    (parent/'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='utf-8',newline='\n')
    temp.rename(final)
    print('Verified',len(files),'files',n,'bytes',final)
if __name__=='__main__': main()
