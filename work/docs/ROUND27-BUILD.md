# 0.2.7 内部包重建与验证

在 F:\DS2-Android-DSH 运行。保留本地用户授权数据、generated 中已经完成的离线转换结果、Windows NDK 缓存和原签名材料。不得把输入、生成的游戏代码或密钥加入版本库。下列命令基于本地已准备好的工作区，不能靠一份干净的 git 检出单独生成游戏。

```powershell
$env:ANDROID_NDK_HOME = 'D:\AndroidSdkHLEIG\ndk\29.0.14206865'
$env:PORT_NO_NATIVE = '1'
python -B ext\android-port-build\tools\build_android.py --shared --no-call-protocol --jobs 4
if ($LASTEXITCODE) { throw '游戏库构建失败' }
python -B tools\check_keyname_abi.py
if ($LASTEXITCODE) { throw '清栈检查失败' }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File work\tools\build_game_apk.ps1 -Variant internal
if ($LASTEXITCODE) { throw 'APK 封装或验签失败' }
python -B tools\check_apk_data.py deliverables\DS2Game-arm64-0.2.7-internal.apk
```

生成器将原程序的设置缺省值调整为 1280×720 和字幕开启。已有配置值仍优先。路径经过宿主 UTF-16 转换，保存在应用自己的 AppData 和 Documents 挂载下。默认图形后端为 GLES，保留 VOID_NO_RING=1。输入默认键盘触控，手柄按钮切换 XInput。Lua 调用桥和 Android 缺省值补丁由构建脚本自动验证。若重新从零生成所有 C 文件，另需重做 tools/patch_punpck.py 与 tools/patch_movnti.py 的早期指令处理。切勿在已修复的工作树中直接覆盖原始输入。

真机使用用户指定的 Android 测试会话。版本发生变化时同步调整工作区封装脚本里的版本和证据名，避免覆盖旧包。APK 哈希以每次构建结果为准。离线检查直接读取已回收的日志。

```powershell
python -B tools\check_power_logs.py evidence\r23-device
python -B tools\check_glyph_trace.py evidence\r26-device\logcat.txt
python -B tools\check_glyph_trace.py evidence\r27-device\logcat.txt
```

前者检查边界值拒绝启动及进程退出。后两项检查字体批次的几何，不能代替实机截图核对。0.2.5 旧版作为负样本应失败。
