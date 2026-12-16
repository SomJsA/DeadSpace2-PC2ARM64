"""Verify the original DS2 checksums, never repair or write a save."""
from pathlib import Path
from r32_saves import BUILD, REPORT, sha
import csv, importlib.util, json, struct

ref=Path(r'E:\DS2-Severed-Patch\verify\ds2_save.py')
assert sha(ref.read_bytes())=='dd88656df56b38ddc163ed0398c3dde20598bf9c7f1707e8e9c87435b48738ea'
spec=importlib.util.spec_from_file_location('ds2_reader',ref)
reader=importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)

def read_slot(item):
    src=BUILD/'cases'/item['case']/item['filename']
    blob=src.read_bytes()
    assert item['sha256']==sha(blob)
    assert struct.unpack_from('<4sII',blob,0x2028)==(b'NMSD',1,0x80c)
    assert struct.unpack_from('<4sIII',blob,0x2834)==(b'20CM',len(blob)-0x2834,368,409600)
    body,=struct.unpack_from('<I',blob,0x28bc)
    assert body<=409600
    # The field is eight bytes. Completed saves have a nonzero flag at 0x28a8.
    ck=blob[0x28a0:0x28a8].split(b'\0')[0].decode('ascii')
    assert ck.isprintable()
    expected=struct.unpack_from('<3I',blob,0x2844)+struct.unpack_from('<I',blob,0x2854)
    values=reader.recompute(blob)
    result=dict(case=item['case'],campaign=item['kind'],slot=item['slot'],description=item['title'],
                round=item['round'],play_time=item['played'],checkpoint=ck,payload_bytes=body)
    n=0
    for key,value in zip(['checksum0','checksum1','checksum2','save_data_hash'],expected):
        result[key+'_stored']=f'{value:08x}'
        result[key+'_calculated']=f'{values[key]:08x}'
        n+=int(values[key]==value)
    result['matches']=n
    return result

def main():
    entries=REPORT/'cases.json'
    assert sha(entries.read_bytes())=='a34891bc0e640219ff6979cde46d5490851d8d587dc0ca3fed0f4615c3211849'
    out=[read_slot(item) for item in json.loads(entries.read_text(encoding='utf8'))]
    with (REPORT/'integrity.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for r in out: print(r['case'],r['description'],r['checkpoint'],r['payload_bytes'],str(r['matches'])+'/4')
    print('Checksums',sum(r['matches'] for r in out),'/',len(out)*4)
    return int(any(r['matches']!=4 for r in out))
if __name__=='__main__':raise SystemExit(main())
