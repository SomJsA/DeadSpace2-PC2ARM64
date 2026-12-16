"""Offline Chinese report. Run audit.py and crosscheck.py first."""
from audit import *
from collections import Counter
from itertools import pairwise
HERE=Path(__file__).resolve().parent

def read_inputs():
    proof=json.loads(rd(E/'verified.json'))
    rows=proof['results']
    require(len(rows)==len(CASES),'all cases required')
    traces={r['case']:[] for r in rows}
    for v in csv.DictReader(rd(E/'frame-times.csv').splitlines()):
        traces[v['case']].append(round(float(v['dt_ms']),5))
    wins={r['case']:[] for r in rows}
    for v in proof['windows']:wins[v['case']].append(v['reported_fps'])
    for r in rows:
        k=r['case']
        require(len(traces[k])==r['intervals'] and abs(sum(traces[k])/1e3-r['sf_seconds'])<.001,k)
        require(len(wins[k])==r['gl_windows'],k)
    return dict(rows=rows,traces=traces,windows=wins,rates=proof['rates'])
def md(data):
    by={r['case']:r for r in data['rows']}
    high,hot,quick,lower,low=[by[t] for t in ['s200f60','s200f60b','s150f60','s200f45','s200f30']]
    def fr(s,cap):return by['s%df%d'%(s,cap)+('b' if s==200 and cap==60 else '')]
    def label(k):return '首轮' if k=='s200f60' or k=='s200f45' and 's200f45b' in by else '复测' if k.endswith('b') else ''
    def cadence(key):
        ids=[j for j,z in enumerate(data['traces'][key]) if z>25]
        return Counter(b-a for a,b in pairwise(ids))
    c45=cadence('s200f45')
    scene=json.loads(rd(E/'scene-check.json'))['result']
    ordered=sorted(by.values(),key=lambda r:r['window_start'])
    pss=[r['pss_mib'] for r in ordered]
    rss=[r['rss_mib'] for r in ordered]
    maxdc=max(max(r[c] for c in ('before_c','after_c','returned_c')) for r in ordered)
    draws=[r['draws'] for r in ordered]
    n=sum(r['intervals'] for r in ordered)
    g=sum(r['gl_frames'] for r in ordered)
    t=sum(r['gl_seconds'] for r in ordered)
    extra=by.get('s200f45b')
    extra_text=(f"2× 45 帧补测中记录到 {extra['refresh_hz']} Hz，显示 {extra['sf_fps']:.2f} FPS，P95 为 {extra['p95_ms']:.2f} 毫秒。完整数据位于最后一行。" if extra else '2× 45 帧的这轮只记录到 60 Hz。')
    if extra and extra['refresh_hz']=='90':
        extra_text+=f" 同样是 2× 45 帧，超过 25 毫秒的间隔从 60 Hz 首轮的 {lower['above25_pct']:.2f}% 变为 90 Hz 补测的 {extra['above25_pct']:.2f}%。两轮没有更改系统显示设置。"
    report=f"""# DS2 安卓超采样性能矩阵

2026 年 12 月 15 日 · OnePlus PJE110 · Android 15 · 0.2.15-internal (17) · R37 实测

[打开交互矩阵](index.html)　[各轮明细](matrix.csv)　[游戏统计窗口](windows.csv)　[逐帧显示间隔](frame-times.csv)　[上轮画质比较](../r36/index.html)

## 怎么选

- **保留 2× 的清晰度**，可先用智能 1080p、2×、60 帧上限，FXAA、SMAA 和锐化全关。首轮显示 {high['sf_fps']:.2f} FPS，复测 {hot['sf_fps']:.2f} FPS。复测的 {hot['intervals']} 个显示间隔里，{hot['over25']} 个超过 25 毫秒（{hot['above25_pct']:.2f}%）。
- **偏重流畅度**，选智能 1080p、1.5×、60 帧上限。显示 {quick['sf_fps']:.2f} FPS，P95 帧间隔 {quick['p95_ms']:.2f} 毫秒，超过 25 毫秒的比例为 {quick['above25_pct']:.2f}%。
- 以上只覆盖第一章存档终端的静置画面。跑动、战斗、其他章节及长期热稳定性仍需单独测试。每轮从同一份主线 02 副本继续，过程中没有角色操作或写档。

## 同版 4 × 3 对照

每格从左至右为 **显示 FPS / 游戏 FPS**。显示层取 SurfaceView 的实际更新，游戏侧根据完整窗口内的帧计数变化计算。2× 60 帧格采用较长的复测，45 帧格采用首轮，所有复测均单列。

| 超采样 | 内部渲染 | 像素数相对原始 | 30 帧档 | 45 帧档 | 60 帧档 |
|---|---|---:|---:|---:|---:|
"""
    for s in SCALES:
        r=fr(s,60)
        report+=f"| {s/100:g}× | {r['input'].replace('x','×')} | {(s/100)**2:.2f}× | "
        for cap in CAPS:
            a=fr(s,cap)
            report+=f"[{a['sf_fps']:.2f} / {a['gl_fps']:.2f}](device/{a['case']}/window.log) | "
        report=report.rstrip()+'\n'
    report+=f"""
2× 60 帧首轮为 [{high['sf_fps']:.2f} / {high['gl_fps']:.2f}](device/s200f60/window.log)。游戏窗口 {high['gl_seconds']:.2f} 秒。首轮中途修正图层名，显示层只计入后段连续的 {high['sf_seconds']:.2f} 秒，剔除了一份超时快照。复测两侧分别取到 {hot['gl_seconds']:.2f} 和 {hot['sf_seconds']:.2f} 秒。与首轮相比，复测开始时电池从 {high['before_c']:.1f} °C 升至 {hot['before_c']:.1f} °C，实际显示帧率变化 {hot['sf_fps']-high['sf_fps']:+.2f} FPS。两轮间穿插了其他配置及进程重启，系统刷新率也发生过变化，不能单独归因于温度。

## 画面更新的节奏

刷新率跟随系统，记录到 60 Hz 和 90 Hz。当前[启动器帧率项](../../work/r36/settings.py)提供 30、45、60 三档。[安卓端代码](../../work/build/r36/n1/native/android_main.c)通过 ANativeWindow_setFrameRate 提交期望帧率。[Android 的帧率说明](https://developer.android.com/media/optimize/performance/frame-rate)指出系统调度仍会受到其他因素影响。没有测试 90 或 120 FPS 渲染。P95 用从短到长排序后的第 ⌈0.95 × 间隔总数⌉ 项。

| 组合 | 计时秒数 | 显示间隔数 | 刷新 Hz | 超过 25 ms | 超过 40 ms | P95 ms | 最长 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
"""
    for r in (quick,high,hot,lower,extra,low):
        if r is None:continue
        k=r['case']
        report+=f"| {r['scale']/100:g}× · {r['fps_limit']} {label(k)} | {r['sf_seconds']:.2f} | {r['intervals']} | {r['refresh_hz']} | {r['over25']} | {r['above40']} | {r['p95_ms']:.2f} | {r['max_ms']:.2f} |\n"
    report+=f"""
- 45 帧档能达到设定的平均帧率。2× 下，{sum(c45.values())} 对相邻长间隔中有 {c45[3]} 对相距 3 帧。典型显示顺序为短、短、长。
- 30 帧档的目标间隔本来就是约 33.3 ms。2× 下有 {low['above40']} 个间隔超过 40 毫秒。60 帧档关注的 25 毫秒阈值不适合当作所有档位的卡顿线。
- 2× 60 帧复测中，超过 25 毫秒的间隔共 {hot['over25']} 次，其中超过 40 毫秒的有 {hot['above40']} 次。逐帧原值见 [时间序列](frame-times.csv)。

### 同一轮里，60 Hz 和 90 Hz 的差别

- 1.5× 45 帧档从 60 切到 90 Hz。60 Hz 段 453 个间隔里有 154 个超过 25 ms，90 Hz 段 567 个间隔里只有 9 个超过 25 ms。后段有 554 个间隔在 21–23 毫秒之间。
- 2× 60 帧复测先出现 90 Hz，再切回 60 Hz。90 Hz 段 37.59 秒，实显 53.95 FPS、P95 为 22.13 ms。60 Hz 段 6.12 秒，实显 53.23 FPS、P95 为 33.10 ms。这是设备自然切换时的观察，不能视为锁定相同条件的刷新率实验。
- {extra_text}

[各段刷新率与显示间隔](refresh.csv) 只计算连续同刷新周期的首末快照之间的数据，跳过刷新周期改变的交界区段。整轮统计包含交界区段。

## 负载、内存与温度

2× 每帧渲染约 1026 万像素，比 1.5× 多 77.8%。1.5× 和 2× 60 帧复测的渲染线程 CPU 分别为 {quick['render_cpu_ms']:.2f} 和 {hot['render_cpu_ms']:.2f} ms/帧。{len(ordered)} 轮静置窗口内平均每帧绘制 {min(draws):.0f}–{max(draws):.0f} 次。线程可并行，实际频率也会变化。没有单独采集 GPU 时间，无法从 CPU 或缓冲交换时间判定具体限制来自哪个 GPU 阶段。

进程 PSS 抽样 {min(pss):.1f}–{max(pss):.1f} MiB，RSS 抽样 {min(rss):.1f}–{max(rss):.1f} MiB，窗口前后及归还时最高电池读数 {maxdc:.1f} °C。PSS 是进程的分摊内存，表中取自窗口外的单次快照，未测峰值显存。温度为电池读数。

| 时间 | 配置 | 游戏均值 FPS | 显示均值 FPS | 游戏分段范围 FPS | 游戏/渲染 CPU ms | PSS MiB | 电池 °C | 现场记录 |
|---|---|---:|---:|---:|---:|---:|---:|---|
"""
    for r in ordered:
        k=r['case']
        report+=f"| {r['window_start'][11:19]} | {r['scale']/100:g}× · {r['fps_limit']} {label(k)} | {r['gl_fps']:.2f} | {r['sf_fps']:.2f} | {r['gl_low']:.1f}–{r['gl_high']:.1f} | {r['game_cpu_ms']:.2f} / {r['render_cpu_ms']:.2f} | {r['pss_mib']:.1f} | {r['before_c']:.1f} → {r['after_c']:.1f} | [画面](device/{k}/tail.png) · [管线](device/{k}/pipeline.txt) · [日志](device/{k}/timeline.txt) |\n"
    report+=f"""
## 可复查的条件

- 沿用已装 APK，逐轮核对其 SHA-256。取 2026-02-17 的第一章 main-02，存档大小 420288 字节。逐轮核对存档哈希、目标槽打开、启动配置、实际后缓冲、合成尺寸及计时内的抗锯齿计数。保留原图和日志。
- 各轮分别冷启动。稳定后静置约 24 秒，2× 60 帧复测约 45 秒。计时段无输入和截图。游戏输出为当前应用表面 2376×1080。后处理抗锯齿、锐化关闭，AF=0，其余画质效果不变。未修改系统显示模式，也未改动任何游戏数据包。
- 截图核对采用首个 1× 60 帧尾图为参照。{len(ordered)} 组终端与右侧墙体的最低匹配相关系数分别为 {min(z['terminal']['ncc'] for z in scene.values()):.3f} 和 {min(z['wall']['ncc'] for z in scene.values()):.3f}。人物有待机动作。手臂姿势会变化，未以此评判清晰度。[同一位置检查](scene-check.json)
- 游戏侧取首尾均落在设备计时边界内的相邻约 5 秒日志，帧号差除以时间差，共 {g:,} 帧、{t:.2f} 秒。分段范围直接读取引擎保留一位小数的读数。手机日志精度为毫秒，边界和取整会造成小幅差别。
- 显示侧只使用 GameActivity 的 SurfaceView BLAST 图层。读取 [AOSP 的 FrameTracker 实际呈现时间列]({LINK})。排除零值、未完成标记、窗口外快照及首个快照的历史数据，按时间去重，要求每次快照与上一次有交集。共 {n:,} 个间隔。游戏与显示采样区间各自独立，极小的超限不代表解锁帧率。
- 每轮结束后复核原偏好、环境、空存档目录和无游戏进程。仍保留原先的 1080p / 30 帧 / FXAA 开 / 超采样关。未把测试档位写为长期偏好。

[逐轮核验数据](verified.json) · [原始输入哈希](inputs.sha256) · [设备端记录](device/RESULT.md) · [解析脚本](../../work/r37/audit.py)
"""
    return report
