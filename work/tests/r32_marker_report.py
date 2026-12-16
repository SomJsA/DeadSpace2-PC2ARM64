"""Generate a self-contained engineering review from the R32 offline probes."""
from pathlib import Path
from html import escape as e
import csv, re, json
from collections import Counter
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'evidence/r32-marker'

def rows(name):
    with (OUT/name).open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))

stats=json.loads((OUT/'summary.json').read_text(encoding='utf8'))
sites=rows('aot-sites.csv')
shaders=rows('shader-translator.csv')
guards=rows('shader-check.csv')
swipes=rows('swipe.csv')
assert len(guards)==len(shaders)==5 and all(g['guard']=='True' for g in guards)
assert all(t['stock']==t['candidate']=='ok' and all(v=='True' for k,v in t.items() if k.startswith('same_')) for t in shaders)
assert len(swipes)==96 and all(t['next_poll_x']=='0' for t in swipes)
assert all(stats['logs'][k]==v for k,v in dict(runs=24,samples=247,max_fps=30.4,connects=24,wildcard=24).items())
assert stats['aot']['kinds']=={'函数入口':162,'函数内部':41,'指令参数':9,'静态数据':19,'初值为零':30}
data=[]
for line in Path(__file__).with_name('r32_marker_topics.tsv').read_text(encoding='utf8').splitlines():
    area,title,plan,tags,groups,why,test=line.split('\t')
    lookup=set(groups.split(','))
    scope=[s for s in sites if lookup.intersection(s['group'].split(' / '))]
    assert all(any(g in s['group'].split(' / ') for s in scope) or g=='—' for g in lookup)
    data.append((area,title,plan,tags.split(),why,test,scope))
assert len(data)==40
keys=[x for row in data for x in row[3]]
assert len(keys)==len(set(keys))==78
plans=['先验证','按现象做','安卓处理','暂缓']
areas=list(dict.fromkeys(row[0] for row in data))
totals=Counter(r[2] for r in data)
assert totals=={'先验证':9,'按现象做':13,'安卓处理':9,'暂缓':9}
with (OUT/'features.csv').open('w',newline='',encoding='utf-8-sig') as f:
    w=csv.writer(f)
    w.writerow(('功能组','领域','目标','建议','功能索引','依据与边界','验证方法','相关引擎符号'))
    for i,(a,title,plan,tags,why,test,scope) in enumerate(data,1):
        for tag in tags:
            w.writerow((i,a,title,plan,tag,why,test,', '.join(s['name'] for s in scope)))

