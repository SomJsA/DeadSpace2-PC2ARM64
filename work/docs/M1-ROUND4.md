# M1 第四轮：越过了 R6016，进入 SEH/编码指针初始化

## 本轮修复

`0x144186E`（CRT 的 36 项初始化表循环）在第一次调用 `InitializeCriticalSectionAndSpinCount` 时拿到 **0**，于是走失败分支、弹出 R6016。宿主现在对 `InitializeCriticalSectionAndSpinCount` / `InitializeCriticalSectionEx` 返回 **1**（真实 Win32 语义）。R6016 路径消失。

## 现在的执行深度

- 入口 → CRT → `FlsAlloc/FlsGetValue/FlsSetValue/FlsFree` 全部解析并调用（含 `FlsSetValue(1, 0x08000000)`）。
- 新增进入点追踪（`g_recomp_enter_hook`，只记录关注地址）：`0x0143CF9B` → `0x0142FF1B` → 多次 `0x0143CAD4` → `0x0144186E` → `0x0143CC3B`（旧 R6016 路径，本轮已不再走）。
- 新的停止点：`0xC0000005`，**写** 地址 `0xDD0E005C`，发生在 `0x0143FA38`（SEH prologue 辅助函数）。

## 根因分析

- `0x0143CC78` 是一个带 SEH 的函数，开头 `push 0xC; push scope_table; call 0x143FA38`，随后用 `[ebp+8]` 取参数并在 `[esi+0x5C]` 写值。
- 该函数是被 **`call eax` 惯用法**调用的：`push arg; push encoded_fn; call decode_helper; pop ecx; call eax`。真实 x86 上，`arg` 留在栈上供 `call eax` 使用；当前模型里 decode helper 的返回和 `pop ecx` 之后，参数位置错位，`[ebp+8]` 读到垃圾指针 → 写 `0xDD0E005C`。
- 需要精确建模这个 idiom（decoder 只取自己的参数、`call eax` 前栈上保留业务参数），或识别 CRT 的 `__crt_fast_decode_pointer`/`__acrt_...` 包装并按其契约处理。

## 交付同步

- 运行时新增 `g_recomp_enter_hook`（可为空）后重建 APK：**766,486 B**，SHA-256 `db90c9f4e022181b1d086c4de3ff0374a3b73ed3a0ef61d8d81b196ee743ea50`。
- 真机（OnePlus PJE110）force-stop + 冷启动验证：启动 AOT **4/4**（guest_entries=8、backedges=226）；`BlackActivity` 已恢复前台；`deviceLocked=0`。
- 证据：`evidence/m1_startup_trace_round4.log`、`evidence/m1_execution_round4.json`、`evidence/device_verification.txt`（phase 7）。

## 下一轮

1. 修 encoded-pointer 调用 idiom 的栈/参数模型。
2. 检查 `0x143FA38` 是否被错误地当成独立函数（边界问题），必要时按目录重切。
3. 目标仍是越过 SEH/编码指针初始化，进入 `_initterm` 与 C++ 构造函数。
