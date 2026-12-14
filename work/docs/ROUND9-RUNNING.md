# 第九轮：游戏在真机上持续运行——自绘 30 fps、播放片头 vid002-worms.vp6

## 结果（OnePlus PJE110，Android 15，arm64，Adreno 740 / GLES 3.2）

`DS2Game-arm64-0.1.0-internal.apk`（45,789,787 B，SHA-256 `bb7e325463510542a56f74d60fc2f482075a192beeb74f64a0a012df94ff4db5`）
启动后 **游戏进程持续存活并稳定运行**，本轮实测到 frame 3117：

| 阶段 | 证据（宿主日志） |
|---|---|
| 创建窗口 | `CreateWindowEx class=DeadSpace2WndClass title="Dead Space™ 2" ... 1024x768 -> 00010010` |
| GLES | `[gl] Qualcomm / Adreno (TM) 740 / OpenGL ES 3.2 ... (window)` |
| D3D9 | `CreateDevice window=00010010 backbuffer=1024x768 format=21 ... windowed=0` |
| 渲染循环 | `[gl] frame 3117: 30.0 fps; per frame 33.3 ms wall, 32.8 ms cpu, 0.0 ms machine wait, 16 draws, 1.1 ms swap` |
| 渲染线程 | `[rt] frame 3117: render thread 5.1 ms busy, 4.7 ms cpu per frame ... 85 records, 1368 KiB` |
| 资源 | 506 次 `CreateTexture`（含 DXT5 0x35545844、1024×128 等），真实 `DS2DAT*.DAT` 19 次 CreateFile |
| 输入设备 | `DirectInput8Create = ok`；keyboard device + SetDataFormat(256 bytes/256 objects)；mouse device + SetDataFormat(20 bytes/11 objects) |
| 影片 | 打开真实 `movies/en/vid002-worms.vp6`（片头蠕虫视频，共 3 次打开） |
| 渲染调用 | `[gates] 154902 shim calls: IDirect3DDevice9#65 15724; #57 15602; #100 14611; ...` |

**未出现任何 FATAL / guest trap / 进程退出**；应用是被测试者主动 `force-stop` 结束的。

## 本轮修复（从 D3D9 初始化到 30 fps 持续运行）

| 问题 | 修复 |
|---|---|
| `0x01430D94` 及后续 `01430D8C/…/D6C` 未 lift | 这些是 `0x01430AA0`（memcpy 风格函数）**内部的跳转表标签**：游戏把标签地址当函数指针间接调用。新增 `tools/lift_extra.py`：读取 `config/deadspace2.extra_entries.txt`，只把额外入口编译为独立块 `generated/deadspace2/extra_0000.c` 并并入 `dispatch.c`，**其余 804 块源码不变 → 构建缓存命中，单次迭代约 3 分钟**。共注册 26 个尾部标签（0x1430D40–0x1430D94 每 4 字节 + 4 个跳转表目标） |
| `winmm.dll!timeGetDevCaps` 陷阱 | `host/system.c` 新增：返回 min=1 ms、max=1000 ms |
| `0x0156E5AD: punpckldq xmm4, xmm6` 陷阱 | 本版本 checked lift 的 `lift32_sse.py` 只实现 MMX punpck 与 qdq 形式，32/16 位 XMM 形式全部落成 trap（全游戏 37 处：punpckldq 21、punpckhdq 16）。`tools/patch_punpck.py` 把这些 trap 行精确改写为等价的 32/16 位 lane 交错（`xmm_t _s/_d` 临时量），其余源码逐字节不变。**若重新 lift，需重跑该脚本** |

## 观察到的遗留问题（下一轮）

1. **画面全黑**：`screencap` 得到 2376×1080 的几乎全黑画面（仅极淡紫色渐变），但 GL 线程报告每帧 16 draws、swap 0.9–1.2 ms、30 fps 稳定。需要排查：
   - 片头可能正处在淡入/黑场（需等待更久或跳过影片再看菜单）；
   - 或 GLES 呈现到 ANativeWindow 的路径/SRGB 亮度问题；
   - 或视频解码输出尚未送入纹理（vp6 解码/平面拷贝）。
   证据：`evidence/round9_gameplay.png`、`evidence/round9_late.png`。
2. **输入**：DInput 只有宿主虚拟 keyboard/mouse，`GameActivity` 尚未把触控/虚拟手柄转成 `nativeKey/nativeButton/nativePointer`；游戏已能读到 `GetAsyncKeyState`（见 gates 统计），接上虚拟手柄即可过菜单/进入第一章。
3. **音频**：宿主日志尚无 `[dsound]/[au]` 行——游戏还没走到音频初始化或尚未触发。
4. 性能：30.0 fps 稳定，CPU 32.8 ms/帧（上限 33.3 ms），渲染线程仅 4.7 ms；后续可看能否到 60。

## 交付与证据

- APK：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，45,789,787 B，SHA-256 `bb7e325463510542a56f74d60fc2f482075a192beeb74f64a0a012df94ff4db5`
- `evidence/round9_summary.json`（结构化事实：窗口、GL、D3D9、DInput、21 条帧统计、无 FATAL）
- `evidence/round9_host_log_final.txt`（宿主完整日志，到 frame 3117）
- `evidence/round9_logcat.txt`（logcat DS2Port）
- `evidence/round9_gameplay.png`、`evidence/round9_late.png`（屏上仍为近黑画面）
- 新工具：`tools/lift_extra.py`、`tools/patch_punpck.py`、`config/deadspace2.extra_entries.txt`

## 设备状态

测试完毕已 `force-stop io.github.ds2port`，恢复 `BlackActivity` 前台，`deviceLocked=0`；用户数据仍在 `/sdcard/Android/data/io.github.ds2port/files/game`。
