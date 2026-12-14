# 路线图：到第一章可玩场景

目标（当前活动目标）：在 OnePlus PJE110（Android 15 / arm64-v8a）上，让 APK 接替 `deadspace2.exe`，**正常进入《死亡空间2》第一章可玩场景**（反复死亡属正常），**输入用手柄模拟的虚拟按键**。约束不变：无 JIT、离线 AOT、真实读取用户原始数据、不嵌入游戏文件。

现状基线（已核实）：APK 可安装/验签；真机已用**真实 9.9 GB 数据**完成索引与影片校验（4,794 条、39 重键、63/63 VP6）；已有一个真实 PC 叶子函数（`0x007423C0`，资源名→BIGH 键）经 checked lift 在 ARM64 上执行并通过 4/4 真实键定位。

## 为什么不能直接“点开始游戏”

PC 版是 32 位 Windows + D3D9 游戏。要让第一章跑起来，需要同时具备：

1. **整机代码可执行**：23.7 MB `.text`、扫描到 80,147 个函数、302 个 Windows 导入；目前只有 1 个函数进入执行路径。
2. **Win32/CRT 宿主层**：文件、内存、线程/TLS、SEH、时间、注册表、消息循环；以及 MSVC CRT 初始化。
3. **图形**：D3D9 设备/交换链/着色器（D3DX9）/纹理格式/渲染状态 → Android GLES/Vulkan + SurfaceView。
4. **音频**：DSound/WINMM/XAudio 子集 → AAudio/OpenSL。
5. **输入**：XInput/DirectInput → 虚拟手柄（触摸摇杆+按键）且语义一致。
6. **数据与影片**：BIGH 读取（已有）、VP6 播放（可先跳过开场影片）。

这是数月级工程量；本仓库按“可验证里程碑”推进，不以“启动了黑屏/菜单截图”冒充进入场景。

## 工作流 A：整机静态重编译规模化（最高风险）

- 以 PE 入口为种子做调用闭包，产出模块目录（已有 80,147 条 `analysis/catalog/functions.json.gz`）。
- 分批 `emit_functions`（每 100 个函数一个 C 文件），先只覆盖“入口→CRT→main→引擎初始化”的闭包，统计不可提升函数（traps）与 x87/SSE 未覆盖点。
- 用 `call_protocol.py` / `x87_locals.py` 处理调用边界与 x87 栈，保证位级一致。
- 验收：生成的 C 能在主机编译、无 `void_lift_trap` 的启动链函数可独立调用（至少到第一个未实现导入）。

## 工作流 B：最小 Win32/CRT 宿主（Android，先“无窗口”后“有窗口”）

- `kernel32`：`CreateFileA/W`、`ReadFile`、`SetFilePointer`、`CloseHandle`、`VirtualAlloc`、`GetTickCount`、`Sleep`、`CreateThread`、`TlsAlloc`、`InitializeCriticalSection`、`GetModuleHandle`、`GetProcAddress`。
- 文件来源：优先接 SAF `fd`（`/proc/self/fd/N` 或直接 `pread`），其次接导入目录；BIGH 由我们已有核心解析，游戏若自带 BIGH 代码则让它读真实 DAT。
- CRT：`_initterm`、`memcpy/memset`、`_purecall`、SEH（`__try/__except` 表）与 C++ 异常表的最小实现；x87 用 pcrecomp 的 CPU 模型。
- 验收：入口链能跑到“创建窗口/初始化 D3D9”之前，日志给出最后成功函数与第一个缺失导入。

## 工作流 C：图形（先 Null 后真实）

- 阶段 C1：`Direct3DCreate9`/`IDirect3D9::CreateDevice` 返回“空设备”，所有渲染调用成功但不画，交换链 `Present` 计数；用于验证引擎初始化与关卡加载。
- 阶段 C2：D3D9→GLES3 翻译层（参考 `android-win32-d3d9-host` 思路）：设备/纹理/顶点缓冲/状态/着色器（D3DX9 常量表、`D3DXGetShaderConstantTable`）、`Present` 到 `SurfaceView`。
- 验收 C1：到达“第一章地图加载完成”的引擎里程碑（以游戏自身函数/日志为证）；C2：首帧非黑、能识别 HUD。

## 工作流 D：音频与影片

