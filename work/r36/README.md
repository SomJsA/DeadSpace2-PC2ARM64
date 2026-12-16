# R36 安卓显示设置维护

本轮沿用 R34 的 AOT 输入与 Java 包名。新增两个字段和一种抗锯齿选择，保留原 ds2.launcher.34 偏好。R35 仅作无损实机对照。iOS 仍按需单独出包。

## 代码与数据

- prepare.py 生成独立的 settings.py、profile.inc、LauncherSettings.java、port.py 和 pack.py。上游 R34 和 iOS I2 保持不变。改设置定义时更新 prepare.py。
- scale.inc 以智能模式或应用窗口像素为基础，按每条边乘倍率并取最近偶数。宽度超过 5120、高度超过 2560 或超过 11059200 像素时逐档降低超采样，保留原来的基础分辨率。日志中 request 为请求，scale 为实际值。
- post.inc 在 Android 提交画面时读取后缓冲。先做面积平均，再做 SMAA 1×，最后做可选的局部锐化和原有的纵向翻转。选择 FXAA 时由游戏内渲染阶段执行，不同时执行 SMAA。无新增后处理时走 R34 路径。出现初始化错误会记 [r36] fallback 并使用原来的缩放。设备销毁时回收 GL 资源。
- extract.py 只读提取用户提供的 MarkerPatch SMAA 三组着色器和两张查找表。translate.sh 在 WSL 中用项目已有的 MojoShader 从 SM3 离线生成 GLSL ES。shaders.py 处理顶点坐标、精度、线性混合与纹理通道，校验头文件散列，保留 SMAA 许可。没有拷贝游戏数据到包内。

## 复核

从项目根运行 `python -B work/r36/test_resolve.py` 验证各倍率采样权重。test.c 在 Debian 下以 `-Iwork/build/r36/n1/native` 编译。对手机回传的原始 PNG 和日志运行 `python -B work/r36/audit.py`，运行 report.py 离线生成图卡、页面和逐像素检查。release.py 复核正式包。交付说明见 [R36](../../deliverables/README-R36.md)。

重建时先在 Windows 运行 extract.py，然后从项目根在 WSL 运行 `bash work/r36/translate.sh`。在 work/r36 下运行 prepare.py，使用 port.android_native 的独立标签构建，调用 pack.build 时传入对应的 native 标签。t1 和正式包共享 n1。后续发布使用新版本和独立标签，保留既有交付件和签名密钥。

用户已授权最新正式候选直接在测试机同签升级并留存。安卓机交给原协调会话管理，可打断 DS2 手测，避开写档，不改存档和游戏数据。禁止锁定 PJE110，使用 BlackActivity 黑屏未锁归还。本轮不更新 iOS。
