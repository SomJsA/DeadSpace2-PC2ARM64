# M1 启动链测量（第一轮）

目标对应路线图 M1（启动链进入引擎）。本轮把“入口 → 直接调用图”的真实规模、可提升性和对外部 Windows 服务的依赖量清楚了，为下一轮实现 CPU 模型/宿主层提供依据。

## 方法

- 用 `reference/x86-recomp-lifter` 的 `BoundedDisassembler` 从 PE 入口 `0x01431D5E` 做有界 BFS（深度 4，最多 600 个函数），记录每个函数的大小、指令数、直接调用、IAT 引用。
- 对每个解码函数跑 checked lift（`CheckedLifter` + `lift_function_linear`），统计陷阱与失败。
- 用 `emit_functions` / `emit_dispatch` 生成 C 模块与分发表（产物在 `work/build/aot/startup/`，按约定不入 git）。
- 工具：`work/tools/startup_probe.py`、`work/tools/lift_startup.py`。

## 结果（可复核）

| 指标 | 值 |
|---|---|
| 入口 | `0x01431D5E`（映像基址 `0x00400000`） |
| 解码函数（深度 ≤4） | **207** |
| 总指令数 | **10,098** |
| 提升成功 | **207/207（无异常）** |
| 含显式陷阱的函数 | 3：`0x00406433`、`0x0142FC3D`、`0x0082BD70` |
| 深度分布 | 0:1，1:17，2:35，3:65，4:89 |
| 纯整数函数（无调用/导入/x87/CPUID/陷阱） | **103** |
| 含间接调用（ICALL）的函数 | 101 |
| 含 x87（`fp_*`）的函数 | 4（共 14 次 x87 操作） |
| 含 CPUID | 2 |

### 依赖的 Windows 服务（按引用次数）

| DLL | 引用函数数 | 说明 |
|---|---:|---|
| KERNEL32 | 99 | 堆/内存、TLS、线程、文件标准句柄、时间、错误码、环境变量 |
| USER32 | 18 | 窗口类/窗口创建、消息循环、`SetWindowsHookExA`、`MessageBoxW` |
| WINMM | 4 | `timeBeginPeriod`/`timeGetTime` 等计时器 |
| VERSION | 3 | 版本信息 |
| ADVAPI32 | 3 | 注册表 |
| d3d9 | 2 | 仅 `D3DPERF_SetOptions` / `D3DPERF_GetStatus`（调试标记），**不是** `Direct3DCreate9` |
| GDI32 | 1 | `GetStockObject` |

结论：启动链在深度 4 内已经走到 **Win32 窗口创建与 CRT 初始化**，图形设备创建尚未出现。因此第一个硬阻塞是 **CPU 模型 + kernel32/USER32 宿主**，不是渲染。

## 运行时需要实现的符号（统计自生成的 C）

`RECOMP_CALL`(490)、`RECOMP_ICALL`(454)、`RECOMP_FLAGS_IN`(944)、`RECOMP_FLAGS_OUT`(266)、`RECOMP_ITAIL`(13)、`RECOMP_ENTER`(207)、`RECOMP_BACKEDGE`(178)、`MEM8/16/32/64`、`SMEM8/32`、`PUSH32`/`POP32`、`SET_LO8/16`、`LO8/16`、`HI8`、`ADDR`、`MEMSET32`、`CPUID`、`fp_push/fp_pop`、标志帮助函数 `recomp_flags_sbb/adc/pack`、`recomp_carry`、`recomp_cond`、`recomp_cond_cf`、`recomp_eflags`、`recomp_xchg`。

难点：`recomp_flags_sbb/adc/carry/cond/pack/eflags` 的契约由 pcrecomp 的 32 位 lifter 定义，仓库里只有 64 位运行时（`runtime/recomp64_cpu/cpu64.h`），没有 32 位版本；需要按 SDM 语义实现并用差分测试验证。x87 需要 80 位扩展精度模型（不能直接用 host `long double` 在 ARM64 上冒充）。

## 发现的问题：函数边界不一致

同一地址在两种解码路径下的“大小”明显不同：

| 地址 | lifter 解码 size | 目录（disasm32）size | 指令数 |
|---|---:|---:|---:|
| `0x0082BD70` | 8,340,698 | 288 | 97 |
| `0x00401A9B` | 330,350 | 5 | 14 |
| `0x00403CB0` | 321,449 | 5 | 14 |
| `0x01431D5E` | 102 条指令 | 10 | 102 |

目录里 `size=5` 却有 14 条指令，说明 `end` 与指令数不是同一口径；而 lifter 的 size 会把远距离尾跳并进来。若直接用 lifter 的 `calls_to` 做闭包，可能把相邻函数/远跳目标混入，影响后续提升的正确性。**下一轮先用 `analysis/catalog` 的调用图做闭包，并对每个函数校验“解码出的指令是否都落在目录区间内”**，再决定提升集合。

## 下一轮计划（按顺序）

1. 用目录调用图重建启动闭包，校验边界；输出 `startup_closure_v2.json`（含每个函数的区间、指令、导入、陷阱）。
2. 实现 32 位 CPU 模型核心（寄存器/内存/标志/调用分发）+ 差分测试（对 pcrecomp 的 Python 模型或手写 SDM 用例）。
3. 实现 kernel32 最小集（堆/TLS/错误码/时间/标准句柄/GetStartupInfoA），把入口跑到 `_initterm`/构造函数阶段。
4. 记录第一个缺失导入/未覆盖指令，作为 M1 的“通过/阻塞”判据。

## 证据文件

- `evidence/m1_startup_probe.json`（207 个函数的完整清单与导入）
- `evidence/m1_function_classes.json`（纯整数/含 x87/CPUID/ICALL 分类）
- `evidence/m1_startup_meta.json`（生成的模块与分发表统计）
