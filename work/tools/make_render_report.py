"""Render a local evidence index. No pixel editing or bundled game resources."""
from pathlib import Path
from html import escape
import json
root=Path(__file__).resolve().parents[2]
evidence=root/"evidence"
dest=root/"deliverables"/"render-check.html"

def source(folder, stem):
    file=evidence/folder/(stem+".png")
    if not file.is_file() or file.stat().st_size < 100:
        raise ValueError("missing source: "+str(file))
    return "../evidence/"+folder+"/"+stem+".png"

def build(title, main, room, corridor, notes, version=27, gameplay=None):
    layout=[
        ("标题及输入提示",1,"r25-device","intro11","intro02",title),
        ("主菜单与背景模型",2,"r25-device","main","main2",main),
        ("问诊、环境光和字幕",3,"r23-device","load100","load094",room),
    ]
    items=[]
    previous={1:"space1c",2:"main",3:"load094"}
    for name,i,base,old,mid,now in layout:
        images=[("PC 原版参考",source("user-reference-20261215",f"reference-{i}")),
                ("0.2."+base[2]+" · 对齐修复前",source(base,old)),
                ("0.2.6 · 对齐修复后",source("r26-device",mid)),
                ("0.2.7 · 修复参数查找前",source("r27-device",previous[i])),
                (f"0.2.{version-20} · 安卓真机",source(f"r{version}-device",now))]
        items.append((name,images))
    extra=source(f"r{version}-device",corridor)
    def card(label,url):
        return (f'<figure><figcaption>{escape(label)}</figcaption><a href="{url}" target="_blank" rel="noopener">'
                f'<img src="{url}" alt="{escape(label)}" loading="lazy"></a></figure>')
    html="""<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>死亡空间 2 · 安卓真机画面对照</title>
<style>
*{box-sizing:border-box} body{margin:0 auto;padding:32px 4vw 64px;max-width:1560px;background:#10161a;color:#edf4f7;
font:16px/1.6 system-ui,'Microsoft YaHei',sans-serif}
h1{font-size:clamp(25px,3vw,38px);font-weight:650;margin:8px 0}h2{margin:0;font-size:22px}p{color:#b9cbd3;max-width:72em}
header small,figcaption{color:#92dce5;font-size:14px}nav{position:sticky;top:0;z-index:1;background:#10161af7;display:flex;flex-wrap:wrap;gap:8px;padding:12px 0}
button{font:inherit;border:1px solid #45606a;border-radius:6px;background:none;color:inherit;cursor:pointer;padding:6px 16px}
button[aria-pressed=true]{background:#93dee7;color:#0a1a20;border-color:transparent}
section{border-top:1px solid #304149;padding:26px 0 34px}.pair,.samples{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
figure{margin:0}figcaption{margin:0 0 7px}img{width:100%;aspect-ratio:16/9;object-fit:contain;display:block;background:#000;cursor:zoom-in}
aside img{max-width:840px;aspect-ratio:auto}a{color:#b1ebf1}button:focus-visible,a:focus-visible{outline:3px solid #fff}
@media(max-width:720px){body{padding:20px 14px}.pair,.samples{grid-template-columns:1fr}button{font-size:14px}}
</style>
<header><small>2026-12-15　/　OnePlus PJE110　/　Android 15</small>
<h1>死亡空间 2 · 安卓真机画面对照</h1>
<p>左侧为用户提供的 PC 参考，右侧来自真机。此页展示截至 0.2.10 的画面修复，0.2.11 已改为默认智能模式。可切换对照版本，点击任一画面打开原始 PNG。图片按原比例显示，未提亮。两端录制时刻不同，比较文字、模型和场景完整性时需考虑镜头位置。</p><p><a href="#hud">查看第一章教程与通讯</a></p></header>
<nav aria-label="对照版本"><button data-i="4" aria-pressed="true">0.2.10</button><button data-i="3" aria-pressed="false">0.2.7</button><button data-i="2" aria-pressed="false">0.2.6</button><button data-i="1" aria-pressed="false">修复前</button></nav>"""
    assert len(notes)==4
    for i,(name,images) in enumerate(items):
        html+=f'<section><h2>0{i+1}　{name}</h2><p>{escape(notes[i])}</p><div class="pair">'
        html+=card(*images[0])+card(*images[4])+"</div></section>"
    html+='<section><h2>04　第一章走廊</h2><p>'+escape(notes[3])+'</p><aside>'+card("安卓真机 · 0.2.10",extra)+'</aside></section>'
    html+='<section><h2>05　左摇杆的两个档位</h2><p>0.2.8 的同机输入测试。轻推时摇杆输出约半幅，推远后持续输出满幅并按下 LB，松手后两者归零。</p><div class="samples">'
    html+=card("轻推 · 慢走",source("r28-device","walk"))+card("推远 · 疾跑",source("r28-device","sprint"))+"</div></section>"
    if gameplay:
        html+='<section id="hud"><h2>06　局内提示与通讯</h2><p>下面两张取自第一章实时追逐段。蓝色波形属于语音通讯，绿色底板属于游戏内教程。</p><div class="samples">'
        for label,stem in gameplay:
            html+=card(label,source(f"r{version}-device",stem))
        html+='</div><p>旧版只显示教学文字。下图取自同一场景，镜头和提示位置略有差异。</p><aside>'+card("0.2.7 · RUN 与 Hold LB 只有文字和图标",source("r27-device","load239"))+'</aside></section>'
    html+='<a href="README.md">安装说明与已知问题</a><script>const sources='+json.dumps([x[1] for x in items],ensure_ascii=False)+""";
const buttons=document.querySelectorAll('button');
buttons.forEach(btn=>btn.onclick=()=>{
 buttons.forEach(b=>b.setAttribute('aria-pressed',String(b===btn)));
 document.querySelectorAll('.pair').forEach((pair,i)=>{
  const [label,path]=sources[i][Number(btn.dataset.i)], current=pair.lastElementChild;
  current.querySelector('figcaption').textContent=label;
  current.querySelector('a').href=path;
  const img=current.querySelector('img');img.alt=label;img.src=path;
 });
});
</script></html>"""
    dest.write_text(html,encoding="utf-8")
    print(dest, "checked", 18+len(gameplay or [])+int(bool(gameplay)), "source links")

if __name__ == "__main__":
    build(**json.loads((Path(__file__).with_name('render_samples.json')).read_text(encoding='utf8')))
