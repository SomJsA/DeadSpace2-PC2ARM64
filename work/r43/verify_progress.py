"""Confirm that rapid consecutive successful PUTs publish the exact journal offset."""
from test_local import *
import test_local as h
with tempfile.TemporaryDirectory(dir=P) as temp:
    d=Path(temp); h.d=d; compile(d)
    data=input_data(d/'case'); raw=data['DS2DAT0.DAT']; full=sum(map(len,data.values()))
    plan='\n'.join('%s\t%d\t1\t0'%(k,len(v))for k,v in data.items()).encode()
    product=d/'product'; out=[]
    with serve(product) as (_,url):
        sid=req(url,'plan',plan).strip()
        for n in range(4):
            piece=raw[n*B:(n+1)*B]
            assert chunk(url,sid,n,piece)==str(n+1)
            journal=(product/'.ds2-wifi-base-v1/checks').read_bytes()
            assert len(journal)==(n+1)*4
            given=req(url,'status'); done=min(len(raw),(n+1)*B)
            assert given.startswith('已校验 1/71') and f'总计 {done*100/full:.1f}%  {done/1e6:.1f} / {full/1e6:.1f} MB' in given,given[:180]
            out.append('PASS %d journal bytes at %d. '%(len(journal),done)+given.splitlines()[1].split(' MB')[0]+' MB')
    print('\n'.join(out))
    (ev/('progress-'+sys.argv[1]+'.txt')).write_text('\n'.join(out)+'\n',encoding='utf-8')