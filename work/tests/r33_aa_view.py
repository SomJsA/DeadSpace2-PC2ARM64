"""Build an offline same-frame antialiasing comparison using only captured pixels and local logs."""
from pathlib import Path
import base64,json,html,re
from r33_native_review import R,D,A,check,aa
def metric(n):
    return json.loads((A/n).read_text(encoding='utf8'))
def number(v):return f'{v:,}'
def render(note,links,review='',bench='',verified=False):
    m=metric('same-frame.json')
    p=metric('aa-fixed/candidate.json' if verified else 'candidate.json')
    profile='原生 FXAA 版' if verified else '原生版'
    s,n=metric('native.json')
    c=m['comparisons']
    rec=c['stock_repeat']
    keys=['color','copy','fxaa']
    assert m['checksums']['stock']==m['checksums']['copy'] and m['edge_reference']=='color'
    assert rec['changed']==0
    sources={k:'data:image/png;base64,'+base64.b64encode((A/(k+'.png')).read_bytes()).decode()for k in keys}
    def row(k,title):
        x=c[k]
        return f"<tr><th>{title}</th><td>{number(x['changed'])}</td><td>{number(x['delta_ge_3'])}</td><td>{x['edge_ge_3_pct']:.2f}%</td><td>{x['flat_ge_3_pct']:.2f}%</td><td>{x['maximum']}</td></tr>"
    table=''.join(row(k,t)for k,t in [('color_fxaa','FXAA 和输入'),('color_stock','原版和输入'),('copy_stock','原版和普通采样'),('stock_repeat','原版重复绘制')])
    captions=''.join(f'<a href="device/aa/{x}">{title}</a>' for x,title in links)
    main=f"""
      <div class="bar"><small>DS2　/　ANDROID　　 R33 NATIVE</small><a href="../../deliverables/{p['apk']}">下载{profile} APK</a></div>
      <h1>抗锯齿同帧对照</h1>
      <p class="deck">主线 02 号存档 · PJE110 · Adreno 740 · 2376 × 1080 · 帧 {m['frame']}</p>
      <p>{note}</p>
      <div class="buttons" role="group" aria-label="选择右侧处理方法">
      <button data-key="fxaa" aria-pressed="true">Marker FXAA</button><button data-key="stock" aria-pressed="false">原版边缘处理</button>
      <button data-key="copy" aria-pressed="false">普通采样</button>
      <label><input id="diff" type="checkbox"> 放大差异 × 4</label>
      <label><input id="zoom" type="checkbox"> 像素放大 2 倍</label></div>
      <div id="view"><div id="picture"><canvas width="640" height="360" aria-label="左侧为抗锯齿之前的原图，右侧为选择的抗锯齿方法"></canvas><div id="split"></div></div></div>
      <div class="range"><span>处理前</span><input aria-label="切换处理前后画面比例" id="pct" type="range" min="0" max="100" value="50"><span id="right">FXAA</span></div>
      <p class="small">拖动滑块比较同一个中心区域。勾选放大差异后，右侧显示各通道差值的绝对值乘以 4，黑色表示没有变化。放大时可横向滚动。建议观察蓝色图标的圆弧和左侧的斜纹。</p>
      <div class="stats"><div><b>{number(c['color_fxaa']['delta_ge_3'])}</b><span>FXAA 改变的像素</span></div><div><b>{c['color_fxaa']['edge_ge_3_pct']:.1f}%</b><span>强边缘变化率</span></div><div><b>{c['color_fxaa']['flat_ge_3_pct']:.2f}%</b><span>平坦区变化率</span></div></div>
      <p class="small">按单通道差值至少 3 统计。画面取自 AA1 的单帧强制绘制，左侧是该阶段的输入纹理。此图用于区分算法效果，游戏菜单能否调用它由独立测试验证。</p>
      {review}
      <h2>同一个画面怎样变化</h2>
      <div class="wrap"><table><thead><tr><th>比较</th><th>有变化</th><th>差值 ≥ 3</th><th>强边缘变化率</th><th>平坦区变化率</th><th>最大差值</th></tr></thead><tbody>{table}</tbody></table></div>
      <p>每次读取中心 640 × 360，共 230,400 像素。同帧、同纹理、同视角，依次读取输入、原版输出、普通采样输出、Marker FXAA 输出和重复的原版输出。原版输出与仅做纹理读取的普通采样完全相同。除第一行、第一列外，普通采样与输入相邻 2 × 2 像素均值的每通道误差最多为 1，能看到整幅变软。这个局部不能代表所有场景。</p>
      <p>FXAA 对强边缘和低对比区域的影响不同。变化率表示像素改变的比例，不能用它给画质打分。</p>
      <p class="small">RGB 每通道 0 至 255，按三通道最大绝对差计算。以处理前原图每个像素和上下左右四个邻点的亮度范围分组，≥ 24 为强边缘（{number(m['edge_count'])} 个），≤ 3 为平坦区（{number(m['flat_count'])} 个）。各组变化率统计差值 ≥ 3 的比例，强边缘组和平坦组不含最外一圈。</p>
      <nav><a href="color.png">处理前</a><a href="stock.png">游戏原版</a><a href="fxaa.png">Marker FXAA</a><a href="copy.png">普通采样</a><a href="same-frame.json">同帧数据</a></nav>
      <h2>原版菜单复现</h2>
      <p>原生基线的「高」预设锁住自定义项目。切换到「定制」，再把抗锯齿从关改为开并应用。读入存档后连续 150 帧内边缘处理次数仍为 0，设置文件也没有写入。只有测试程序发起的第 {m['frame']} 帧执行了一次原版绘制。此步骤的开关截图来自修复前。</p>
      <nav>{captions}<a href="device/aa/RESULT.md">原版记录</a><a href="device/aa/ds2.log">绘制日志</a></nav>
      <h2>应用窗口逐像素匹配</h2>
      <p>系统报告物理面板 2780 × 1264，当前应用表面 2376 × 1080。原生版按启动时窗口尺寸创建游戏缓冲，最终拷贝源与目标均为 2376 × 1080，偏移 0,0。未改手机设置。更改屏幕分辨率后需要重新启动游戏，其他设备尚未实测。</p>
      <div class="wrap"><table><thead><tr><th>版本</th><th>内部画面</th><th>宿主上限</th><th>实测 FPS</th><th>渲染 CPU 时间</th></tr></thead><tbody>
      <tr><th>R33 智能</th><td>1584 × 720</td><td>{s['host_fps_limit']}</td><td>{s['fps']:.1f}</td><td>{s['render_cpu_ms']:.2f} ms</td></tr>
      <tr><th>R33 原生</th><td>2376 × 1080</td><td>{n['host_fps_limit']}</td><td>{n['fps']:.1f}</td><td>{n['render_cpu_ms']:.2f} ms</td></tr>
      {bench}</tbody></table></div>
      <p>同一机位不同轮次，宿主上限不同，基线保留游戏原有的约 30 帧计时。原生版绘制像素为智能版的 2.25 倍，静置时仍达到 30 FPS。未统计长时间能耗、战斗表现或 60 帧原生性能。</p>
      <nav><a href="device/main-02/tail.png">原尺寸截图</a><a href="native.json">性能数据</a><a href="device/main-02/ds2.log">原生日志</a><a href="candidate.json">基线校验</a><a href="../r32-near/index.html">上轮矩阵</a></nav>
      """
    css="""
    :root{font:16px/1.8 'Segoe UI','Microsoft YaHei UI',sans-serif;background:#f4f6f7;color:#132d39;font-variant-numeric:tabular-nums}
    *{box-sizing:border-box}main{max-width:980px;margin:auto;padding:30px 4vw 80px}h1,h2{line-height:1.25;letter-spacing:-.02em}
    h1{font-size:clamp(28px,4vw,44px);margin:32px 0 4px}h2{font-size:24px;margin:40px 0 12px}
    small{font-weight:700;letter-spacing:.13em;color:#245267}.bar,nav,.buttons,.range{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
    .bar{justify-content:space-between}a{color:#006b73;text-underline-offset:4px}.deck,.small{font-size:.91rem;color:#476270}.deck{margin:0 0 20px}
    .buttons{background:#102d38;color:#e7f8f5;padding:16px;border-radius:10px 10px 0 0;margin-top:28px;font-size:14px}
    button{border:1px solid #5b7884;color:inherit;background:none;border-radius:5px;padding:6px 14px;font:inherit;cursor:pointer}
    button[aria-pressed=true]{background:#baf2e4;color:#082b37}label,input{cursor:pointer;accent-color:#138483}
    #view{overflow:auto;background:#0b202a}#picture{position:relative;width:min(100%,640px);margin:auto}canvas{width:100%;display:block;image-rendering:pixelated}
    #split{position:absolute;top:0;bottom:0;left:50%;width:1px;background:rgba(245,255,254,.75)}
    .range{flex-wrap:nowrap;background:#102d38;padding:12px 18px;border-radius:0 0 10px 10px;color:#fff;font-size:.87rem}
    #pct{min-width:50px;flex:1}.wrap{overflow:auto}table{background:white;border-collapse:collapse;white-space:nowrap;min-width:100%;font-size:.93rem}
    th,td{text-align:right;padding:10px;border-bottom:1px solid #c9d9de}th:first-child{text-align:left}
    thead th{background:#153844;color:white;font-weight:600}tbody tr:hover{background:#e2f4f1}
    .stats{display:flex;flex-wrap:wrap;justify-content:space-between;gap:12px;margin:25px 0 14px}
    .stats div{flex:1;background:white;border-top:2px solid #0a726c;padding:12px;min-width:110px}
    .stats b,.stats span{display:block}.stats b{color:#06645f;font-size:1.7rem}.stats span{color:#495f6e;font-size:.88rem}
    nav a{font-size:14px}nav{margin:15px 0}.bar a{background:#11675e;color:#fff;text-decoration:none;padding:6px 14px;border-radius:5px}
    @media(max-width:620px){main{padding:16px 4px}button{padding:5px 10px}.bar{gap:3px}.buttons{padding:12px;font-size:13px}}
    """
    js="""
    const images=DATA;
    const el=id=>document.getElementById(id);
    const ctx=document.querySelector('canvas').getContext('2d',{willReadFrequently:true});
    let selected='fxaa',pixels={};
    const render=()=>{
        if(!pixels.color||!pixels[selected])return;
        let compare=+el('pct').value;
        let last=Math.round(compare*640/100);
        let out=ctx.createImageData(640,360),a=pixels.color,b=pixels[selected],diff=el('diff').checked;
        for(let i=0;i<out.data.length;i+=4) {
            const left=(i/4%640)<last;
            for(let k=i;k<i+3;k++)out.data[k]=left?a[k]:(diff?4*Math.abs(b[k]-a[k]):b[k]);
            out.data[i+3]=255;
        }
        ctx.putImageData(out,0,0);
        el('split').style.left=compare+'%';el('split').style.display=(last===0||last===640)?'none':'block';
        el('right').textContent=({stock:'原版',fxaa:'FXAA',copy:'普通采样'}[selected])+(diff?' 差异':'');
        el('picture').style.width=el('zoom').checked?'1280px':'min(100%,640px)';
    };
    document.querySelectorAll('button').forEach(btn=>btn.onclick=()=>{
        selected=btn.dataset.key;
        document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
        render();
    });
    document.querySelectorAll('input').forEach(i=>i.oninput=render);
    Promise.all(Object.entries(images).map(async ([k,url])=>{
        const img=new Image();img.src=url;await img.decode();
        ctx.drawImage(img,0,0);pixels[k]=ctx.getImageData(0,0,640,360).data;
    })).then(()=>{pixels.stock=pixels.copy;render();el('view').dataset.ready='1'});
    """.replace('DATA',json.dumps(sources))
    doc='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>R33 · 抗锯齿同帧验证</title><style>'+css+'</style><main>'+main+'</main><script>'+js+'</script></html>'
    (A/'index.html').write_text(doc,encoding='utf8')

def build():
    oldlinks=[('menu05.jpg','高预设'),('menu11.jpg','定制'),('menu14.jpg','切换前'),('menu15.jpg','切换后')]
    fixed=A/'aa-fixed'/'validation.json'
    if not fixed.is_file():
        render('在这次存档画面里，游戏原版的输出与普通纹理采样一致。Marker FXAA 改变了边缘像素，平坦区域基本保持原样。',oldlinks)
        return
    info=metric('aa-fixed/validation.json')
    assert info['verified']
    report=info['report']
    row=info['bench']
    render(info['lead'],oldlinks,report,row,True)
if __name__=='__main__':build()
