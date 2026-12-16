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
  const res=group==='resolution',combo=group==='options';
  tx(combo?'实机方案对照':res?'超采样倍率':'1080p 效果对照',pad,41,27,paper,700);
  tx(combo?'同一存档　·　显示窗口 2376 × 1080':res?'关闭后处理抗锯齿和锐化，输出 2376 × 1080':'内部渲染均为 2376 × 1080',res?213:290,40,18,sub);
  tx('DS2    /    PJE110    /    SLOT 02',W-pad-240,37,15,cyan,600);
  rect(pad,58,W-2*pad,1,'#294351');
  const labels=combo?['原设置　FXAA','SMAA 1×','1.5× ＋ SMAA ＋ 轻锐化','2× 超采样']:res?['1×　原生','1.25×','1.5×','2×']:['关闭抗锯齿','FXAA','SMAA 1×','FXAA ＋ 中锐化'];
  const desc=combo?['2376 × 1080','2376 × 1080','3564 × 1620','4752 × 2160']:res?keys.map(k=>data[k].render.join(' × ')):['不做额外边缘平滑','原有设置','三步边缘检测与混合','先平滑边缘，再增强细节'];
  const coords=[];
  keys.forEach((key,i)=>{
     const x=pad+i*(w+gap);
     rect(x,78,4,23,(res?key==='s200':key==='a')?cyan:'#426476');
     tx(labels[i],x+15,99,23,(res?key==='s200':key==='a')?cyan:paper,700);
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