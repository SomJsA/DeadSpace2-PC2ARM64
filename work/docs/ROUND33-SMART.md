# R33 安卓候选与静止性能矩阵

交付件为 [DS2Game-arm64-0.2.13-internal.apk](../../deliverables/DS2Game-arm64-0.2.13-internal.apk)，io.github.ds2port，版本码 15。与内部 R32 同签，继续使用原数据目录和 Addons。无须清数据。本次仅生成安卓包。iOS 沿用 I1。

[实测矩阵及画幅对照](../../evidence/r32-near/index.html) · [校验清单](../../evidence/r32-near/candidate.json) · [现场归还](../../evidence/r32-near/device/RETURN.txt)

- 启动前读取窗口，在 4∶3 至 20∶9 范围内取偶数内部尺寸。常规短边最高 720，最小 480。超出范围居中留边。重建窗口沿用本次游戏分辨率，重启游戏重新选择。没有增加启动器选项或运行时动态分辨率。
- 仅对 Adreno 的 NOOVERWRITE 局部映射去除范围作废提示，保留其他路径。虚拟显示器按 60 Hz 枚举，GLES 限帧独立。游戏内部默认等待间隔保留。P1 的抗锯齿试验、P2 的帧率实验与逐帧探针均未打入候选。
- 测试在 PJE110 主线 02 静止机位进行。使用相同代码的版本码 14 回退包，在额外设定宿主上限 30 时成功进入实景。交付件只更新版本清单并重新同签。设备已恢复 R32。尚未验证其他 GPU、实体平板、宽屏过场和长期运行。

## 在本机复核

从工程根目录执行。复用未改动的 R32 原包、其 867 份对象和本机 Android 工具链。源码叠加在独立构建目录，不会改写原 R32。以下构建命令用于新的输出目录，已有输出时会停止，保留上轮证据。

1. `python -B work/tools/build_r33.py prepare both` 编译同版本回退验证包。运行库变更位于 `work/tools/build_r33.py` 和 `work/core/ds2_smart_display.h`。打包与同签校验共用 `work/tools/ds2_variant.py`。
2. `python -B work/tools/build_r33.py publish both` 复核代码、资源与证书一致，更新版本和交付清单。
3. `python -B work/tests/r32_viewport_check.py` 从已有手机小图复核终端附近固定点。用 C11 编译 `work/tests/ds2_display_test.c` 可导出几何矩阵，参数 1 1 开启宽窄屏，0 0 用于传统画幅对照。
4. `python -B work/tests/r32_near_report.py` 重新核验设备日志、样本、交付件和原件，生成网页、Markdown 及 CSV。P1/P2 诊断构建单独留在 `work/tests/r32_perf_build.py`，只用于隔离测试。
