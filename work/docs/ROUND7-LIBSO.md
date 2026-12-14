# 第七轮：80,324 函数全量 lift 完成，libds2.so 首次交叉编译成功

## 本轮完成

1. **修正 lift 的元数据根**：`pefile` 改用完整解析（非 `fast_load`），得到 23 个元数据根（导出/重定位/TLS）；重新 lift：
   - **80,324 个函数**（比上轮 +1）
   - 804 个 C 分块，约 715 MB
   - `generated/input/deadspace2.exe`（32,001,536 B，SHA-256 `75e7ee56…`）
   - `report.json` 补齐 `image_sha256`，供 `android-port-build` 校验
2. **生成 `android/game/pe_tables.inc`**（1 个映像、CRC-32 `0x00D444BB`）。
3. **打通 GLES 优先的交叉编译**（NDK 29.0.14206865）：
   - 给 `ext/android-port-build/tools/build_android.py` 加 `PORT_NO_NATIVE=1`：不编译 `d3d9_dxvk.c`/`hlsl_vkd3d.c`/`openal.c`，不链接 DXVK/vkd3d/OpenAL，D3D9 走 `VOID_RENDERER=gles`（MojoShader + GLES3）。
   - 为 Python 3.10 补 `sha()`（`hashlib.file_digest` 在 3.11 才有）。
   - `android/game/game_hlsl_stub.c`：weak 的 `void_hlsl_compile`，D3DXCompileShader 在无 vkd3d 时干净失败。
4. **首次成功构建 `libds2.so`**：
   - 866 个编译单元（804 lift 分块 + host + MojoShader + 游戏层）
   - 目标 `aarch64-linux-android29`
   - **168,131,552 B**，SHA-256 `1ef1bccb37c3ceb1de4a5a0d934c7bfe54d083348b73849d4000749d37574199`
   - 报告标记 `whole_game: NOT YET VERIFIED`（宿主自检项，下一步处理）

## 复现命令

```powershell
$env:ANDROID_NDK_HOME = "D:\AndroidSdkHLEIG\ndk\29.0.14206865"
$env:PORT_NO_NATIVE = "1"
python -B ext\android-port-build\tools\build_android.py --shared --no-call-protocol --jobs 3
```

## 待办（下一轮）

1. 补 `android/app`（Manifest + Java）与 `android/port.json`；用 `build_apk.py` 打出第一个含 `libds2.so` 的 APK。
2. 设备侧准备游戏目录（用户自己的 `deadspace2.exe` + DAT/movies）。
3. 首次启动：记录宿主/CRT/引擎走到哪一步、第一个缺失导入或崩溃点。
4. `whole_game NOT YET VERIFIED` 的原因与处理（宿主对 lift 完整性的检查）。
5. 渲染先走 GLES；音频暂缺（DirectSound 的 AAudio 路径后续接）。

## 证据

- `evidence/port_lift_report.json`、`evidence/port_lift_summary.json`（本轮更新）
- `evidence/port_modules.inc`
- `evidence/port_libds2_sha256.txt`
- `build/android/libds2.json`（构建回执，gitignored）
