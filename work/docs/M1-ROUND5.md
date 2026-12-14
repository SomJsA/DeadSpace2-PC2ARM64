# M1 第五轮：修掉两个真 bug，lift 扩到 576 个函数，卡在 CRT 环境初始化（R6009）

## 两个真实修复

1. **guest 堆地址越界**。`kHeapBase = 0x08000000`，但 guest 只分配了 64 MiB（`0x04000000`）；所有 CRT 堆分配返回的指针都在 guest 之外，写堆时崩溃在 ucrtbase。运行时新增 `ds2_aot_init_size()`，主机 harness 分配 **256 MiB**，堆/映像/stub 全部落在 guest 内。
2. **`MEMSET32` 双重偏移**。`rep stosd` 被 lift 成 `MEMSET32((void*)ADDR(edi), ...)`，而宏又做了一次 `ADDR`，把已经加过基址的 host 指针截断成 32 位再加基址 → 写入野地址，崩溃在 ucrtbase 的 memset 里。宏改为直接使用传入的指针。

## 扩大执行范围

- 启动闭包从 **207 → 576** 个函数（`extra_targets.txt` + discovery 模式批量收集缺失目标；`CONFIGURE_DEPENDS` 保证新增分块参与编译）。
- 补齐 x87/原子/SSE 运行时符号：`_fpu_cmp`、`g_st_i64`、`fp_xch`、`sse_cvt_i32`、`void_cmpxchg8b`、`recomp_cas32`、`recomp_xadd32`、`FPU_CMP`、`recomp_eflags_setcf`、`RECOMP_PF`。
- 新增 guest 入口全量追踪（`full` 参数），可看到 `locale → environment → exit` 的真实调用链。

## 现在的执行深度

- 入口 → security cookie → 堆 → 临界区 → 模块路径 → 安全指针 → TLS/FLS → locale（`IsValidCodePage`/`GetCPInfo`，5 轮）→ environment 初始化。
- **320 次导入、344 次 guest 入口**。
- 结束：CRT 报 **R6009 "not enough space for environment"** → `MessageBoxA` → `CorExitProcess` → `ExitProcess` → `int3 0x0142FC54`。

## 下一轮

- R6009 来自 `_setenvp` 的 `_environ` 分配/环境块解析。已提供 `PATH=C:\`（宽/窄）与双 NUL 结尾仍报错；下一步直接追踪 `_setenvp`/`_calloc_crt`/`HeapAlloc` 的返回值与 CRT 堆契约（HeapAlloc flags、HeapSize、GetProcessHeap 句柄语义）。
- 之后才是 `_initterm` 与 C++ 构造函数；再到游戏 `main`。

## 交付同步

- APK：766,486 B，SHA-256 `6d9908b89bf36f9ee0d2339359233962aa93beaa5028a6b87672a074a64693f9`。
- 真机（OnePlus PJE110）冷启动验证：启动 AOT 4/4；`BlackActivity` 恢复前台；`deviceLocked=0`。
- 主机 keyhash 测试仍 10/10（`guest entries=5010 backedges=320039`）。
- 证据：`evidence/m1_startup_trace_round5.log`、`evidence/m1_execution_round5.json`、`evidence/device_verification.txt`（phase 8）。
