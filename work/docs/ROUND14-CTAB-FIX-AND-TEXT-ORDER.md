# 第十四轮：修复 8 个 “corrupt CTAB” 顶点着色器；逐 draw 像素差分证明文字字形已被绘制、但随后被压暗/覆盖

## 1. 修复 MojoShader “Shader has corrupt CTAB data”

- 位置：`ext/android-win32-d3d9-host/host/d3d9_shader.c`。
- 新增 `strip_leading_ctab()`：若字节码在版本 token 后紧跟 CTAB 注释（`0xFFFE | count<<16` + `CTAB`），从副本中去掉该注释、保留全部指令 token。
- `d3d_shader_create()`：当 MojoShader 首次解析报 `corrupt CTAB` 时，去掉该 CTAB 后走宿主既有的 `with_synthetic_ctab()`（合成一个覆盖全部 float 常量寄存器的常量表），再解析。
- **真机结果**：8 个顶点着色器全部翻译成功，logcat/宿主日志出现 8 条
  `[d3d9] vertex shader 01C7xxxx: corrupt CTAB stripped, synthetic table applied (ok)`（见 `evidence/round14/host_trace_frame1200_diff.txt` 内 `grep 'corrupt CTAB'` 共 8 行）。不再有 `MojoShader failed`。
- 画面变化：启动大面板背景更丰富（右下机械部件、气泡等粒子/特效可见，`startup_panel_after_ctab_fix.png`），但这些着色器不是文字缺失的唯一原因——大面板仍无可读标签。

## 2. frame 1200 逐 draw 像素差分（NO_RING + CTAB 修复后，UI 启动大面板帧）

环境：`VOID_TRACE_FRAME=1200`、`VOID_TRACE_DIFF=1`、`VOID_NO_RING=1`；完整日志 `evidence/round14/host_trace_frame1200_diff.txt`（1.7 MB，15,165 条 trace）。启动方式：启动后约 15 s 起每 0.7 s 发 `KEYCODE_SPACE` 共 16 次（比 3 s 起更稳，成功进入 720+ draws/帧 UI 状态；见 `ui_frame1200_screen.png` extrema (0,93),(0,185),(0,234)）。

统计 727 次 draw：
- **samples passed=yes 且实际改变像素：78 次**
- samples passed=yes 但未改变像素：14 次（程序组合 (2E5E5AFB,820E569E)×6、(E75EDAAE,1B9C9120)×6、(B15E5D07,7CABEB31)×1、(2BE1EC64,7293B043)×1）
- 零采样：635 次（GL 错误 0）

**关键发现：程序 68（VS 4B7740B1 / PS 1D385A1B）有 53 次 draw 实际产生了大幅像素变化**，位置与亮度（部分摘录，坐标 1024×768 backbuffer）：
| 次数 | 包围盒 (x0,y0)-(x1,y1) | 平均 RGB 变化 | 纹理 |
|---|---|---|---|
| 1 | (569,286)-(712,499) | 5.2 → 11.0 | 256x512 |
| 1 | (479,520)-(539,576) | 0.7 → 40.8 | 8x1024 |
| 1 | (359,511)-(478,576) | 2.5 → 42.9 | 256x512 |
| 1 | (540,509)-(759,576) | 11.7 → 52.4 | 256x512 |
| 1 | (456,477)-(662,513) | 3.9 → 28.5 | 8x1024 |
| 1 | (457,433)-(661,470) | 3.7 → 28.4 | 8x1024 |
| 1 | (457,391)-(660,427) | 5.2 → 29.4 | 8x1024 |
| 1 | (457,349)-(660,385) | 4.5 → 28.9 | 8x1024 |
| 1 | (447,301)-(659,343) | 3.5 → 63.2 | 8x1024 |
| 1 | (363,303)-(446,344) | 0.2 → 60.3 | 256x64 |
| 多 | 小字块如 (704,300)-(723,329)、(724,300)-(749,328) 等 | 18→72 / 1.7→60 | 8x1024 / 32x1024 |
| 多 | 大块 (206,380)-(657,482)、(683,380)-(835,485) 等 | ~1 → 33–34 | 32x2048 |

这些 draw 的包围盒正好排列成多行文字（y≈243–307、301–343、349–385、391–427、433–470、477–513、520–576），由大块底板/下划线（32x2048、8x1024）+ 小字块（8x1024、32x1024、32x32、8x32、256x64）+ 底板（256x512）拼接而成，平均亮度提升 +20～+70/255。**即字形/标签确实被渲染出来。**

但同一帧随后的 draw 中：
- VS E75EDAAE / PS 1B9C9120（正是本轮修复的着色器之一）全屏 quad 把平均 RGB 从 **37.3 压暗到 14.9**；
- 程序 68 的 256x512 全屏面板片 (136,214)-(894,564) 把平均 RGB 从 **15.8 降到 4.9**（半透明深蓝底板盖在上层）；
- 之后才绘制前景按钮框/装饰（32x2048 等，亮度再次升高到 ~34）。
最终 present 出来的 backbuffer 各通道最大值仅 (100,192,251)，面板内部无可读文字；与截图一致。中间 render target 转储（`trace_bg_veins_target.png` 等）只含血管/法线样式的背景批次，未包含文字层。

**结论/下一轮方向**：文字绘制本身已经工作（程序 68 + DXT5 图集，输出被正确写入目标），问题是**合成顺序/透明度**——文字先被画出，随后被一个全屏压暗 pass（疑似使用合成 CTAB 的可编程 VS 的淡入/压暗叠加）和一个半透明深蓝面板底板盖暗到肉眼不可见。需要：
1. 查明 VS E75EDAAE/PS 1B9C9120 的用途（全屏变暗 pass）与常量/输出是否因合成常量表映射错误而数值不对（例如本应更晚/更早绘制或 alpha 不同）；
2. 或查明程序 68 的文字是否本应写入独立 UI 图层并在底板之后合成（检查该帧 render target 切换时序与 IDirect3DDevice9::EndScene 前后的目标）；
3. 可实验：在 trace 中对压暗 pass/暗底板的 blend/alpha 做诊断（如临时跳过全屏变暗 pass）验证是否立刻露出可读文字。

## 3. 交付/设备
- 新 APK：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,802,075 B**，SHA-256 `64ce8248ce1bb07d0dc2d39775e09e5acf33becd85fe4d9d2e5a9c21536884b8`（含 CTAB 容错修复 + 默认 VOID_NO_RING=1 + 失败着色器转储）。
- 证据：`evidence/round14/`（host_trace_frame1200_diff.txt、startup_panel_after_ctab_fix.png、ui_frame1200_screen.png、trace_bg_veins_target.png、trace_normal_like_target.png）、`evidence/round14_summary.json`。
- 设备已停止应用、清理调试 env/frames/shaderdump，恢复 BlackActivity，`deviceLocked=0`；用户数据未动。