def web(data):
    template=rd(HERE/'template.html')
    if len(data['rows'])>13:
        extra=data['rows'][-1]
        template=template.replace('12 种组合和 1 次复测','12 种组合和 2 次复测').replace('查看 13 轮','查看 14 轮').replace('2× 的 45 帧实测只观察到 60 Hz。',f"2× 45 帧补测为 {extra['refresh_hz']} Hz，P95 为 {extra['p95_ms']:.2f} ms，点选表中 2× 的 45 帧格可切换两次记录。")
        if extra['refresh_hz']=='90':
            template=template.replace('<h2>同为 45 帧，刷新率改变了节奏</h2>', f"""<h2>同为 45 帧，刷新率改变了节奏</h2>
 <p style="margin:10px 0"><strong>2× 45 帧</strong> 在 60 Hz 和 90 Hz 下的平均帧率都约为 45。超过 25 毫秒的间隔在两轮分别占 33.93% 和 {extra['above25_pct']:.2f}%。若手机能保持 90 Hz，这档更容易获得等间隔的画面。</p>""")
    return template.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('__AOSP__',LINK)
def generate():
    data=read_inputs()
    (E/'RESULT.md').write_text(md(data),encoding='utf-8')
    (E/'index.html').write_text(web(data),encoding='utf-8')
    print('Done',len(data['rows']),'runs,',sum(map(len,data['traces'].values())),'intervals')
if __name__=='__main__':generate()
