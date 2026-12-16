"""Regression check for mid-batch failures on loopback only."""
from test_local import *
import test_local as h
with tempfile.TemporaryDirectory(dir=P) as temp:
    d=Path(temp); h.d=d; compile(d)
    files=input_data(d/'src')
    raw=files['DS2DAT0.DAT']
    plan='\n'.join('%s\t%d\t1\t0'%(k,len(v))for k,v in files.items()).encode()
    app=d/'local'
    with serve(app) as (a,url):
        sid=req(url,'plan',plan).strip()
        c=[zlib.crc32(raw[off:off+B]) for off in range(0,len(raw),B)]
        path='chunk?sid='+sid+'&i=0&crc='
        req(url,path+','.join(map(str,[c[0],c[1]^1])),raw[:2*B],503)
        assert req(url,'plan',plan).splitlines()==[sid,str(c[0])]
    with serve(app) as (_,u):
        assert req(u,'plan',plan).splitlines()==[sid,str(c[0])]
        assert req(u,'chunk?sid='+sid+'&i=1&crc='+','.join(map(str,c[1:])),raw[B:])=='4'
        assert (app/'.ds2-wifi-base-v1/payload/DS2DAT0.DAT').read_bytes()==raw
status='PASS corrupt second CRC rejected in two-block batch. Only block 0 survived restart. Resumed at block 1, byte-for-byte equal.'
print(status)
(ev/('batch-'+sys.argv[1]+'.txt')).write_text(status+'\n',encoding='utf-8')