from test_local import *
import test_local as h
from statistics import median,mean
def bench(pg,file,mode):
    pg.locator('#f').set_input_files(str(file))
    out=pg.evaluate(r"""async variant=>{
        const checks=[],calls=[],trace=[];
        let original=XMLHttpRequest.prototype.send;
        let take=performance.now(),base=0;
        let file=files[0].data;
        XMLHttpRequest.prototype.send=function(buf){
            const ix=calls.length,t0=performance.now();
            if(ix===0)base=t0;
            this.addEventListener('load',()=>{calls.push(performance.now()-t0);if(ix===11)stopped=true});
            original.call(this,variant==='blob'?file.slice(ix*B,(ix+1)*B):buf)
        };
        const fread=read;
        read=async x=>{const s=performance.now();const bytes=new Uint8Array(await x.data.slice(x.off,x.off+x.size).arrayBuffer());const m=performance.now(),sum=crc(bytes);checks.push([m-s,performance.now()-m]);return {buf:bytes.buffer,sum}};
        let t0=performance.now();
        const text=await manifest(),id=(await post('plan',text)).trim();
        let prep=performance.now()-t0,cur=await read(pieces[0]);
        for(let i=0;i<12;i++){
          let sent=put(i,id,cur);
          const next=i<11?read(pieces[i+1]):null;
          await sent;
          if(next)cur=await next;
        }
        return {prep,elapsed:performance.now()-base,calls,checks}
    }""",mode)
    calls=out['calls'];checks=out['checks']
    return dict(mode=mode,prep=round(out['prep'],1),read=round(mean(a for a,b in checks),1),crc=round(mean(b for a,b in checks),1),block=round(median(calls),1),mibs=round(96000/out['elapsed'],2),n=len(calls))
with tempfile.TemporaryDirectory(dir=P) as temp, sync_playwright() as pw:
    d=Path(temp);h.d=d;compile(d)
    src=d/'files';files=input_data(src)
    with (src/'DS2DAT0.DAT').open('wb') as f:f.truncate(96*1048576)
    br=pw.chromium.launch(channel="msedge",headless=True,args=['--disable-background-networking'])
    results=[]
    for i,key in enumerate(('buffer','blob','blob','buffer')):
        with serve(d/str(i)) as (_,url):
            pg=br.new_page()
            pg.goto(url);val=bench(pg,src,key);print(val,flush=True);results.append(val)
            pg.close()
    br.close()
    (ev/('transport-'+sys.argv[1]+'.json')).write_text(json.dumps(results,indent=2))
