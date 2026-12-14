# 第十轮：虚拟键盘注入打通、跳过片头推进到网络/后续影片；画面仍近黑——根因定位到 YUV 影片合成

## 本轮完成

### 1. 虚拟键盘通路（Android KeyEvent → 宿主 `void_input_key`）
`GameActivity.dispatchKeyEvent` 把 Android keycode 映射为 Windows VK（ESC/BACK→0x1B、ENTER→0x0D、SPACE→0x20、方向键、字母、数字、F1–F12 等）并调用 `nativeKey(vk, down)`。真机验证：`adb shell input keyevent KEYCODE_SPACE` → logcat `key 62 -> vk 32 0/1`，宿主的 DirectInput/GetAsyncKeyState 状态随之更新。

### 2. 按键推进游戏流程
- 启动后游戏先生成 `trio_frontend.vp6` 影片线程并渲染。
- 约 frame 400 按下 **SPACE**：`[void] guest thread 292 exits with 0`，随后引擎 `VirtualAlloc(0xE41000)`、新建播放线程、重新打开 `movies/en/vid002-worms.vp6`，创建 3 张解码纹理：`1280x736 fmt 50`（A8R8G8B8，Y 平面）+ `768x384 fmt 50` ×2（U/V 平面）；帧率监控出现 `texture 3/0.7 ms/1.5 MiB` 上传耗时。
- 后续帧：游戏扫描存档（`FindFirstFile(C\ds_slot_*.deadspacesaved): no directory`），初始化 WinSock（`[network] WinSock up: ANDROID-194 ...`、`socket(udp)=4000`、`bind`），调用 `WSARecvFrom` 时因宿主缺失导入而陷阱退出（首轮现象）。
- 追加 **SPACE/ENTER** 会结束当前影片线程（`exits with 0`）并重新开始 `vid002-worms.vp6` 播放阶段。

### 3. 补全 Winsock 重叠 API（离线行为）
`host/network.c` 末尾新增（`tools/patch_network_overlapped.py`）：
- `WSARecvFrom`(9 参数)、`WSARecv`(7)、`WSASend`(7)、`WSASendTo`(9)、`WSAGetOverlappedResult`(5)。
- 立即完成走 `do_recv/do_send` 并回填字节数、`OVERLAPPED.InternalHigh`；带 OVERLAPPED 且本会阻塞时返回 `SOCKET_ERROR + WSA_IO_PENDING(997)`（线程挂起等待，离线安全）；无 OVERLAPPED 时返回 `WSAEWOULDBLOCK`。
- 修复后不再出现 `ws2_32.dll!WSARecvFrom` 陷阱，进程持续运行（实测到 frame 2800+）。

## 画面问题：仍为近黑，但已定位到具体渲染环节

使用宿主自带调试开关（写在 `<data>/env.txt`，由 `nativeStart` 注入环境变量）：
`VOID_DUMP_FRAMES=N`（每 N 帧把 D3D9 backbuffer 存 BMP 到 `<data>/frames`）、`VOID_TRACE_FRAME=N`（逐 draw 记录状态/着色器/采样通过情况）、`VOID_TRACE_DIFF=1`、`VOID_TRACE_TEXTURES=1`、`VOID_DEBUG_NOALPHA/NODEPTH/NOCULL`，以及本轮新增的 `VOID_TRACE_ALLTEX2`（转储 stage1–3 纹理）与 `VOID_DUMP_SHADERS=<dir>`（输出完整 GLSL 源码）。

### 观测事实
1. **backbuffer 转储**（1024×768 BMP）：frame 0/400 全零；600 最大 (0,0,0)；800 最大 (4,11,10)；1200 起为**仅蓝色通道**的竖向渐变（max B 8–13，均值 B 2–4/255，R=G=0）。与 `screencap` 一致。
2. **frame 600 trace**：15 次 draw。唯一产生像素变化的是 program 22（全屏 quad 采样 fmt21 + fmt114 两张 1024×768 渲染目标，写入另一 RT），`changed 393472 px, mean rgb 0→19.7`；写入最终 RT（backbuffer）的 14 次 draw 全部 `changed nothing`。
3. **frame 1100 trace（自然播放态）**：16 次 draw：
   - 9 次 3D/UI 场景 draw（programs 15/12/14/13/11/9，含 150/162 顶点网格、DXT1/DXT5 纹理、FVF 混合顶点）全部 **`samples passed: NONE (error 0000)`**，无 GL 错误但不产生任何片元。
   - 3 次 program 4 全屏纯色 quad 通过但输出为 `(0,0,0,1)`，不改变画面。
   - 最后一次 **program 2：prim 5 strip 4 顶点，采样 `s0=1x1/21`（白）、`s1=1280x736/50`、`s2=768x384/50`、`s3=768x384/50`** —— `samples passed: yes`，`changed 398571 px, mean rgb 0→3.1`；最终呈现 `r[0,0] g[0,0] b[0,0.0902] a[0,1]`、均值 B≈2.5/255。**这就是屏幕上那层暗蓝渐变的来源。**
