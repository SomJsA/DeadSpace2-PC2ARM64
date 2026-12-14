# 第六轮：战略转向——采用上游 Win32/D3D9 兼容宿主

## 发现

`reference/x86-recomp-lifter` 的 README 指向同一位作者的两个公开仓库：

- **android-win32-d3d9-host**（GPL-3.0）：Android ARM64 的 Win32 / Direct3D 9 兼容宿主，包含 kernel32、user32、gdi32、advapi32、ole32/COM、Winsock、DInput8、XInput、DirectSound（OpenAL Soft）、D3D9（Vulkan/DXVK 或 GLES/MojoShader）、D3DX、crypt32、setupapi、imm32、PE 加载器、SEH、线程同步，以及完整的 32 位机器模型 `runtime/recomp_types.h`（含 x87 窗口、调用协议、CPUID 表）。
- **android-port-build**：把 lift 出的 C、游戏层和宿主编成 `lib<game>.so` 并打包签名 APK 的共享工具。
- **BatmanArkhamCityRecomp**：同一套工具的第一个完整用户，可作为移植流程的参照（lift 驱动、`port_game.h`、`game.c`、`build.json`、`pe_tables.inc`、`modules.inc`、launcher 配置）。

这正好补上我们前五轮手写运行时 + Win32 stub 的短板（标志位/x87/编码指针/CRT 语义、D3D9/DSound/DInput 全缺）。

## 决定

放弃继续手写宿主，改为**采用上游宿主 + 完整 lift**：

1. 以 `ext/` 内联 pinned 副本（GPL 源随仓库保存，满足 GPL 分发要求），保留 commit 记录在 `ext/README.md`。
2. 用 `tools/lift_deadspace.py` 把 `deadspace2.exe` 的**全部**目录函数（80,147 个起点 + 重定位/导出/TLS 元数据根）lift 成 `generated/`（本轮已在后台开始，进度日志 `work/build/lift_deadspace.log`）。
3. 按 Batman 的结构建立 `config/modules.json`、`android/game/{port_game.h,game.c,build.json}`，随后生成 `pe_tables.inc`、`android/app` 与 launcher 配置。
4. 用 `ext/android-port-build/tools/build_android.py` 交叉编译 ARM64（先 GLES/MojoShader 路径，DXVK/Turnip 后置），装到 OnePlus 上迭代。

## 本轮已完成

- 克隆并内联 6 个上游仓库到 `ext/`（21 MB 源码），记录 pinned commit 与许可证。
- `config/modules.json`（deadspace2 模块、基址 0x400000、SHA-256 校验）、`config/deadspace2.functions.json`（80,147 个函数起点，由 `tools/make_catalog.py` 生成）。
- `tools/lift_deadspace.py`：pefile 元数据根 + 目录起点 → `collect_functions` → `emit_functions`/`emit_dispatch`/`modules.inc`。
- 小规模试跑：2,000 个起点 → 12,362 个函数、70 MB C、26 秒 emit，说明管线可行。
- 全量 lift 已在后台运行（80,147 起点，解码/发射分阶段打印）。
- `android/game/port_game.h`、`game.c`、`build.json` 骨架（DS2 标识、存储路径、空表）。

## 全量 lift 结果（本轮完成）

- **80,323 个函数**、**7,180,184 条指令**、804 个 C 分块、**715.4 MB** 生成 C（约 10 分钟完成）。
- 808 个函数含显式陷阱（`int3` 等断言路径）；18 个目录条目被解码器拒绝。
- `generated/modules.inc` 与 `generated/dispatch.c` 已生成；`evidence/port_lift_report.json`、`port_lift_summary.json` 记录统计。
- 注意：`lift_deadspace.py` 用 `fast_load=True` 打开 pefile，导致 metadata roots=0；下一轮改为完整解析后重 lift，补上 vtable/TLS/导出根。

## 风险与待办

- **全量 lift 规模**：预计 4–6 万个函数、数百 MB C；NDK 编译时间和内存是下一个瓶颈（`optnone_default` 已按参照设为 12000 行）。
- **原生依赖**：DXVK/Turnip/vkd3d/OpenAL 需要按 `android-port-native-libs` 构建（需要 Vulkan SDK、meson 等）；先走宿主自带的 GLES/MojoShader 路径可绕过 DXVK。
- **EXE 来源**：宿主在运行时从玩家安装目录读取 `deadspace2.exe`（作为数据映像），APK 不携带；DAT/movies 同样从该目录读取。
- **GPL 合规**：`ext/` 已保存对应源码与许可证；对外分发 APK 时需同时提供本仓库源码。
- 旧的手写 harness/证据保留为调试工具（`work/aot`、`evidence/m1_*`），不影响新路线。

## 下一轮

1. 等全量 lift 完成，检查 rejects、把 `generated/` 接上 `android-port-build` 的编译（先 `--shared` 出 `libds2.so`）。
2. 生成 `pe_tables.inc`（`make_pe_tables.py`），补齐 `android/app` 与 `android/port.json`。
3. 在设备上放好 `deadspace2.exe`（用户自有）与 DAT/movies，第一次启动宿主，记录第一个缺失导入/崩溃点。
