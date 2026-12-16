# R44 · 存档初始化与验证方法

[0.2.21 交付](../../deliverables/README-R44.md) · [验证记录](../../evidence/r44/RESULT.md)

## 问题与修复

历史实机首次放档在安装后由调试脚本创建了 EA Games 和 Dead Space 2。随后有旧档的读写测试一直复用已有目录。旧版原生挂载代码只创建 Documents，预建的 AppData/Local/EA Games/Dead Space 2 供设置使用，不是存档目录。新建槽的文件写入使用系统的 open 和 O_CREAT，缺失的父级不会由该调用补齐。

`package44.py` 先通过 R43 配方重建 Java 树并逐件比对已发布 w4，再更新标题和 GameActivity，加入 SaveStorage。启动时先保留原有电池、温度和数据检查，再拿 GameFiles 选中目录的父目录作为应用存储根。该值同时传给原生入口和存档检查。检查发生在加载游戏库之前，直接启动 GameActivity 也经过相同入口。

- 依次准备 Documents、EA Games、Dead Space 2，兼容后两级已有的大小写差异。保留已有存档，同名文件、链接或歧义会触发提示。不会遍历或重写存档内容。
- 单槽按已观察到的 420,288 字节估算，已知剩余空间不足时提示。另用唯一的非存档临时文件实际写入一个字节并回读，即使失败也尝试清理。检查无法保证长时间游玩后空间仍然充足。
- 异常时显示重试、返回和仍然启动选项。检查通过时系统日志出现 `[save44] directory ready created=N probe=ok`，N 为本次新建的目录层数。游戏退出后再启动会重新检查。
- 两个原生库、Wi-Fi 页面、设置、声明、图标及资源表沿用 W4，未额外申请存储权限。APK 中无测试类与样本存档。仅 Android，iOS 未改。

## 复核与重建

在本目录执行。JDK、Android SDK 和签名材料使用项目既有配置，不要拷贝至交付目录。保留 R43 W4 编译目录、R41 生成配方及 0.2.20 已签名 APK。

1. `python -B check_storage.py` 用临时目录验证缺层级、已有槽、同名冲突、重复进入和并发检查。
2. `python -B package44.py final --verify` 复核已有包。重建时使用 `python -B package44.py <新的小写标签>`，不覆盖已有构建。逐件核 Java 输入，确认 AndroidManifest.xml 与 classes.dex 以外载荷保持一致。
3. `python -B check_source.py` 使用 final 的实际 GameFiles、ContentPacks 和 SaveStorage，在临时根目录创建最小识别样本，验证 game、DS2、Addons、导入替换和回退下的档位一致性。该检查不替代手机启动和读档。
4. `../tester-0221/guide.py` 生成安装说明，`package_tester.py` 按发布版哈希和签名核对 PDF、APK、文字说明、ZIP 与解压后的内容。在 tester-0221 下用含 reportlab 和 pypdf 的项目环境执行。四页已渲染检查。

## 首存回归的关键条件

由安卓设备协调会话执行。原件双份核验，测试使用隔离副本，归还前核原 inode、mtime 与哈希。必须包含缺失 EA Games 及其下级时的启动，禁止脚本代建这两级目录。仅在应用创建并通过检查后引入场景样本，读入后移开该临时样本，仅用应用创建的空目录在站点新建存档。冷启动时只留新档，核对实际目标槽和游戏场景。不得清应用数据来模拟首装。