main="""# Marker Patch 对安卓 R32 的实际价值

2026 年 12 月 15 日 · Android 0.2.12-internal (14) · ARM64 AOT · OpenGL ES 3

[查看 40 组分析](index.html) · [逐项索引](features.csv) · [符号核对](aot-sites.csv)

## 建议顺序

1. **先解决右滑微调丢失。** 智能模式按屏幕高度换算位移，当前算法先取走累计位移，低于门槛时直接丢弃。1080 像素高的屏幕每次门槛约 0.486 像素。在每秒 120 次等间隔、小数坐标输入下，一秒匀速右移 20 像素，每秒读取 30 次时 30 次都有输出，读取 60 次时 60 次都为零。每秒 324 像素的对照两组均正常。整数坐标下慢滑两组都能触发，但累计输出仍有差别。先在触控转换层保留合理的微量位移并抑制噪声，松手、取消和模式切换时清空，再单独评估游戏转向加速。只测到虚拟右杆输出，未测角色转角。
2. **再做五组画面对照。** 玻璃反射、照明叠加、网格粒子、屏幕网格、运动模糊速度都符合 PC 法线修正的检查条件。五个原始版本与五个候选版本都能经项目的 MojoShader 转为 GLES 3 着色器文本。逐对比较，输入输出语义、常量寄存器和采样器布局一致。仍需在真机确认实际绘制、链接和颜色。主线 05、07 的暗场与 09 的雪花屏仅作观察样本，不能直接归因。教程和通讯卡片另查绘制、纹理、遮挡和文字。
3. **把 DLC 商店、存档和剧情拆开验。** 上次 4 份 Severed 档能进场景。商店奖励、套装身份、换装图标和难度奖励各有独立路径。先做只读条目核对，避免直接改进度。原有 24 份存档均为单独测试，未验证备份文件混入、多个槽共存及写入。第七章电梯的两个候选位置已找到，现有主线档没有第七章。
4. **提帧前先确定时间由谁控制。** 24 次启动均报告 2376×1080 的窗口、1280×720 的初始游戏颜色缓冲和 60 帧上限。247 段帧率统计最高 30.4 帧，覆盖菜单与短时读档。不能据此归因于锁帧或 GPU 性能，也不能据此确认高帧率修复已经生效。先对齐时钟、交换等待、菜单、物理和事件结算。

## 关键证据

- [右滑离线回放](swipe.csv) 使用 [原转换函数](../../ext/android-win32-d3d9-host/host/ds2_swipe.h)，组合 4 种输入频率、4 种读取频率、3 种位移速度、2 种坐标精度。[测试源码](../../work/tests/MarkerSwipeProbe.c)。
- [五组着色器条件](shader-check.csv) · [转换对比](shader-translator.csv) · [测试源码](../../work/tests/r32_marker_shaders.py)。常规日志未直接列出这五组的原始指针，无法据此判断哪些画面用了它们。
- [原始读档证据](../r32-saves/READ-REPORT.md) · [24 轮日志提取](log-samples.csv) · [统计](summary.json) · [静态核对脚本](../../work/tests/r32_marker_sites.py)。
- 采用本机已核对的 Marker Patch 源码快照 d40f9ce3 和本地保留的 3.3.1 增量资料。使用版本日期和输入哈希确认安卓重编译基线，用上下文逐段核对符号表增量。未取得全部新增模块的完整 3.3.1 实现，部分新功能只按符号和变更记录评估。
- 261 条是整个对照表的记录数，包含共用代码和数据。162 条对上函数入口，41 条位于函数内部，9 条指向指令参数。其余 49 条是数据，19 条位于 APK 内的静态数据范围，30 条在原映像相应位置首个 32 位值为零。33 条有多处生成代码归属。命中位置只说明可定位，仍须检查调用约定、对象生命周期和执行顺序。
- 全程使用本地静态分析、离线探针和既有日志。没有修改游戏、手机或存档，没有新增实机游玩。以下 78 项按共同实现和测试条件合并为 40 组。每组对应的相关符号存在复用，不能相加作为覆盖率。
"""
cards=[]
for ix,(a,title,plan,tags,why,test,scope) in enumerate(data,1):
    anchor=f'item-{ix}'
    found=' · '.join(s['name'] for s in scope) or '平台专属，未匹配引擎表'
    find=' '.join([title,a,plan,why,test,*tags,found])
    cards.append(f'''<article id="{anchor}" data-items="{len(tags)}" data-plan="{plan}" data-area="{a}" data-index="{e(find)}">
    <div class="line"><span class="tag t{plans.index(plan)}">{plan}</span><span>{a}</span><span class="num">{ix:02} / 40</span></div>
    <h3>{title}</h3><p>{why}</p><p class="next"><b>验证建议</b>{test}</p>
    <details><summary>技术索引 · {len(tags)} 项</summary><div class="refs"><b>功能</b><br>{e(' · '.join(tags))}<br><b>相关引擎符号</b><br>{e(found)}</div></details></article>''')
    if ix==1:main+='\n## 按功能查阅\n'
    if ix==1 or data[ix-2][0]!=a:main+=f'\n### {a}\n\n'
    main+=f'**{ix:02}　{title}**　{plan}\n\n{why}\n\n{test}\n\n'
(OUT/'RESULT.md').write_text(main,encoding='utf8')
def option(items):
    return ''.join('<option>'+e(i)+'</option>' for i in items)

