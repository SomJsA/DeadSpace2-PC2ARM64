# 第十三轮：字形/文字渲染追踪；发现 8 个顶点着色器因 “MojoShader: corrupt CTAB data” 翻译失败；菜单盲导航继续

## 1. 文字绘制路径追踪（frame 1000，NO_RING 生效，UI 对话框帧）

使用新补丁 `VOID_TRACE_FONT=1`（对 ps tag `1D385A1B` 的 draw 转储 stage0 纹理）+ `VOID_DUMP_SHADERS=<data>/frames` 获得：

- 全部“疑似字体图集”的 draw（53 次）实际使用同一程序：VS `4B7740B1` / PS `1D385A1B`（GL program 68），prim 5 strip 4 顶点，纹理均为 DXT5（256x512 ×13、8x1024 ×14、32x2048 ×10、32x1024 ×5、256x64 ×5、32x32、8x32），blend SRCALPHA/INVSRCALPHA。
- 完整像素着色器（`evidence/round13/ps_68_ui_texture_program.glsl`）：
  `ps_r0 = void_srgb(texture2D(ps_s0, uv, lod), 1); ps_oC0 = ps_v0 * ps_r0 + ps_v1;`
  其中 `ps_v0 = vs c6`、`ps_v1 = vs c7` 为 VS 直接输出的常量；vs c4/c5 用顶点属性线性计算图集 UV。
- 逐 draw 统计 c6/c7（48 次有记录）：**绝大多数 c6=(1,1,1,1)、c7=0**（白色不透明着色），另有 c6 alpha 0.196/0.068/0.498/0.8 的淡入过渡。
- 纹理实测（转储为 GL 读回的浮点范围）：`256x512: r[0,0.937] g[0,0.996] b[0,1] a[0,1]`，`8x1024: r[0,0.741] g[0,1] b[0,1] a[0,1]`。256x512 的可见 RGB 图像（`ui_atlas_256x512_dump.png`）是蓝色全息面板/边框/白色小板等的 **UI 皮肤图集**，并非明显字形页。
- 结论修正：这些窄高纹理是 UI 控件/装饰图集，不是确认的字形。菜单大面板内部即使 1%–99.5% 分位强拉伸增强后仍**没有任何字形**（`main_panel_enhanced_no_text.png`）。即启动大面板/列表按钮的标签绘制没有产生可见像素；但在一级子界面（ENTER 选中首项后的动态枝条背景屏）右半区可辨认出极淡的**引擎调试/日志风格文本**（增强放大图 `submenu_text_enhanced_zoom.png`，可辨 “Reading data… / process / program / SOURCE / thread / error / Downloading…” 等片段），说明引擎字体渲染管线至少部分在工作，但非常暗/低对比。

## 2. 重要新发现：8 个顶点着色器翻译失败

宿主日志（本轮运行 `evidence/round13/host_log_run.txt` 及上轮 trace）启动时记录 8 条：
`[d3d9] MojoShader failed on vertex shader at 01C7xxxx (...): Shader has corrupt CTAB data`
地址：01C72898、01C733D0、01C74AB0、01C75970、01C81548、01C820E0、01C83898、01C847A0（每个都只创建一次，随后 `d3d9_shader.c` 的失败分支返回 NULL）。

- 已在宿主 `d3d9_shader.c` 失败分支添加转储：把无法翻译的着色器字节码写入 `<data>/shaderdump/bad_{vs,ps}_<addr>.bin`。真机本轮已抓到全部 8 个（`evidence/round13/bad_shaders/bad_vs_*.bin`，2716–3844 字节，均为 vs_3_0：token `FFFE0300`）。
- 例：bad_vs_01C72898.bin 开头 `FFFE0300 009CFFFE 42415443('CTAB') 0000001C 0000023B FFFE0300 00000005 ...`，CTAB 声明 size 仅 0x1C，MojoShader 在 `parse_constant_table → parse_ctab_typeinfo` 报 corrupt CTAB。
- 这些着色器的 D3D 句柄为 NULL，游戏无法用它们绘制；若它们承担字体/某些 UI 灭点效果，就会表现为文字或部件缺失。**这是下一轮最优先的修复对象**：可上游修 MojoShader 的 CTAB 容错，或在宿主对这些 shader 做合成 CTAB/旁路常量表（host 已有 `with_synthetic_ctab` 仅处理 “without a CTAB”）。

## 3. 菜单导航（真机，默认 APK）

- 从启动大面板（`large_panel_startup.png`）ENTER → 7 行列表（顶/底亮条为装饰，中可选项共 5 行：第 2–6 行）。
- 初次进入时高亮在第 2 行；ENTER 选中 → 进入动态枝条背景子界面（`submenu_faint_text.png` 即 t13a；此时宿主扫描 `ds_slot_*.deadspace2saved`，创建/退出线程 312，788 draws、27 fps）。
- ESC 从该子界面返回 7 行列表（`main_list_after_esc.png`，此时背景已变为动态场景，右下出现粉红色机械部件）。
- DOWN → 高亮移动到第 3 行（`main_list_row3_highlight.png`）；ENTER → 回到启动大面板样式界面（`back_to_large_panel_after_row3_enter.png`），宿主网络线程 316 重新创建并出现若干 loopback recvfrom 记录。
- 限于标签不可读，无法确认各行名称；下一步在文字/着色器修复后再精确导航到 NEW GAME。

## 4. 本轮改动/交付

- `ext/android-win32-d3d9-host/host/d3d9_gl.c`：新增 `VOID_TRACE_FONT` 转储程序 `1D385A1B` 的 stage0 纹理（调试用）。
- `ext/android-win32-d3d9-host/host/d3d9_shader.c`：翻译失败的 VS/PS 字节码自动落盘到 `<data>/shaderdump/`。
- 重编 `libds2.so`、重打 APK：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,797,979 B**，SHA-256 `7cd001fbe3bc0f77e3d339164b8b443aaf187132bf32546cd90c81eaef370b5d`（默认仍 `VOID_NO_RING=1`）。
- 证据：`evidence/round13/`（着色器源码、纹理转储、增强截图、8 个坏着色器二进制、宿主日志）、`evidence/round13_summary.json`。
- 音频仍未见 `[dsound]/[audio]` 初始化；第一章尚未进入。设备已清理调试目录并恢复 BlackActivity，`deviceLocked=0`，用户数据未动。
