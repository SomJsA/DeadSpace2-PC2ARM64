# DeadSpace2-PC2ARM64

《死亡空间 2》PC 版的 ARM64 静态重编译与移动端适配工程。Android 和 iOS 宿主使用离线生成的代码，不需要 JIT。运行时由使用者提供原 PC 游戏数据。项目与单独发行的《死亡空间》手机版区分开来。

[开发记录与校验值](docs/versions/README.md) · [早期源码历史](docs/history.md) · [私有同步](docs/private-sync.md)

## 上游与致谢

移植采用 Plastiquewind 的通用重编译工具和 Win32／Direct3D 9 兼容层。这些工具和兼容层承接了 phys-winner 的移植工作。项目还使用 pcrecomp、MojoShader，参考并移植了 Wemino 的部分 Marker Patch 功能。对应项目、用途和许可见[上游与第三方致谢](docs/upstream.md)。

代码实现、故障排查和回归测试中使用了 AI 辅助。见 [AI 参与说明](docs/ai-assistance.md)。

## 版本约定

- 首发测试版使用固定发行名 **R0.9**。双端启动器和安装包的应用版本均为 **0.85**。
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
