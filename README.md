# DeadSpace2-PC2ARM64

《死亡空间 2》PC 版的 ARM64 静态重编译与移动端适配工程。Android 和 iOS 宿主使用离线生成的代码，不需要 JIT。运行时由使用者提供原 PC 游戏数据。项目与单独发行的《死亡空间》手机版区分开来。

[R1.4.0 双端下载 / Android & iOS downloads](https://github.com/SomJsA/DeadSpace2-PC2ARM64/releases/tag/R1.4.0) · [R1.4.0 校验值](docs/versions/R1.4.0.json) · [开发记录与校验值](docs/versions/README.md) · [早期源码历史](docs/history.md) · [版本同步](docs/private-sync.md)

**R1.4.0 正式版**　恢复 Android 举枪时的触屏和体感输入路径，更新双端扩展管理。United ARM 已内置，默认关闭。社区 MOD 与 United 仍在测试，请先备份存档。[完整更新说明](docs/versions/r1.4.0-release-notes.md)

**骁龙 865 花屏或卡顿**　在「游戏设置 → 画面 → 故障排查」先对比系统 GLES + 4 档和 Vulkan + 4 档。出现「正在使用 Vulkan（ANGLE）」才算成功启用。详见[两次短测试](docs/versions/r1.0.5-guide.zh-Hans.md#骁龙-865-先做两次短对比)。

## 上游与致谢

移植采用 Plastiquewind 的通用重编译工具和 Win32／Direct3D 9 兼容层。这些工具和兼容层承接了 phys-winner 的移植工作。项目还使用 pcrecomp、MojoShader，参考并移植了 Wemino 的部分 Marker Patch 功能。对应项目、用途和许可见[上游与第三方致谢](docs/upstream.md)。

代码实现、故障排查和回归测试中使用了 AI 辅助。见 [AI 参与说明](docs/ai-assistance.md)。

## 正版游戏数据与安装

程序本身不包含《死亡空间 2》的游戏数据。请从你自己的正版 PC 游戏拷贝中复制 `game` 目录，目录中应包含 `DS2DAT*.DAT` 和 `movies`。Android 首次安装后，在启动器中点「游戏数据 → 选择原目录」选中这个目录，再点「导入到本机 → 完整导入」并等待校验完成。iOS 将 `game` 放入 LiveContainer 的 DS2 文件夹，或在启动器中选择该目录。

可选的 Severed DLC 使用 [SomJs 改进版 Severed Installer](https://github.com/SomJsA/DS2-Severed-Installer)。仍需先准备你自己的正版本体文件，DLC 安装器不会替代正版游戏拷贝。

本程序依赖受支持正版版本的函数点位和数据布局。学习版、盗版、重打包版或修改过函数点位的游戏可能无法运行，这类拷贝产生的运行错误不在反馈范围内。请反馈时附应用版本、设备、系统、章节、存档槽位和诊断日志。

### Android

安装 ARM64 APK，启动 **DeadSpace2Port**，选择包含 DAT 文件和 `movies` 的 `game` 文件夹。启动器支持导入游戏数据、存档管理、诊断导出、中文和 English 切换。更新时直接覆盖安装同一应用 ID。

**Android 黑屏复测**　确认首页显示 **1.4.0 (208)**，沿用原画质启动。还有声音但画面全黑时，两秒内按两次系统返回，点「导出诊断包」，选本次运行并「保存到下载」。请在再次启动前私下发送 `DS2-log-*.zip`，附机型、系统、时间及黑屏阶段。

**游戏震动**　Android 首页可开关，默认关闭。在「游戏设置 → 震动」调节强度和输出。掌机无震感时试「仅机身」，先测试再保存。

### iOS

将 IPA 导入 LiveContainer，选择已有 DS2 条目进行覆盖。完成后显示 **DeadSpace2Port**。把 `game` 文件夹放入 LiveContainer 的 DS2 数据目录，启动器识别后再开始游戏。帮助页面提供 `Share Logs`，存档管理提供原始存档分享。更新时继续选择同一个 LiveContainer 条目。

## 操作方式

启动器的默认方案是 **SomJs 小巧思**。游戏设置中还提供 **DV 机小巧思**、**Latter_Brilliant compat（测试）**、**双摇杆**和**纯手柄**。

- **SomJs 小巧思**。左侧拖动移动，右侧滑动转视角，点击右侧空白进入瞄准。瞄准后点击开火，长按持续开火。点击弹药数字换弹，点击 RIG 展开背包、指路、暂停和换枪扇形。
- **DV 机小巧思**。使用相同的移动和转视角区域，瞄准后用对应的开火区域操作。RIG 和交互区域支持长按指路、起飞或降落等情景动作。
- **Latter_Brilliant compat（测试）**。左侧移动，右侧转视角，轻点瞄准或开火。地面靠近目标时左上角可点按或按住交互，没有目标时在同一位置上滑近战、下滑踩踏。过场提示连按 A 时反复点左上角 A。
- **双摇杆**。左摇杆移动，右摇杆转视角，配合虚拟手柄按键。
- **纯手柄**。连接实体手柄后隐藏触摸层，使用原生手柄输入。

商店、工作台和背包支持直接点选。存档站用十字键选槽、A 保存或确认、B 取消或退出、Y 打开删除确认。按键文字跟随启动器语言。按键透明度设为 0% 后仍保留触控区域，编辑页面会保持可见。

无重力交互可以选择「跟随地面」或「独立设置」。跟随地面会复用地面四向手势，独立设置允许单独配置飞行中的上、下、左、右。默认长按交互后松开执行起飞或降落。

[Latter_Brilliant compat 中文操作图与交互指南](docs/controls/README.md#中文)

按键 JSON、游戏存档和诊断报告的详细步骤见 [R1.0.5 中文指南](docs/versions/r1.0.5-guide.zh-Hans.md) 和 [R1.0.5 English guide](docs/versions/r1.0.5-guide.en.md)。

## English

**R1.4.0 Official Release** Restored the Android touch and gyro aiming path and updated Extensions on both platforms. United ARM is built in and off by default. Community mods and United are experimental. Back up your saves. [Release notes](docs/versions/r1.4.0-release-notes.md)

**Snapdragon 865 corruption or stuttering** Open **Game settings → Video → Troubleshooting**. Compare System GLES + 4 with Vulkan + 4 and look for **Vulkan (ANGLE) active**. See the [two-run test](docs/versions/r1.0.5-guide.en.md#two-short-tests-for-snapdragon-865).

### Official game data and installation

The app does not include Dead Space 2 game data. Copy the `game` folder from your own official PC copy. It should contain the `DS2DAT*.DAT` files and `movies`. On a fresh Android install, choose **Game data → Select folder** in the launcher, then **Import to device → 完整导入** (full import), and wait for validation. On iOS, place the folder in LiveContainer’s DS2 data directory or choose it from the launcher.

The optional Severed DLC is installed with the [SomJs Severed Installer](https://github.com/SomJsA/DS2-Severed-Installer). You still need your own official base game copy. The installer does not replace the original game files.

The port depends on function locations and data layouts from supported official game builds. Repacked, modified, or non-matching copies can fail during startup. Reports from those copies cannot be used as port regression reports. Include the app version, device, OS, chapter, save slot, and diagnostic report with a supported report.

### Android troubleshooting

**Black screen** Check for **1.4.0 (208)** and keep your existing settings. If you hear audio but have no picture, press Back twice within two seconds. Tap **Export diagnostics**, select that session and tap **Downloads** before starting another game. Send `DS2-log-*.zip` privately with the phone model, OS, time and affected stage.

**Game vibration** The Android home switch defaults to off. Open **Game settings → Rumble** to choose the output and strength. On handhelds try **Device only**, test the pulse and save.

### Controls

**SomJs Compact** is the default. The launcher also provides **DV Compact**, **Latter_Brilliant compat** (test preset), **Twin Sticks**, and **Controller Only**.

- **SomJs Compact** uses the left side for movement and the right side for looking. Tap empty space on the right to aim. Tap to fire, hold to keep firing, tap the ammo number to reload, and tap RIG for inventory, Locator, Pause, and the weapon fan.
- **DV Compact** uses the same movement and camera areas with its own aiming and fire layout. RIG and Interact support contextual long-press actions such as Locator and zero-G take-off or landing.
- **Latter_Brilliant compat** uses free drag to move and look. Tap right to aim or fire. Near a usable ground target, tap or hold the upper-left control to interact. Otherwise swipe up there for melee or down to stomp. Tap the upper-left A repeatedly for mash prompts.
- **Twin Sticks** uses an on-screen left stick for movement and a right stick for the camera.
- **Controller Only** hides the touch overlay and uses a compatible physical controller.

Tap items or nodes directly in the shop, workbench, and inventory. At a save station, use the D-pad to select a slot, A to save or confirm, B to cancel or exit, and Y to open the delete prompt. Touch labels follow the launcher language. A 0% button opacity keeps the hit area active while the editor keeps the button visible.

Zero-G Interact gestures can **Follow ground** or use an **Independent** flight mapping. Follow ground reuses the four ground swipes. Independent lets you set the four flight directions separately. Hold and release Interact to take off or land by default.

### Saves and diagnostics

The Save Manager imports and exports raw `.deadspace2saved` files. Android also supports its annotated ZIP export. Use a raw save when moving between Android and iOS. After an audio, graphics, input, or crash issue, return to the launcher and export the diagnostic report before starting another game.

[Latter_Brilliant compat quick reference and interactive guide](docs/controls/README.md#english)

See the [R1.0.5 English guide](docs/versions/r1.0.5-guide.en.md) and [known issues and log export](docs/versions/r1.0.5-release-notes.md#known-issues-and-diagnostic-reports).
