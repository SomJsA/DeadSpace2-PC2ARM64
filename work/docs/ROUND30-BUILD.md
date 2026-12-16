# 0.2.10 内部包重建与验证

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
python -B tools\check_apk_data.py deliverables\DS2Game-arm64-0.2.10-internal.apk
```

生成器将原程序的设置缺省值调整为 1280×720 和字幕开启。已有配置值仍优先。路径经过宿主 UTF-16 转换，保存在应用自己的 AppData 和 Documents 挂载下。默认图形后端为 GLES，保留 VOID_NO_RING=1。输入默认使用 XInput 虚拟手柄，左杆按行程自动按下和松开 LB。Lua 调用桥和 Android 缺省值补丁由构建脚本自动验证。若重新从零生成所有 C 文件，另需重做 tools/patch_punpck.py 与 tools/patch_movnti.py 的早期指令处理。切勿在已修复的工作树中直接覆盖原始输入。

真机使用用户指定的 Android 测试会话。版本发生变化时同步调整工作区封装脚本里的版本和证据名，避免覆盖旧包。APK 哈希以每次构建结果为准。离线检查直接读取已回收的日志。

```powershell
python -B tools\check_power_logs.py evidence\r23-device
python -B tools\check_glyph_trace.py evidence\r26-device\logcat.txt
python -B tools\check_glyph_trace.py evidence\r27-device\logcat.txt
```


本次还可以回放触控状态、字体绘制和标题图层的单帧采样证据。第 600 帧要在标题按键提示出现时抓取。诊断只在测试时临时启用 VOID_TRACE_FRAME=600 和 VOID_TRACE_RAWVERT=1。0.2.9 标题用作负样本，0.2.8 主菜单用作完整摇杆事件样本。

```powershell
python -B tools/check_glyph_trace.py evidence/r30-device/logcat.txt
python -B tools/check_pad_trace.py evidence/r28-device/logcat.txt evidence/r30-device/logcat.txt
python -B tools/check_sprite_trace.py evidence/r30-device/ds2.log
python -B work/tools/make_render_report.py
```

摇杆行程算法可在本地 JDK 21 独立运行。结构体参数测试使用 Visual Studio x64 开发人员命令行的 cl.exe 和本地原始数据。测试输出仅进入 work/build。

```powershell
javac -encoding UTF-8 -d work/build/stick-tests work/android/java/io/github/ds2port/MoveStick.java work/tests/MoveStickTest.java
java -cp work/build/stick-tests io.github.ds2port.MoveStickTest
python -B work/tests/test_ctab.py
```

## 双指回归

`work/tests/ChaseTurn.java` 仅供测试，未打入 APK。通过 Android SDK 自带的 UI Automator 向当前游戏画面的两个摇杆发送多点触摸，未写入游戏状态。测试程序检查前台包名和横屏布局。实际设备操作仍由用户指定的安卓协调会话安排。可在 Windows 按以下步骤重建测试工具。

```powershell
$sdk='D:\AndroidSdkHLEIG'; $env:JAVA_HOME='C:\Program Files\Microsoft\jdk-21.0.12.101-hotspot'; $jdk=$env:JAVA_HOME+'\bin'; $platform="$sdk\platforms\android-35"; $android="$platform\android.jar"; $ui="$platform\uiautomator.jar"; $bt="$sdk\build-tools\35.0.0"; $cp="$ui;$android"
$dest="work\build\chase-test"
New-Item -ItemType Directory -Path "$dest\classes" -Force |Out-Null
& "$jdk\javac.exe" -encoding UTF-8 --release 8 -Xlint:-options -cp "$cp;$platform\optional\android.test.base.jar" -d "$dest\classes" work\tests\ChaseTurn.java
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$jdk\jar.exe" cf "$dest\input.jar" -C "$dest\classes" .
& "$bt\d8.bat" --lib $android --lib $ui --lib "$platform\optional\android.test.base.jar" --min-api 29 --output "$dest\DS2Turn.jar" "$dest\input.jar"
if($LASTEXITCODE){exit $LASTEXITCODE}
& "$jdk\jar.exe" tf "$dest\DS2Turn.jar"
Get-FileHash "$dest\DS2Turn.jar" |Select-Object -ExpandProperty Hash
```

`plan` 的每段分别是采样步数、左杆相对前方的偏转角度、右杆水平百分比，用逗号分隔。负值向左，左杆角度 999 表示回中，各段以底线隔开。实际输入时长要按照测试日志的 elapsedMs 核对。菜单实测 110 步用时 1875 毫秒，不能将这个数字当作所有关卡的固定时间。首次校准时系统默认测试运行器找不到 android.test.RepetitiveTest，测试主体并未执行。后续 probe 补充设备自带的 android.test.base.jar 和 android.test.runner.jar 后运行成功。实际脚本和日志在 evidence/r30-turn。
