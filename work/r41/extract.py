from pathlib import Path
import re,hashlib,struct,json
ROOT=Path(__file__).resolve().parents[2]
M=Path('E:/DS2-Severed-Patch/REPO/MarkerPatch/src/Shaders')
O=ROOT/'work/build/r36/mojo'
def parts(file):
    src=(M/file).read_text('utf8')
    return {name:bytes(int(n,16) for n in re.findall(r'0x([a-fA-F0-9]{2})',vals)) for name,vals in re.findall(r'g_SMAA(\w+)\[\]\s*=\s*\{(.*?)\};',src,re.S)}
if __name__=='__main__':
    O.mkdir(parents=True,exist_ok=True)
    parts0=parts('SMAAShaders.hpp')
    assert len(parts0)==6
    for name,v in parts0.items():
        assert v[-4:]==b'\xff\xff\0\0'
        (O/(name+'.bin')).write_bytes(v)
    print({n:len(x) for n,x in parts('SMAATextures.hpp').items()})
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in M.glob('SMAA*.hpp')}
    (O/'inputs.json').write_text(json.dumps(hashes,indent=2))
