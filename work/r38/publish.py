"""Produce local documentation from the checked final APK and the two measured request paths."""
from verify import *
OUT=ROOT/'deliverables'
def publish():
    a=package('final',False)
    tag='t1' if j(B/'t1/package.json')['sha256']==a['test_sha256'] else 't2'
    lookup={r['case']:r for r in j(E/'measurements.json')}
    high='f120' if tag=='t1' else 'f120b'
    second='f120b' if tag=='t1' else 'f120'
    f45,f90,f120,off=[lookup[k] for k in ('f45','f90',high,'f60off')]
    other=lookup[second]
    f120name='按模式 ID 请求' if tag=='t1' else '按目标刷新率请求'
    altname='按目标刷新率请求' if tag=='t1' else '按模式 ID 请求'
    vc=a['code']
    example='优先试智能 1080p、2× 超采样、45 FPS。打开自动匹配和垂直同步，关闭额外抗锯齿与锐化。'
    hz=f120['sf_hz']
    if hz=='120':state='屏幕采样期为 120 Hz，实际帧率还受渲染负载影响。'
    else:state=f"游戏请求了 120，采样期显示层记录为 {hz} Hz。此机上不能承诺 120 Hz 或 120 FPS。"
    title=f"""# DS2 安卓启动器 · {a['version']} ({vc})

[下载本地 APK]({a['apk']})　[真机记录](../evidence/r38/RESULT.md)　[上一轮性能矩阵](../evidence/r37-perf/index.html)

## 入口

- 在「游戏设置 → 帧率」中选择 30、45、60、90 或 120 FPS。90 和 120 为实验档。保存后下次启动生效。
- 「游戏设置 → 全部设置项 → 显示」与「Marker Patch → 显示」共用自动匹配刷新率和垂直同步开关，两项默认开启。仍使用原启动器偏好，旧版帧率与画质选择保留。
- 自动匹配只对游戏窗口发出请求，不改系统刷新率。选择同一物理分辨率下的合适模式，优先帧率的较低整数倍。例如有 60、90、120 Hz 的屏幕上，45 帧优先 90 Hz，90 帧优先 90 Hz，120 帧优先 120 Hz。关闭自动匹配后由系统选择。若硬件所列最高频率低于所选帧率，只调整本次运行上限。
- 垂直同步开启时请求 EGL 交换间隔 1，关闭时请求 0。限帧继续工作。驱动有权限制交换间隔，系统合成仍按屏幕节奏运行。

## 一加 PJE110 实测

{example}主线 02 存档点实显 {f45['sf_fps']:.2f} FPS，P95 显示间隔 {f45['p95']:.2f} ms。1× 的 90 帧档实显 {f90['sf_fps']:.2f} FPS，120 帧档实显 {f120['sf_fps']:.2f} FPS。{state}

只测试了启动与静置读档，未验证战斗、剧情节奏和长时间高帧物理表现。若遇动画、物理或温度异常，可退回 45 或 60 帧。安卓单端更新，继续读取原有游戏目录与 Addons，不附游戏数据。

## 垂直同步与 Marker Patch

参考 Wemino / MarkerPatch 的 VSyncRefreshRateFix。PC 修正按刷新率重算目标时间，并考虑原版计时路径会乘二。安卓将目标帧间隔设为 1000 ÷ 所选帧率（毫秒），游戏虚拟显示模式和手机屏幕请求分别处理。保留安卓端原有的限帧计时，没有加载 Windows 插件或引入 PC 版的等待线程。游戏内视频选项不覆盖启动器。

APK SHA-256 为 \`{a['sha256']}\`，大小 {a['bytes']:,} 字节。
"""
    report=f"""# R38 · 安卓刷新率和垂直同步验证

2026-12-15 · PJE110 · Android 15 · 主线 02 的 2026-02-17 存档副本 · 输出 2376×1080

[版本说明](../../deliverables/README-R38.md)　[汇总 CSV](cases.csv)　[显示间隔](intervals.csv)　[游戏统计](windows.csv)　[刷新率分段](refresh.csv)

## 现场结果

均为智能 1080p、关闭额外抗锯齿与锐化。每次从同一存档原地加载。稳定后静置约 18 秒，计时段无输入或截图。游戏帧率取时间窗口内完整的约 5 秒分段均值。实显帧率和 P95 按游戏 SurfaceView 的 [实际呈现时间](https://android.googlesource.com/platform/frameworks/native/%2B/master/services/surfaceflinger/FrameTracker.cpp#169) 去重计算，逐份核对快照连续性。单独记录渲染请求与显示层刷新率。

| 档位 | 超采样 | 自动 / 同步 | 游戏均值 | 实显 FPS | 屏幕 Hz | P95 ms | 计时秒数 | 证据 |
|---|---:|---|---:|---:|---:|---:|---:|---|
"""
    for k in ['f45','f90',high,'f60off',second]:
        r=lookup[k]
        switches='开 / 开' if r['vsync'] else '关 / 关'
        name=str(r['cap'])+('（对照）' if k==second else '')
        ss='2×' if k=='f45' else '1×'
        report+=f"| {name} | {ss} | {switches} | {r['gl_mean']:.2f} | {r['sf_fps']:.2f} | {r['sf_hz']} | {r['p95']:.2f} | {r['seconds']:.2f} | [画面](device/{k}/tail.png) · [管线](device/{k}/ds2.log) · [时间线](device/{k}/timeline.txt) |\n"
    report+=f"""
- 45 帧配 2× 时，内部渲染为 4752×2160，虚拟显示 90 Hz，目标帧间隔 22.2222 ms。共 {f45['count']} 个实际间隔，有 {f45['near22']} 个处于 21–23 ms。
- 90 帧走 11.1111 ms 的目标间隔。游戏实际显示 {f90['sf_fps']:.2f} FPS，超过 60 FPS。没有将标题页低负载帧率作为游戏场景帧率。
- 120 帧走 8.3333 ms 的目标间隔。正式版{f120name}，{state}对照方案{altname}，测得 {other['sf_hz']} Hz、{other['sf_fps']:.2f} FPS。两种方案仅修改 120 档的 Java 请求，原生库和资产相同。[Android 官方的游戏刷新率说明](https://developer.android.com/games/optimize/display-refresh-rate-change) 提到系统可能限制已申请的刷新率。本轮没有修改系统设置，也未对系统限制的原因作判定。
- 两项一起关闭的 60 帧组没有发出窗口模式或 Surface 请求，D3D 呈现间隔为 0x{off['game_interval']}，EGL 确认接受 0，帧率上限保持 60。开启组的 D3D 呈现间隔均为 1，EGL 接受 1。
- 短时测试未覆盖所有刷新率组合。未操控角色、存档或推进剧情。退出后逐次核对偏好、环境和临时存档清理，未修改游戏数据包。

## 版本和复核

实机性能数据使用同签名 17 号试包采集。正式 18 的应用有效载荷逐项与 {tag} 对比，仅 AndroidManifest.xml 的版本不同。已校验 ARM64、压缩包 CRC、签名证书、16 KiB 对齐、33 个选项和所有旧偏好的可用值，保留 Marker Patch 图标和许可证。

- [Java 模式选择测试](java.txt) 覆盖 17 个明确用例和 155 个组合。
- [原生配置测试](native.txt) 覆盖 100 个组合，每个组合检查 7 种计时输入。
- [打包清单](android.json) · [启动配置与测试脚本](../../work/r38/README.md)
"""
    final=D/'final'
    if (final/'marker.txt').exists():
        checks=('自动匹配刷新率　开','垂直同步　开')
        for page in ('display0','marker'):
            require(all(x in rd(final/(page+'.txt')) for x in checks),page)
        for text in ('30 FPS','45 FPS','60 FPS','90 FPS（实验）','120 FPS（实验）'):
            require(text in rd(final/'fps-options.txt').splitlines(),text)
        tl=rd(final/'timeline.txt')
        require(a['sha256'] in tl and 'versionCode=18' in tl and PREF in tl and ENV in tl,'final install')
        report+="""
## 正式版启动器

测试机回读的 0.2.16-internal (18) 与交付包 SHA-256 一致。帧率菜单五档可见。「全部设置项」和「Marker Patch」均显示自动匹配与垂直同步已开启。检查后取消，设备原来的智能 1080p、30 FPS、FXAA 保留。

[帧率菜单](device/final/fps-options.jpg) · [全部设置项](device/final/display0.jpg) · [Marker Patch](device/final/marker.jpg) · [安装与回读](device/final/timeline.txt)
"""
        title=title.replace('## 一加 PJE110 实测','[帧率菜单](../evidence/r38/device/final/fps-options.jpg) · [显示选项](../evidence/r38/device/final/display0.jpg) · [Marker Patch](../evidence/r38/device/final/marker.jpg)\n\n## 一加 PJE110 实测')
        if 'confirmed title no game inputs' in tl:
            log=rd(final/'logcat.txt')
            require('[r38] requested=30 cap=30 auto=1 vsync=1 adapter=60 mode=2' in log and log.count('30.0 fps; per frame')>=2,'default launch')
            require(all(v in rd(final/'return.txt') for v in ['BlackActivity','isKeyguardShowing=false','mWakefulness=Awake','no-game-pid']),'idle')
            report+='\n正式 18 冷启进入[标题画面](device/final/title15.jpg)，用户原配置请求 60 Hz、限帧 30 FPS。[日志](device/final/logcat.txt)中至少两个完整窗口均为 30.0 FPS。未向游戏送键，退出后已核对[黑屏解锁和进程状态](device/final/return.txt)。\n'
        if (final/'RESULT.md').exists():report+='\n[正式版启动与归还记录](device/final/RESULT.md)\n'
    (OUT/'README-R38.md').write_text(title,encoding='utf8')
    (E/'RESULT.md').write_text(report,encoding='utf8')
    for doc in (OUT/'README-R38.md',E/'RESULT.md'):
        for path in re.findall(r'\]\(([^)]+)\)',rd(doc)):
            require(path.startswith('https://') or (doc.parent/path).is_file(),path)
    readme=OUT/'README.md'
    old=readme.read_bytes()
    if b'(README-R38.md)' not in old:
        nl=b'\r\n' if b'\r\n' in old else b'\n'
        head,body=old.split(nl,1)
        line='[安卓 R38 · 自动刷新率、垂直同步与实验性高帧模式](README-R38.md) · [实机数据](../evidence/r38/RESULT.md) · [R37 性能矩阵](../evidence/r37-perf/index.html)'
        readme.write_bytes(head+nl+nl+line.encode('utf8')+nl+body)
    sums=OUT/'SHA256SUMS.txt'
    old=sums.read_bytes()
    line=a['sha256']+'  '+a['apk']
    if a['apk'].encode() not in old:
        nl=b'\r\n' if b'\r\n' in old else b'\n'
        sums.write_bytes(old+(b'' if old.endswith(b'\n') else nl)+line.encode('ascii')+nl)
    require(rd(sums).splitlines().count(line)==1,'checksums')
    print('Indexed',a['apk'],tag)
if __name__=='__main__':publish()
