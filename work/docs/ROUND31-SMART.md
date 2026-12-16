# 0.2.11 安卓智能触控

在 0.2.10 上保留原渲染与存档路径。默认智能，模式按钮循环切换智能、双杆、键盘。智能模式不画两个摇杆，手指在空白处按下时根据左右半屏确定归属，各自保留指针编号。L3、R3、方向键移到顶部。上层按钮保留各自的按下和释放。

左手按落点的相对距离使用 MoveStick 的径向曲线。右手相对位移按屏幕高度归一化，累积至下一次 XInput 轮询，按间隔换算右轴，饱和后不延后补转。没新位移时下次轮询归零，过期超过 150 毫秒的位移丢弃。切换模式、暂停或取消会清空状态。实机游戏帧率会影响灵敏度，未做真机操作标定。

## 离线检查

构建复用 ROUND30-BUILD.md 的原生构建与封装命令，APK 改用 DS2Game-arm64-0.2.11-internal.apk。JDK 21 和 Visual Studio x64 开发人员环境下运行以下检查，不操作手机。

```powershell
python -B work/tests/test_smart.py
javac -encoding UTF-8 -d work/build/stick-tests work/android/java/io/github/ds2port/MoveStick.java work/tests/MoveStickTest.java
java -cp work/build/stick-tests io.github.ds2port.MoveStickTest
cl.exe /nologo /std:c11 work/tests/SwipeTest.c /Fowork/build/SwipeTest.obj /Fework/build/SwipeTest.exe
& ./work/build/SwipeTest.exe
python -B tools/check_apk_data.py deliverables/DS2Game-arm64-0.2.11-internal.apk
```

Java 测试用最小桩替换 Android 视图和事件，执行实际手势处理逻辑，未渲染界面。C 测试覆盖位移合并、静止归零、时间缩放、斜向限幅、超时丢弃及物理右杆优先。实机仅允许启动、菜单和读已有存档查看画面，禁止操纵角色和尝试通关。

## 启动与菜单

0.2.11 签名与原版本一致，覆盖安装后回读校验通过。首轮 84 秒的记录在 evidence/r31-device。title.jpg 的实际内容是启动片头，可以确认左上显示“智能”，没有固定摇杆。single2.jpg 的继续和读取游戏均可用。list.jpg 中 SG002 是主线第 1 章，Zealot，时间 0:38:25。scene.jpg 是等待界面，不代表进入场景。前后环境文件校验一致，游戏已退出，原始 PC 存档从未更改。测试只向空存档目录写入核验过的临时副本，退出后按原哈希移除它。

同一目录内的现役 01 至 04 槽关联 pdlc1_ch01_mng.str。实测读取的是保存于备份目录的 ds_slot_02.deadspace2saved，关联 ds_2.str。PC 源和本地测试副本 SHA-256 为 ddc26ab5e17fdcfc0e07deb1e380ba946ec304ebaaec4642d2cb2e1c7042545c，存档不在 APK 内。

## 2026 年 6 月前的存档

首次菜单验证所用 10 月备份的文件时间较新。按用户追加条件，后续只选 PC 上最后修改时间早于 2026-06-01 的历史副本。E 盘 saves-backup 和 D 盘 FHBackups 保存的 2026-02-17 15:19:12 的 SG002 均与第一轮样本逐字节相同。选用 E 盘备份保留原时间，手机临时档验证到 Unix 时间 1771312752。首轮按图自动定位主菜单受动画影响，在菜单退出，证据为 evidence/r31-feb/uncertain.jpg。

[历史存档目录](../../inputs/save-candidates-pre-20260601/README.md) 内有按内容去重的 38 项候选索引和三个第一章副本。2022 年 12 月 31 日 0:21:42 和 2026 年 2 月 17 日 0:31:40 各为独立的 SG001，2026 年 2 月 17 日 0:38:25 为 SG002。存档仅在本机私有输入目录备份。日期来自 PC 文件的本地最后修改时间。游戏内部章节和累计游玩时间不能证明真实写入日期。

最终读档短测见 [时间线](../../evidence/r31-feb-manual/timeline.txt)。2026-02-17 的 SG002 在 10:23:00 选中。选中约 15 秒后 [after15.jpg](../../evidence/r31-feb-manual/after15.jpg) 显示第一章人物、存档站与蓝色全息图标，左上角为智能布局，两个摇杆均隐藏。未继续操纵角色。10:23:19 停止游戏，确认游戏进程为空、黑屏应用在前台、设备解锁、环境文件未更改、仅删除本次临时副本、存档目录恢复为空。
