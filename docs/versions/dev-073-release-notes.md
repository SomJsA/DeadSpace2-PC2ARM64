## 左上角触控测试

基于 R0.9.3 的双端预发布。应用版本为 0.85.3，Android 构建 77，iOS 构建 33。在设置的「操作方式」中选 **Latter_Brilliant compat**。

- 地面靠近可交互目标时，原左上角滑块显示「交互」或「按住交互」。无目标时上滑近战、下滑踩踏。手指按下时确定本次动作。
- 请实测物品或门的点按、需要蓄力的长按，以及过场提示狂点 A。体感操作待接入。
- 双端触控夹具和 SomJs、DV 回归已通过。这一构建的实机局内反馈仍在收集。

Android 安装 APK。iOS 用 LiveContainer 导入 IPA。测试 ZIP 分别包含安装包和双语指南。

### 已知问题与日志

iOS 可能有回声。iOS 和部分 Android 设备可能出现人物边缘锯齿。复现后回启动器导出日志，再开下一轮。Android 用「导出诊断包 → 保存到下载」，iOS 用「帮助与日志 → 导出诊断」。请附机型、系统版本、章节或存档槽和复现时间。

## Upper-left control test

Synchronized Android and iOS prerelease based on R0.9.3. App version 0.85.3, Android build 77, iOS build 33. Choose **Latter_Brilliant compat** under **Settings → Control Scheme**.

- Near a usable target on the ground, the upper-left control becomes Interact or Hold Interact. With no target, swipe up for melee or down to stomp. Each touch keeps the role assigned on touch-down.
- Please test door or item taps, hold interactions, and cinematic mash-A prompts. Motion controls are pending.
- The touch fixtures passed on both platforms, including SomJs and DV coverage. In-game testing on physical devices is pending for these builds.

Install the Android APK or import the iOS IPA into LiveContainer. Each platform's tester ZIP includes the installer and both guides.

### Known issues and logs

iOS can have audio echo. Character outlines can look jagged on iOS and some Android devices. After reproducing a problem, export logs from the launcher before you start a new session. On Android use **Export diagnostics → Save to Downloads**. On iOS use **Help & Logs → Share Logs**. Include device model, OS version, chapter or save slot, and approximate time.
