# DeadSpace2-PC2ARM64

《死亡空间 2》PC 版的 ARM64 静态重编译与移动端适配工程。Android 和 iOS 宿主使用离线生成的代码，不需要 JIT。运行时由使用者提供原 PC 游戏数据。项目与单独发行的《死亡空间》手机版区分开来。

[开发记录与校验值](docs/versions/README.md) · [早期源码历史](docs/history.md) · [私有同步](docs/private-sync.md)

## 上游与致谢

移植采用 Plastiquewind 的通用重编译工具和 Win32／Direct3D 9 兼容层。这些工具和兼容层承接了 phys-winner 的移植工作。项目还使用 pcrecomp、MojoShader，参考并移植了 Wemino 的部分 Marker Patch 功能。对应项目、用途和许可见[上游与第三方致谢](docs/upstream.md)。

代码实现、故障排查和回归测试中使用了 AI 辅助。见 [AI 参与说明](docs/ai-assistance.md)。

## 正版游戏数据与安装

程序本身不包含《死亡空间 2》的游戏数据。请从你自己的正版 PC 游戏拷贝中复制 `game` 目录，目录中应包含 `DS2DAT*.DAT` 和 `movies`。Android 启动器中选择这个目录，或使用「导入到本机」后等待校验完成。iOS 将 `game` 放入 LiveContainer 的 DS2 文件夹，或在启动器中选择该目录。

可选的 Severed DLC 使用 [SomJs 改进版 Severed Installer](https://github.com/SomJsA/DS2-Severed-Installer)。仍需先准备你自己的正版本体文件，DLC 安装器不会替代正版游戏拷贝。

本程序依赖受支持正版版本的函数点位和数据布局。学习版、盗版、重打包版或修改过函数点位的游戏可能无法运行，这类拷贝产生的运行错误不在反馈范围内。请反馈时附应用版本、设备、系统、章节、存档槽位和诊断日志。

### Android

安装 ARM64 APK，启动 **DS2 Android**，选择包含 DAT 文件和 `movies` 的 `game` 文件夹。启动器支持导入游戏数据、存档管理、诊断导出、中文和 English 切换。更新时直接覆盖安装同一应用 ID。

### iOS

将 IPA 导入 LiveContainer，选择已有的 **DS2 iOS** 条目进行覆盖。把 `game` 文件夹放入 LiveContainer 的 DS2 数据目录，启动器识别后再开始游戏。帮助页面提供 `Share Logs`，存档管理提供原始存档分享。更新时继续选择同一个 LiveContainer 条目。

## 操作方式

启动器的默认方案是 **SomJs 小巧思**。游戏设置中还提供 **DV 机小巧思**、**双摇杆** 和 **纯手柄**。

- **SomJs 小巧思**。左侧拖动移动，右侧滑动转视角，点击右侧空白进入瞄准。瞄准后点击开火，长按持续开火。点击弹药数字换弹，点击 RIG 展开背包、指路、暂停和换枪扇形。
- **DV 机小巧思**。使用相同的移动和转视角区域，瞄准后用对应的开火区域操作。RIG 和交互区域支持长按指路、起飞或降落等情景动作。
- **双摇杆**。左摇杆移动，右摇杆转视角，配合虚拟手柄按键。
- **纯手柄**。连接实体手柄后隐藏触摸层，使用原生手柄输入。

商店、工作台、背包和存档站使用十字键、确认、取消和直接点选。按键文字跟随启动器语言。按键透明度设为 0% 后仍保留触控区域，编辑页面会保持可见。

无重力交互可以选择「跟随地面」或「独立设置」。跟随地面会复用地面四向手势，独立设置允许单独配置飞行中的上、下、左、右。默认长按交互后松开执行起飞或降落。

按键 JSON、游戏存档和诊断报告的详细步骤见 [R0.85 中文指南](docs/versions/r0.85-guide.zh-Hans.md) 和 [R0.85 English guide](docs/versions/r0.85-guide.en.md)。

## Importing game data and saves

Use your own official PC game files. On Android choose the `game` folder in the launcher and wait for validation. On iOS copy the same folder into LiveContainer’s DS2 data directory and select it from the launcher.

The Save Manager imports and exports raw `.deadspace2saved` files. Android also supports its own annotated ZIP export. Use a raw save when moving between Android and iOS. Export diagnostics after returning to the launcher and before starting another game.

## 版本约定

- 正式发行使用固定发行名 **R0.85**。双端启动器和安装包的应用版本均为 **0.85**。
- 每个发行版本必须同时包含 Android APK、iOS IPA、双端测试包、中文指南、英文指南和校验文件。只更新单个平台不构成完整发行。
- 开发记录使用 `dev-020` 这样的编号。只做分析或实测的轮次会标出复用的安装包。
- 历史安装包记录保留实际的 `0.2.x-internal` 版本名及 Android versionCode。首批补录的末项是 [dev-044](docs/versions/dev-044.json)，对应 `0.2.21-internal`（23）。
- `R` 前缀预留给项目所有者确定的正式版。开发记录和测试包均不自动取得正式版编号。
- iOS 独立出包。Android 版本更新时同步源码和开发记录，不自动构建或分发 iOS。

## 工程目录

| 位置 | 内容 |
| --- | --- |
| `android/game`、`config` | 移植入口、模块配置和手工补充的入口信息 |
| `ext` | 宿主、翻译工具、依赖的源码和上游许可 |
| `tools`、`work/tools` | 构建、适配、检查和仓库同步脚本 |
| `work/android`、`work/ios` | 两端的基础宿主和启动器 |
| `work/r*`、`work/tests`、`work/docs` | 各阶段的增量源码、探针、测试和说明。原有路径供历史脚本引用 |

## 范围和复现限制

Git 历史收录经筛选的源码、许可、工具、说明和版本校验值。经核验的安装包和测试指南通过同一私有仓库的 Releases 分发。原版游戏、游戏数据、生成的源码与数据表、签名材料、存档和设备原始证据保存在本地。

干净检出不包含完整的构建输入。增量打包需要本地的合法游戏副本、前序产物、平台工具链及各自的签名环境。使用第三方组件时需遵守随附的许可和致谢。
