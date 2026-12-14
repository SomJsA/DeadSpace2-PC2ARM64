# M1 执行尝试（第二轮）：入口真的跑起来了，但停在 Win32 调用约定

本轮把启动链从“静态可提升”推进到“在宿主里真的执行入口”。不是游戏启动，也不是黑屏截图；是一个可复现的执行器 + 精确的停止原因。

## 已实现

| 组件 | 说明 |
|---|---|
| 32 位运行时模型 | 寄存器全局、平坦 32 位内存（64 MiB）、EFLAGS 打包与谓词（CMP/TEST/CC_*）、ADC/SBB/carry、`recomp_flags_pack/eflags`、SSE 基础（`xmm_ld/st`、`sse_f32`、`SSE_COMI`）、`CPUID` 固定表、TIB（`FS_BASE`） |
| 调用模型 | `RECOMP_CALL`/`ICALL` 压入返回地址后分发；lifted callee 用自己的 `ret` 弹出；宿主 stub 由分发器负责弹出 |
| x87 诚实处理 | 2 个函数含内联 `_st[...]` 运算，进入即中止并报告，而不是用 double 精度冒充 80 位 |
| 陷阱处理 | 3 个含 `void_lift_trap` 的函数在调用时打印地址并中止 |
| PE 装载 | 解析节表，把真实 `deadspace2.exe` 的 8 个节按 VA 装入 guest 内存（基址 `0x00400000`） |
| 导入宿主 | 302 个 IAT 槽全部指向 stub；实现 CRT 启动所需的 kernel32（堆/TLS/错误码/时间/标准句柄/GetStartupInfo）、USER32（窗口/消息）、WINMM、VERSION、d3d9 D3DPERF 等；延迟加载用动态 stub |
| 分发表 | 207 个 lifted 函数（`work/build/aot/startup/`，构建期生成，不入 git） |
| 崩溃可见性 | SEH 过滤器打印异常码、宿主地址、当前 guest 函数、最后一个导入 |

## 实际执行结果

`ds2_startup_host.exe inputs\game\deadspace2.exe ...`：

- 入口 `0x01431D5E` 进入并执行；**64 次 guest 调用、62 次导入调用**。
- 依次经过：`GetSystemTimeAsFileTime` → `GetCurrentProcessId` → `GetCurrentThreadId` → `GetTickCount` → `QueryPerformanceCounter`（`__security_init_cookie` 路径）→ `TlsAlloc/TlsSetValue/GetModuleHandleW/GetProcAddress`（延迟加载路径）。
- 停在：`0x0143CB4F` 通过 **0x00000000** 的间接调用。
- 根因：`GetProcAddress` 在延迟加载器里被以**空字符串**查询——不是 API 缺失，而是**栈被拉偏**。PC 代码里 Win32 API 是 stdcall（被调方弹参数），而 lifted caller 不清理参数；宿主 stub 目前只弹了返回地址，没有弹参数，导致后续读到的参数（模块名/函数名指针）错位。
- 已有工具可直接解决：`reference/pcrecomp/tools/pe/stdcall_argc.py` 从本机 32 位导入库的 `_Name@N` 读取每个导入的参数字节数（并区分 cdecl=0）。下一轮把它接进表生成与 stub 弹出逻辑。

## 复现

```powershell
python -B work\tools\lift_startup.py
cmake --build work\build\host --config Release --target ds2_startup_host
work\build\host\Release\ds2_startup_host.exe inputs\game\deadspace2.exe work\build\aot\startup_trace.log
```

证据：`evidence/m1_startup_trace_round2.log`（完整调用/导入序列）、`evidence/m1_execution_round2.json`（统计与停止原因）。

## 对 APK 的影响

- 32 位运行时拆分成了 `recomp_state.cpp`（guest 状态）与 `recomp_core.cpp`（标志/分发/CPUID），与 `aot_runtime.cpp`（资源名哈希适配）一起编入 `libds2core.so`。
- 主机 AOT 测试仍 10/10 通过；APK 重新构建/安装/冷启动通过，启动自检 4/4（`guest_entries=8`，`backedges=226`）。
- 新 APK：762,390 B，`ca4e9ee5a3cd0dba11d4e75c852378482a9d3b73cfafe171f3da4447b425c00d`。

## 下一轮

1. 生成导入参数表（`stdcall_argc.py`），stub 返回时 `esp += 4 + arg_bytes`，重跑直到下一个停止点。
2. 校验内部调用（lifted↔lifted）的参数清理模型：若 caller 不清理，需要确认 callee 是否 `ret N` 或由调用协议补 `esp += N`。
3. 处理 `GetProcAddress` 返回 0 的语义：真实缺失的导出应记录并可配置为“返回失败”，而不是无限重试。
4. 目标：越过延迟加载，进入 `_initterm`/构造函数阶段（M1 判据）。
