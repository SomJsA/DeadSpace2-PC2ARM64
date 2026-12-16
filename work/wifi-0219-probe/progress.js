// Isolated replacement for req/go in the existing page. Uses only the original endpoint.
function bytes(n){return n>=1048576?(n/1048576).toFixed(1)+' MiB':Math.ceil(n/1024)+' KiB'}
function duration(s){if(!isFinite(s)||s<=0)return '估算中';return Math.floor(s/60)+'分'+Math.ceil(s%60)+'秒'}
let prog;
function draw(){
  const p=prog;if(!p)return;
  const now=performance.now(), wait=(now-p.change)/1000;
  const sent=p.confirmed+p.current, speed=sent*1000/Math.max(1,now-p.start);
  const status=p.current===p.file.size?'已发送，等手机确认':wait>=10?'已 '+Math.floor(wait)+' 秒没有发送进展，请检查连接':'正在发送';
  l.textContent=status+'  '+(p.index+1)+'/'+p.count+'  '+p.path+'\n本文件 '+bytes(p.current)+' / '+bytes(p.file.size)+
    '\n总计发送 '+(100*sent/p.bytes).toFixed(1)+'%   '+bytes(sent)+' / '+bytes(p.bytes)+
    '\n平均 '+bytes(speed)+'/s  预计剩余 '+duration((p.bytes-sent)/speed)+'\n手机已确认 '+p.index+' 个文件';
}
function put(f,p){
  return new Promise((resolve,reject)=>{
    const req=new XMLHttpRequest();
    req.open('PUT','upload?path='+encodeURIComponent(p.path));
    req.upload.onprogress=e=>{if(e.loaded!==p.current)p.change=performance.now();p.current=e.loaded;draw()};
    req.onload=()=>req.status===200?resolve():reject(Error(req.responseText||'HTTP '+req.status));
    req.onerror=()=>reject(Error('连接中断'));
    req.onabort=()=>reject(Error('已取消'));
    req.send(f)
  })
}
async function ctrl(action){
  const res=await fetch(action,{method:'POST'}); const s=await res.text(); if(!res.ok)throw Error(s);return s;
}
async function go(){
  if(b.disabled)return;
  const files=[...f.files].filter(x=>allowed.test(name(x)));
  if(!files.length){l.textContent='所选文件夹没有可导入的数据';return}
  const sum=files.reduce((s,x)=>s+x.size,0);
  if(sum>14*1024**3){l.textContent='超过当前版本单次 14 GiB 限制';return}
  b.disabled=true;f.disabled=true;let timer;
  try{
    l.textContent='连接手机，准备上传';await ctrl('begin');const start=performance.now();
    let confirmed=0;
    timer=setInterval(draw,500);
    for(const [index,file] of files.entries()){
      prog={file,path:name(file),current:0,confirmed,change:performance.now(),start,index,count:files.length,bytes:sum};
      draw(); await put(file,prog);confirmed+=file.size
    }
    prog=null; l.textContent='文件已收到，正在校验';
    const ok=await ctrl('commit');l.textContent='导入完成，回到手机停止 Wi-Fi 导入。\n'+ok
  }catch(e){
    const path=prog?prog.path+' · ':'';
    prog=null;l.textContent='导入中断 '+path+e.message;
    try{await ctrl('abort')}catch(_){}
  }finally{clearInterval(timer);prog=null;f.disabled=false;b.disabled=false}
}