4. **影片平面纹理（frame 1100，`VOID_TRACE_ALLTEX2` 转储）**：
   - Y 平面 1280×736：灰度，数值 16..238，**均值 226.9（几乎全白）**，底部约 40 行黑带（见 `evidence/round10/movie_plane_Y_frame1100.png`）。
   - U/V 平面 768×384：126..131 / 125..130，均值 128（近乎平坦的色度噪声）。
5. **movie pixel shader（完整源码已转储 `evidence/round10/ps_2_movie_yuv.glsl`）**：标准 BT.601 有限范围 YUV→RGB：
   `Y'=Y-0.0625; U'=U-0.5; V'=V-0.5; R=1.164Y'+1.596V'; G=1.164Y'-0.3918U'-0.813V'; B=1.164Y'+2.017U'`，
   随后 `ps_r0 = ps_rgb * ps_v0`（`ps_v0` = 顶点 COLOR 插值），再乘 `texture(s0)`（1×1 白色）。
   顶点声明：`POSITION t2(FLOAT3)@0，COLOR t8(UBYTE4N)@12，TEXCOORD0 t1(FLOAT2)@16`。
6. 强制 `VOID_DEBUG_NOALPHA=1 + NODEPTH=1 + NOCULL=1` 重新运行：各帧仍为近黑（frame 200 max B=4，400/600 全零），排除 alpha test/深度/背面剔除作为唯一原因。

### 推断（下一轮验证顺序）
- 按 shader 数学，Y≈0.93、U≈V≈128 应输出接近白色（~0.9）；实测输出仅蓝色 ≤0.09 → **乘积因子 `ps_v0`（顶点色）极可能被错误解码（通道/归一化问题）或游戏确实把 quad 顶点色设为暗蓝渐隐**。下一步：在 trace 中转储该 quad 的顶点字节/颜色属性、或用实验环境变量强制 `ps_v0=(1,1,1,1)` 验证；同时核对宿主对 `D3DDECLTYPE_UBYTE4N` COLOR 属性的绑定（归一化、通道顺序、D3DCOLOR 打包差异）。
- Y 平面“几乎全白+底部黑带”不像真实影片内容（或为片头白场/解码未真正写入）；需在帧间多次转储 Y 平面看是否随时间变化，或检查影片解码器是否因缺少某 API/指令而未产出真实帧。
- 9 次场景/网格 draw 全部零采样需单独排查（顶点缓冲上传、顶点属性布局、VS 输出裁剪、或本就在影片下方不可见）。

## 本轮新增/修改
- `work/android/java/io/github/ds2port/GameActivity.java`：VK 映射 + `nativeKey` 转发（同时声明 `nativeButton/nativePointer` 备用）。
- `ext/android-win32-d3d9-host/host/network.c`：WSARecvFrom/WSARecv/WSASend/WSASendTo/WSAGetOverlappedResult。
- `ext/android-win32-d3d9-host/host/d3d9_gl.c`：`VOID_TRACE_ALLTEX2` 转储 stage1–3 纹理。
- `ext/android-win32-d3d9-host/host/d3d9_shader.c`：`VOID_DUMP_SHADERS` 输出完整 VS/PS GLSL。
- 工具：`tools/patch_network_overlapped.py`。
- 调试环境变量说明见上（env.txt 调试后已从设备删除，`frames/` 已清理）。

## 交付
- APK：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,793,883 B**，SHA-256 `c9c782c4e57801fe124b240287c0ed8300b5ee0cf24df11be9980a827c23a203`
- 证据目录 `evidence/round10/`：host_trace_frame1100.txt、ps_2_movie_yuv.glsl、vs_2_movie.glsl、movie_plane_Y_frame1100.png、host_run_after_space.txt、host_run_network_trap.txt、host_run_with_wsa_shims.txt；`evidence/round10_summary.json`；截图 `evidence/r10_a.png`、`evidence/r10_b.png`、`evidence/r10_c.png`（全黑）。

## 设备状态
已 `force-stop io.github.ds2port`，恢复 `BlackActivity`，`deviceLocked=0`；数据目录完好（game/ 9.2 GB 用户数据未动）。