page="""<!doctype html><html lang=zh-CN><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Marker Patch 移植评估 · DS2 Android R32</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#e5eff3;font:16px/1.7 system-ui,"Microsoft YaHei",sans-serif;background:#0c151c}main{width:min(1130px,94%);margin:auto;padding:34px 0}header{border-bottom:1px solid #34505d;padding:16px 0 22px}
b,a{color:#87e4d9}a{text-underline-offset:.24em}a:hover{color:#fff}h1,h2,h3,p{margin:0}h1{font-size:clamp(26px,3.8vw,43px);font-weight:680;margin:.2em 0}h2{font-size:21px;margin:30px 0 10px}h3{font-size:18px;line-height:1.5;margin:9px 0}.note,small,.line,footer{color:#a7beca}.eyebrow,.num{font:13px/1.6 ui-monospace,Consolas,monospace;color:#75ddce;letter-spacing:.07em}
.grid,.lead{display:grid;gap:14px;grid-template-columns:repeat(2,minmax(0,1fr))}.lead{grid-template-columns:repeat(3,minmax(0,1fr))}.lead>section{padding:15px 18px;background:#152731;border-top:2px solid #549c9b}.lead p{font-size:15px}.lead b{font-size:17px;display:block;margin-bottom:6px}.lead a{display:inline-block;margin-top:10px;font-size:14px}
nav{position:sticky;z-index:2;top:0;background:#0c151cfa;padding:10px 0;display:flex;gap:8px;flex-wrap:wrap;align-items:center}nav>*{max-width:100%}input,select,button{background:#162834;border:1px solid #385362;border-radius:7px;font:inherit;font-size:15px;color:#e5eff3;padding:8px 11px}input{flex:1;min-width:165px}button{cursor:pointer}button:hover,summary:hover{background:#233844}:focus-visible{outline:2px solid #8ce6da;outline-offset:2px}
article{border:1px solid #263c49;background:#111f2a;padding:18px 20px;display:flex;flex-direction:column;border-radius:9px;scroll-margin-top:100px}article[hidden]{display:none}article p{font-size:15px}.line{display:flex;gap:12px;align-items:center;font-size:13px}.num{margin-left:auto;color:#99adbc}.tag{font-weight:600;padding:2px 8px;border-radius:5px}.t0{color:#8fe4d6;background:#153c3b}.t1{color:#ffda9c;background:#3c3222}.t2{color:#aedafb;background:#213b51}.t3{color:#bccad4;background:#2a3640}
.next{margin:12px 0 14px;color:#c1d5df}.next b{margin-right:9px}details{border-top:1px solid #2b3d48;margin-top:auto;padding-top:7px}summary{cursor:pointer;color:#8bb6c8;font-size:14px}.refs{overflow-wrap:anywhere;font:13px/1.6 monospace;padding:8px 0}footer{padding:22px 0;font-size:14px}.links{display:flex;flex-wrap:wrap;gap:8px 20px}#count{font-variant-numeric:tabular-nums;min-width:95px;font-size:14px;color:#90e7d8}
@media(max-width:800px){.lead,.grid{grid-template-columns:1fr}nav{position:static;gap:6px}input{flex-basis:100%}select,button{font-size:14px;padding:7px}article{padding:15px}main{padding:14px 0}}
@media print{nav{display:none}body,article,.lead>section{background:white!important;color:#18202c}p,.line,b,small,footer,.eyebrow,summary,a,.next,.note,.tag{color:#18202c!important}article{break-inside:avoid}.grid{display:block}article{margin:12px 0}}
</style></head><body><main>
<header><div class="eyebrow">DS2 ANDROID　/　R32　·　0.2.12　·　2026-12-15</div><h1>Marker Patch 移植评估</h1>
<p>从操作、画面和游戏进度出发，将 78 项功能归为 40 组。优先验证 9 组，按现象评估 13 组，9 组交由安卓处理，9 组暂缓。</p>
<p class="note">本地离线分析，复用上轮实机记录。所有建议均未写入当前 APK。</p></header>
<h2>三项关键发现</h2>
<div class="lead"><section><b>右滑微调会被过滤</b><p>同样一秒滑动 20 像素，模拟 120 Hz 小数坐标输入，每秒读取 30 次都有信号，读取 60 次时全部归零。先修微动保留，再评估加速曲线。</p><a href="swipe.csv">96 组输入结果</a></section>
<section><b>五组法线修正可进入画面对照</b><p>10 个着色器样本全部转成 GLES 3 文本，五对接口匹配。还需确认实际绘制调用和 GPU 显示效果，不能据此归因暗场或缺失卡片。</p><a href="shader-translator.csv">转换对比</a>　<a href="shader-check.csv">识别条件</a></section>
<section><b>剧情、商店和通关奖励要分开验</b><p>已确认 4 个 Severed 读档场景。商店奖励、套装身份和高难度奖励还缺独立证据。现有主线存档也未覆盖第七章电梯。</p><a href="../r32-saves/device-gallery.html">上轮读档画面</a></section></div>
<h2>功能与验收条件</h2>
<nav aria-label="筛选"><select id="plan" aria-label="处理建议"><option value="">所有建议</option>PLAN_OPTIONS</select>
<select id="area" aria-label="功能领域"><option value="">所有领域</option>AREA_OPTIONS</select>
<input id="term" type="search" placeholder="搜索问题、功能或引擎符号" aria-label="搜索"><button id="clear">清除</button><span id="count" aria-live="polite">40 组 · 78 项</span></nav>
<div class="grid">CARD_LIST</div>
<footer><p>静态重编译核对覆盖 261 条记录。其中 162 条是函数入口，41 条在函数内部，9 条是指令参数，49 条是数据。定位成功仅说明可进一步检查。33 条记录有多个代码归属，需要逐一核对。</p>
<p>使用本机留存的源代码快照与 3.3.1 增量资料，新增模块的完整实现并非全部可得。帧率上限设置为 60，上轮 247 段统计的最高值为 30.4。采样包含菜单和加载，不代表持续游玩性能。</p>
<div class="links"><a href="RESULT.md">详细说明</a><a href="features.csv">78 项索引</a><a href="aot-sites.csv">代码与数据位置</a><a href="log-samples.csv">日志统计</a><a href="summary.json">核对摘要</a></div></footer>
</main><script>
const by=id=>document.getElementById(id), cards=[...document.querySelectorAll('article')];
function filter(){
 const p=by('plan').value, a=by('area').value, q=by('term').value.trim().toLowerCase();
 let total=0,n=0;
 for(const el of cards){
  const d=el.dataset;
  el.hidden=!!((p&&p!==d.plan)||(a&&a!==d.area)||(q&&!d.index.toLowerCase().includes(q)));
  if(!el.hidden){total++;n+=Number(el.dataset.items)}
 }
 by('count').textContent=total?total+' 组 · '+n+' 项':'无匹配结果';
}
for(const id of ['area','plan','term']) by(id).addEventListener('input',filter);
by('clear').addEventListener('click',()=>{for(const id of ['area','plan','term'])by(id).value='';filter()});
filter();
</script></body></html>"""
page=page.replace('PLAN_OPTIONS',option(plans)).replace('AREA_OPTIONS',option(areas)).replace('CARD_LIST','\n'.join(cards))
(OUT/'index.html').write_text(page,encoding='utf-8')
print('Review ready',len(data),len(keys),totals)
