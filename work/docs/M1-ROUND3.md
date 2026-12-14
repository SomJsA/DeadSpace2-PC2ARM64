# M1 第三轮：入口跑进 CRT 线程初始化，卡在 FLS/TLS 语义

## 两个真正的修复（这轮的主要价值）

1. **PE 映像装载基址错了**。之前把各节复制到 guest 的 `RVA`，而 lifted 代码按绝对 VA（`0x00400000+`）访问。结果所有 `.data/.rdata` 读取都是错的：模块名字符串为空、`GetProcAddress("")`、延迟加载死循环。改成 `g_recomp_mem + 0x00400000 + RVA` 后，`GetModuleHandleW("KERNEL32.DLL")`、`GetProcAddress("EncodePointer"/"FlsAlloc"/...)` 全部拿到真实字符串。
2. **Win32 stdcall 参数弹出**。用 `pcrecomp/tools/pe/stdcall_argc.py` 从本机 32 位导入库解析了 **302/302** 个导入的参数字节数（0 个未知），宿主 stub 返回时执行 `esp += 4 + arg_bytes`（cdecl 为 0，由 lifted caller 自己清）。堆/时间/TLS/消息框等调用的参数不再错位。

## 现在的执行深度

- 入口 `0x01431D5E` 执行 **94 次 guest 调用、94 次导入**。
- 经过：security cookie（`GetSystemTimeAsFileTime`/`GetCurrentProcessId`/`GetCurrentThreadId`/`GetTickCount`/`QueryPerformanceCounter`）→ `GetStartupInfoA` → CRT 堆初始化（`HeapCreate`/`HeapAlloc`）→ `InitializeCriticalSectionAndSpinCount` → `GetModuleFileNameA`/`LoadLibraryA` → 安全指针（`EncodePointer`/`DecodePointer`）→ `TlsAlloc`/`TlsSetValue`/`TlsGetValue` → FLS 解析（`FlsAlloc`/`FlsGetValue`/`FlsSetValue`/`FlsFree`）。
- 结束：CRT 弹出 **R6016 "not enough space for thread data"** → `MessageBoxA` → `CorExitProcess` → `ExitProcess` → 陷阱 `0x0142FC54`（`int3`，真实 Windows 上被 `ExitProcess` 终止、不可达）。

## 具体阻塞（下一轮）

`0x0143CF9B` 的 CRT 线程数据初始化把 **`pfnFlsGetValue` 的 stub 地址**（`0x0E800010`）通过 `TlsSetValue(0, ...)` 当成线程数据存了进去，随后 `TlsGetValue(0)` 返回该地址，CRT 把它当 PTD 解引用，检查失败后报 R6016。

也就是说：FLS/TLS 的回退逻辑、以及 CRT 期望的 PTD 分配语义还没有对齐。需要：
- 明确 `0x0143CF9B` 是 `__acrt_initialize_fiber_local_storage` 还是其它初始化，按 MSVC CRT 的真实行为实现 `FlsAlloc/FlsGetValue/FlsSetValue/FlsFree`（含 callback 参数）与 TLS 回退；
- 让 `_calloc_crt`/PTD 分配返回真实 guest 指针，而不是被函数指针污染；
- 让 `ExitProcess` 作为“终止 guest”信号，不再继续执行到 `int3`。

## 证据

- `evidence/m1_startup_trace_round3.log`：完整 94 次调用/导入序列（含调用者地址）。
- `evidence/m1_execution_round3.json`：统计、修复项、停止原因、下一步。

## 复现

```powershell
python -B work\tools\lift_startup.py
cmake --build work\build\host --config Release --target ds2_startup_host
work\build\host\Release\ds2_startup_host.exe inputs\game\deadspace2.exe work\build\aot\startup_trace.log
```

APK 本轮未改（`ca4e9ee5a3cd0dba11d4e75c852378482a9d3b73cfafe171f3da4447b425c00d`）。