- 音频：先 Null 设备（引擎可初始化），再 AAudio 混音；DSound 缓冲语义与 3D 位置先简化。
- 影片：`movies/en/*.vp6` 为 VP6 容器；开场影片可先返回“播放完成”跳过，第一章进入后再接解码。

## 工作流 E：输入（虚拟手柄）

- 实现 `XInput1_3`（`XInputGetState`）与 `DirectInput8Create` 的虚拟设备：读取屏幕上的虚拟手柄（左摇杆、右摇杆、A/B/X/Y、LB/RB、LT/RT、Start/Back），映射到 XInput 状态位与 DInput 轴/按键。
- 虚拟手柄用 Compose/View 叠加层绘制，支持多点触控；不依赖实体手柄。
- 验收：在 Null 渲染阶段打印游戏读到的输入状态；真实渲染后能移动角色/触发“死亡”。

## 里程碑与判定（不做假启动）

| 里程碑 | 判定证据 |
|---|---|
| M1 启动链进入引擎 | 入口函数序列日志到达已知引擎初始化函数；无缺失导入前不崩溃 |
| M2 D3D9 Null 设备初始化成功 | `CreateDevice` 返回 S_OK 且 `Present` 计数增长 |
| M3 第一章地图加载 | 游戏自身关卡加载函数返回成功；资源读取命中真实 BIGH |
| M4 首帧非黑 | SurfaceView 截图非纯黑，HUD 元素可辨 |
| M5 可操作 | 虚拟手柄输入改变游戏状态（移动/视角/开火） |
| M6 第一章可玩 | 能进入第一章场景并反复死亡重开，截图+日志+操作录屏 |

## 立即下一步（按顺序）

> 第 5 轮修掉 guest 堆越界与 MEMSET32 双重偏移，lift 扩到 576 函数，执行到 CRT 环境初始化并卡在 R6009。详见 `work/docs/M1-ROUND5.md`。\n>\n> 第 4 轮越过 R6016（临界区初始化返回成功），现在卡在 SEH/编码指针调用 idiom；执行到 FlsSetValue 并进入 0x0143CC78。详见 `work/docs/M1-ROUND4.md`。\n>\n> 第 3 轮修复了 PE 装载基址与 Win32 stdcall 参数弹出，入口执行到 94 次调用后卡在 CRT 线程数据初始化（R6016）。详见 `work/docs/M1-ROUND3.md`。\n>\n> 第 2 轮已让入口在宿主里执行：64 次 guest 调用、62 次导入，停在 stdcall 参数弹出未建模（`0x0143CB4F` → 0x0）。详见 `work/docs/M1-EXECUTION.md`。\n>\n> 第 1 轮已完成启动链测量：207 个函数、10,098 条指令、lift 207/207、3 个陷阱；依赖以 KERNEL32(99)/USER32(18) 为主，深度 4 内未出现 Direct3DCreate9。详见 `work/docs/M1-STARTUP-CHAIN.md` 与 `evidence/m1_*.json`。

1. 写“启动链提升”驱动：从 PE 入口闭包收集前 N 个函数，统计 traps 与导入依赖，产物落 `work/build/aot/startup/`。
2. 实现最小 kernel32 宿主 + 无窗口 harness，把启动链跑到第一个缺失导入并记录。
3. 引入 Null D3D9 设备，继续推进到引擎初始化。
4. 逐步替换 Null 为真实 GLES 渲染，再处理第一章资源加载。
5. 虚拟手柄叠加层 + XInput/DInput 映射。

## 已知阻塞/风险

- 80,147 函数全量提升的生成 C 体量与编译时间；需要分模块、增量编译。
- MSVC CRT/SEH/TLS 与游戏自研内存分配器（EA STL）兼容性。
- D3D9 着色器（D3DX9 汇编）到 GLES 的翻译工作量与正确性。
- 第一章场景对物理/音频/脚本的依赖；缺失会导致加载失败而非“黑屏”。
- 测试机锁屏由 `org.somjs.dsl.oledidle` 替代，锁屏后无法自动解锁：测试期间必须保持唤醒（USB 供电 + stay_on + KEEP_SCREEN_ON），操作完成后恢复 BlackActivity，禁止 `KEYCODE_SLEEP/POWER/reboot`。
