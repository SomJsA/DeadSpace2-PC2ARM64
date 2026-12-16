from audit import *
from release import check
def write_report():
    a=check()
    rows=verify(list(LABELS))
    infos=[]
    for k,row in rows.items():
        if k in ('a','b'):continue
        p=folder(k)
        meta=json.loads((p/'stats.json').read_bytes())
        views=meta['full_windows']
        assert views
        fps=' / '.join(f'{v[2]:.1f}' for v in views)
        delta=lambda key:np.mean([q['graydiff']['arm'] for q in rows[key]['captures']])
        edge=(delta(k)/delta('a')-1)*100
        infos.append('| %s | %s | %s | %.1f | %.1f | %+.1f%% | [原图](device/%s/frame1.png) · [日志](device/%s/ds2.log) · [采样](device/%s/stats.json) |' %
            (row['label'],' × '.join(map(str,row['render'])),fps,meta['PSS_MiB'],meta['peak_C'],edge,k,k,k))
    txt="""# R36 安卓清晰度与采样验证

[原图滑动对比](index.html)　[四种方案](options.png)　[抗锯齿与锐化](effects.png)　[超采样倍率](resolution.png)　[使用说明](../../deliverables/README-R36.md)

2026-12-15，OnePlus PJE110，应用窗口 2376 × 1080，目标上限 30 FPS，基础分辨率 1080p。每次仅放一份 2026 年 2 月 17 日的主线 02 隔离存档，在第一章同一存档终端确认继续，此后无移动、转向或其他操作。约在 23 秒和 24 秒各采一帧。原始截图均为无损 PNG。

## 实机结果

| 条件 | 内部尺寸 | 截图前独立静置窗口 FPS | 进程 PSS（MiB） | 本轮最高电池温度（℃） | 肩甲相邻明暗差 | 证据 |
|---|---|---|---|---|---|---|
""" + '\n'.join(infos) + """

同一存档的 [FXAA 基线](../r35-clarity/device/a/frame1.png) 与 [关闭抗锯齿基线](../r35-clarity/device/b/frame1.png) 沿用 R35 的同机测量。SMAA 1× 单独运行，锐化组使用 FXAA 加中等锐化。三个单独超采样组关闭 FXAA、SMAA 和锐化。组合组为 1.5×、SMAA 1× 和轻度锐化。每组日志均核对游戏后缓冲、实际输出、抗锯齿路径和缩放，未见图形错误或后处理回退。

表中 FPS 按完整无截图的短窗口统计，不包括加载。2× 组在读档切换阶段一次 27.0 FPS，进入终端静置后的完整窗口为 30.0 FPS。PSS 在取图后单次采集，不包含所有 GPU 分配，不能据此推断高倍率没有额外内存成本。各轮电池起始温度不同。未验证 60 FPS、激烈战斗或长时间温升。

肩甲相邻明暗差采用输出坐标 (672,398) 起的 218×156 像素区域，取两帧水平与垂直相邻灰度绝对差的平均值，相对原 FXAA 计算。纹理、光照、锐化、姿势和锯齿都会影响结果，不代表清晰度提升百分比。更适合直接比较肩甲和地面斜边。图卡逐块检查原图裁切像素一致。

## 代码与证据

- [包和代码哈希](android.json)　[本机 48 组配置与 5 组几何验证](host-tests.txt)　[采样权重验证](resolve-tests.txt)
- [两帧取样数据](measures/metrics.json)　[局部像素和页面检查](measures/verified.json)　[构建记录](../../work/r36/README.md)

实机六组游戏测试使用内部试验版本 16。安装候选 17 和该包的两个 ARM64 库、classes.dex、启动器资源及配置完全一致，变更为版本清单与签名区。正式版 SHA-256 为 """+a['sha256']+"。\n"
    verify_ui=(EV/'device/final/timeline.txt').read_text('utf8')
    assert all(s in verify_ui for s in [a['sha256'],'versionCode=17','0.2.15-internal','preference hash verified 90e2a6a6','empty saves True'])
    assert 'SMAA 1×' in (EV/'device/final/aa-options.txt').read_text('utf8')
    assert '1.25×\n1.5×\n2×' in (EV/'device/final/scale-options.txt').read_text('utf8')
    txt+="""
## 正式版安装与归还

PJE110 在 2026-12-15 21:48 回读版本 0.2.15-internal (17) 和 APK 哈希一致。正式版仅检查启动器和选项，归还时保留原 1080p、30 FPS、FXAA，未保存临时选项。原偏好、环境文件和空存档目录已核。黑屏未锁，无游戏进程。

[显示组](device/final/display0.jpg)　[抗锯齿](device/final/aa-options.jpg)　[倍率](device/final/scale-options.jpg)　[安装记录](device/final/timeline.txt)　[归还](device/final/return.txt)
"""
    (EV/'RESULT.md').write_text(txt,encoding='utf8')
if __name__=='__main__':write_report()
