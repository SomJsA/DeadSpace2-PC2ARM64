# 第十二轮：默认 APK 稳定进入真机 UI 并盲操作到子菜单；读到真实存档探测；逐 draw 追踪文字/字形绘制

## 1. 确定性启动并进入 UI（默认 APK，无需手工 env）

物理按键时序：冷启动后在 **3 s 起每 ~0.75 s 发送一次 `adb shell input keyevent KEYCODE_SPACE`，共 16 次**（覆盖启动影片线程 `guest thread 292` 存活期）。本轮两次独立运行（pid 5806、6586）均成功：
- 宿主日志：`[void] guest thread 292 exits with 0` → `FindFirstFile(C\ds_slot_*.deadspacesaved): no directory` → `[network] WinSock up: ANDROID-194 ...` → 网络线程创建/退出；
- GL：`frame 717: 28.8 fps ... 700 draws, 0.8 ms swap`；此后稳定 30 fps、约 700 draws/帧；
- 屏幕：`extrema ((0,102),(0,185),(0,234))`，蓝色全息启动面板 + 深色血管/裂纹背景（`evidence/round12_dialog.png`）。
- 单次太早（10.9 s / 11 s / 13 s）或太晚（>20 s）都会错过窗口：292 已自然退出后引擎会新建线程播放 `movies/en/vid002-worms.vp6`，此时画面是（ring 关闭后的）纯黑/近黑影片阶段。多次覆盖按压可稳定命中。

## 2. 盲操作导航（虚拟键盘 ENTER / DOWN / ESC，经 nativeKey → void_input_key）

在 pid 6586 的 UI 状态：
1. **ENTER**（05:47 左右）→ 切换到全息列表界面：顶部亮条、约 7 行按钮/条目、底部亮条，背景为裂纹/血管场景；`evidence/round12_after_enter1.png`（extrema 最大 254/234/248，高光出现）。
2. 再按 **ENTER**（选中当前高亮项）→ 画面切到新界面：背景镜头推进，血管/枝条充满画面并被蓝光照亮；面板内右侧出现多行极淡的小字形痕迹；`evidence/round12_after_enter2.png`、20 秒后 `evidence/round12_t12g.png`（背景动画持续）。
   - 宿主日志：`CreateThread start=0143202F ... id=312`、`FindFirstFile(C\ds_slot_*.deadspace2saved): no directory`（探测 DS2 存档 `ds_slot_*.deadspace2saved`，本机无存档）、`guest thread 312 exits with 0`；
   - GL：`frame 3661: 27.3 fps ... 792 draws, 0.8 ms swap` → `frame 5542: 27.2 fps ... 788 draws`，渲染线程 ~36 ms/帧忙（相比菜单 30 fps 略降，背景场景更重）；进程全程存活、无陷阱。
3. 早期探测还表明 DOWN 可以移动高亮项、ESC 可用（vk 0x1B）。

由于菜单文字不可读，目前无法确定高亮项/子界面的确切名称（很可能第二屏是 LOAD/存档槽列表或 NEW GAME 存档检查）。下一步需要恢复文字渲染或借助图标/高亮位置映射菜单。

## 3. 文字不可见问题的新证据：带 ring 关闭的 frame 1000 trace

环境：`env.txt = VOID_TRACE_FRAME=1000` + 应用自动追加 `VOID_NO_RING=1`；UI 对话框帧完整日志 `evidence/round12/host_trace_frame1000_noring.txt`（1.6 MB，14,192 条 trace）。
- 该帧共 **712 次 draw**：`GL_ANY_SAMPLES_PASSED = yes` **99 次**、`NONE` **613 次**（GL 错误均为 0）。
- 通过采样的 99 次 draw 中，除面板/背景外有明显呈**字体图集**特征的 DXT5 纹理被大量绘制：
  - `256x512/894720068` ×17、`8x1024` ×14、`32x2048` ×10、`32x1024` ×5、`256x64` ×5、`32x32` ×1、`8x32` ×1 等窄高条带；
  - 另有 `256x256/DXT1(827611204)`、`2048x2048`、`1024x1024` 等大纹理组合用于背景/面板。
  即：**字形 draw 在 ring 关闭后已通过采样并写入帧缓冲**，但截图（及对面板内部做 autocontrast 增强，见 `work/build/dialog_enh.png` 分析）仍看不到可读文字。最可能：字形采样自 DXT5 的 alpha/亮度通道，而像素着色器/纹理解码或混合使输出近乎透明/过暗；或文字颜色来自此前发现异常的顶点色属性。
- 613 次 NONE draw 主要与通过采样的 draw 共用同一批 (VS,PS) 程序（如 (E788CB37,97FDFDB7)：15 通过 / 279 零采样；(A958B52C,3B9AB72C)：12/154；(AA50EF24,9219CBEB)：3/125），多为被裁剪/深度剔除或退化几何的场景批次，并非独立的“文字专用”失败路径。

### 下一步建议（文字）
1. 从 trace 中定位形如 `s0=256x512/894720068` 或 `8x1024/894720068` 的 draw，用 `VOID_TRACE_ALLTEX2`/`VOID_TRACE_TEXTURES` 转储其纹理与像素着色器（`VOID_DUMP_SHADERS`），确认 DXT5 alpha 解码与 `void_srgb`/混合模式；对比宿主对 DXT5 的 alpha 解码（BC3 8-byte alpha block 插值）与 `ps_oC0` 输出。
2. 若纹理内容正确而输出透明，检查 UBYTE4N 顶点色在色度/alpha 属性的绑定与着色器乘法。
3. 临时可用性：给字形着色器在 trace 中强制输出亮色，验证是否即为文字。

## 4. 本轮改动/交付
- 无新二进制改动：APK 沿用第 11 轮默认 `VOID_NO_RING=1` 的 `DS2Game-arm64-0.1.0-internal.apk`（45,797,979 B，SHA-256 `77139471…b216`），本轮已在默认配置下实机验证 UI 可达、可键盘导航。
- 证据：`evidence/round12_dialog.png`、`evidence/round12_after_enter1.png`、`evidence/round12_after_enter2.png`、`evidence/round12_t12g.png`、`evidence/round12_host_log_navigation.txt`、`evidence/round12/host_trace_frame1000_noring.txt`、`evidence/round12_summary.json`。
- 本轮仍未观察到 `[dsound]/[audio]` 初始化；尚未进入第一章可玩场景（当前在菜单/子菜单层）。设备已清理 env/frames 并恢复 BlackActivity，`deviceLocked=0`，用户数据未动。
