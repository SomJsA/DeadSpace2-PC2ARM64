# R38 安卓刷新率与高帧率

沿用安卓 17 的独立静态重编译输入、着色器和证书。iOS 单独维护。原始游戏、存档、旧包和系统显示设置均不改。

## 控制路径

- prepare.py 读取 work/r36 模板，生成独立 R38 宿主、设置表和打包代码。旧偏好按键名继续使用。保留 30 帧默认值和原先的快速入口，在全部设置的显示分组和 Marker Patch 页面共享帧率、自动匹配和垂直同步。
- RefreshPlan.java 只比较当前物理尺寸下的模式，允许 59.94 / 89.91 / 119.88。选取能匹配目标的较低整数倍，保留同频当前 ID。无整倍数时请求可用的较高刷新率。支持不足时将本次帧率上限退到硬件允许的菜单档位，不重写持久偏好。使用手机模式尺寸做过滤，渲染尺寸仍由游戏窗口决定。
- RefreshMatch.java 管理窗口模式偏好、Surface 提示、暂停恢复和显示事件。只在游戏活动期间提交请求，未操作系统设置。关闭自动匹配时不发两种请求。运行中的刷新率由系统决定。窗口观察值与应用层实际更新时间可能有差异。
- integrate.py 在 nativeSettings 写入本次快照，让 D3D9 的枚举、当前模式和游戏的 Window.Hz 使用相同虚拟适配器值，避开 30 和 45 Hz 虚拟模式的启动检查失败。垂直同步值用于 Window.VSync、D3D 呈现和 EGL 交换间隔。EGL 按驱动给出的上下限处理，日志记录请求值与返回结果。关闭垂直同步仍使用宿主的帧率上限。
- 参考玩家提供的 MarkerPatch 中 VSyncRefreshRateFix 与 CalculateFpsConstant，将原来乘二的正常计时间隔换算到每帧 1000 / cap 毫秒，其他乘数和零间隔保留。未改音频、过场、物理步进和系统时钟。没有运行 PC DLL。
- alt.py 为 120 帧档制作对照 Java 窗口请求，试包 t2 与 t1 共享 n1 原生库。正式包只沿用选中的一个方案。真实手机的 SF 指标独立读取，详见 evidence/r38/RESULT.md。

## 复建与验证

在 Windows 项目 work/r38 目录执行以下命令。构建标签和交付文件须使用新的空路径，避免覆盖原件。签名由项目既有工具从本地私有目录读取。

```powershell
python -B prepare.py
python -B -c "import pack; pack.android_native('n1')"
python -B pack.py t1 trial
python -B alt.py t2 trial
python -B verify.py --partial
```

正式版本的打包命令由获选试包决定。t1 用 `python -B pack.py final release t1`，t2 用 `python -B alt.py final release t2`。性能及交付核验执行 `python -B verify.py --final`，最后执行 `python -B publish.py`。核验程序只读取已有手机证据。

在项目根使用 JDK 21 和 WSL Debian 执行以下本地单元测试。

```powershell
javac -encoding UTF-8 --release 8 -Xlint:-options -d work/build/r38/check work/r38/TestRefresh.java work/r38/RefreshPlan.java
java -cp work/build/r38/check io.github.ds2port.TestRefresh
wsl.exe -d Debian --cd /mnt/f/DS2-Android-DSH -- gcc -std=gnu11 -O2 -Iwork/build/r38/n1/native work/r38/test.c -lm -o work/build/r38/check/test
wsl.exe -d Debian --cd /mnt/f/DS2-Android-DSH -- ./work/build/r38/check/test
```
