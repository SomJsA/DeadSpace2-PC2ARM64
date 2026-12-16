async ({group,keys,mini})=>{
  const w=310,h=178,gap=14,pad=28,W=2*pad+4*w+gap*3;
  const rows=[[664,397,'01     肩甲轮廓'],[437,360,'02     背部灯带'],[991,362,'03     存档终端'],[184,857,'04     地板斜线']];
  const list=mini?rows.slice(0,1):rows;
  const step=h+45,first=mini?132:183,H=first+step*list.length+(mini?0:13);
  const photos=keys.map(k=>window.sheetImages[k]);
  const c=document.createElement('canvas');c.width=W;c.height=H;
  const ctx=c.getContext('2d',{alpha:false});
  const cyan='#75eadc',sub='#a2bbc5',paper='#f0f7f8';
  function rect(x,y,w,h,col){ctx.fillStyle=col;ctx.fillRect(x,y,w,h)}
  function tx(value,x,y,size,color=paper,bold=500){ctx.font=bold+' '+size+'px "Microsoft YaHei", sans-serif';ctx.fillStyle=color;ctx.fillText(value,x,y)}
  rect(0,0,W,H,'#08151d');
  const res=group==='resolution';
  tx(res?'分辨率对照':'1080p 效果对照',pad,41,27,paper,700);
  tx(res?'FXAA 开　·　两项模糊开　·　景深开':'每次只改变标明的设置，其余与第一列相同',res?213:290,40,18,sub);
  tx('DS2    /    PJE110    /    SLOT 02',W-pad-240,37,15,cyan,600);
  rect(pad,58,W-2*pad,1,'#294351');
  const labels=res?['540p','720p','900p','1080p']:['原设置','关两项模糊','关 FXAA','关景深'];
  const desc=res?keys.map(k=>data[k].render.join(' × ')):['FXAA、两项模糊、景深均开','画面模糊、角色动态模糊关','两项模糊与景深保持开','FXAA 与两项模糊保持开'];
  const coords=[];
  keys.forEach((key,i)=>{
     const x=pad+i*(w+gap);
     rect(x,78,4,23,key==='a'?cyan:'#426476');
     tx(labels[i],x+15,99,23,key==='a'?cyan:paper,700);
     if(!mini)tx(desc[i],x+15,128,16,sub);
  });
  list.forEach(([sx,sy,title],j)=>{
    let y=first+j*step;
    if(!mini)tx(title,pad,y-11,16,cyan,600);
    keys.forEach((k,i)=>{
       let x=pad+i*(w+gap);
       ctx.drawImage(photos[i],sx,sy,w,h,x,y,w,h);
       coords.push([k,sx,sy,w,h,x,y]);
    });
  });
  tx(mini?'肩甲局部    /    同一存档静置取样    ·    待机动作略有差异':'PJE110    /    2376 × 1080    /    30 FPS    ·    同一存档静置取样，待机动作及光效略有差异。',pad,H-16,15,sub);
  tx('原图裁切    1 ∶ 1',W-161,H-16,16,cyan,600);
  return {png:c.toDataURL('image/png').split(',')[1],coords};
}