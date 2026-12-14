# 第十五轮：压暗 pass 跳过实验——文字仍未显现；确认缺失标签不是简单被暗色叠加遮住

## 1. 新增诊断开关（宿主 d3d9_gl.c `gl_draw` 开头，仅环境变量启用；默认行为不变）

- `VOID_SKIP_PS=<hex tag>`：完全跳过像素着色器 tag 匹配的 draw。
- `VOID_SKIP_DARK_68=1`：跳过程序 68（VS `4B7740B1` / PS `1D385A1B`）中顶点常量 c6 着色为暗色（r+g+b<1.5；第二版追加 alpha≥0.85 仅不透明暗色）的 draw。

## 2. 实验结果（默认 APK 流程：NO_RING；启动 15 s 起每 0.7 s SPACE ×16 进入 UI，30 fps、716–724 draws/帧）

| 运行 | env | 屏摄 extrema | 观察 |
|---|---|---|---|
| 基线（round14） | — | (0,93) (0,185) (0,234) | 深蓝半透明大面板覆盖画面，背景血管很暗，面板内无可读文字 |
| 跳过全屏压暗 pass | `VOID_SKIP_PS=1B9C9120` | (0,230) (0,217) (0,232) | 背景血管明显变亮、顶部/底部亮蓝条更亮；面板中央的 5–6 行暗色轮廓仍在，**仍无可读文字**（`evidence/round15_skip_1B9C9120.png`） |
| 再跳过暗色程序 68 draw（含半透明） | +`VOID_SKIP_DARK_68=1`（初版） | (0,148) (0,178) (0,229) | 面板中央暗底板消失、可直接看到血管；**无任何字形**（`evidence/round15_skip_dim_passes.png`） |
| 再跳过不透明暗色 draw（细化条件） | +`VOID_SKIP_DARK_68=1`（alpha≥0.85） | (0,255) (0,232) (0,249) | 背景可见彩色碎片/气泡特效；仍无文字（`evidence/round15_skip_opaque_dark_only.png`） |

结论修正：
1. `PS 1B9C9120` 的全屏 quad（无纹理、blend SRCALPHA/INVSRCALPHA）是一个真实的压暗/淡入叠加；跳过它只让背景/边框变亮，并不露出标签。
2. round14 中程序 68 那 53 次产生像素变化的 draw（大块 256x512 蓝板、32x2048 条带、8x1024 长条等）主要是**全息面板皮肤本身**（底板、边框、亮条、扫描线），不能确认其中含字形；去掉暗色面板后屏幕中央为空，进一步说明**标签字形并没有被画进最终输出**（或未被游戏绘制/被另一路径丢弃）。
3. 文字缺失与压暗 pass 无直接关系；前一轮“先画字后被盖暗”的推断被本轮实验否定，真实原因是标签绘制路径本身未产生可见输出。

## 3. 下一步可查方向
- 引擎的文字格栅化/字形图集路径：本轮 trace 中出现但未细查的资源：`128x128` fmt28(A8) 纹理（7 次采样 draw 均 NONE）、6 张 `38x38` fmt22(X8R8G8B8, pool MANAGED) 动态纹理、`4x4 fmt34`；可能是字形缓存/文字渲染目标。
- 对本轮启用的诊断开关做进一步定向：例如按 draw 的 VS/PS tag 记录所有通过采样的 draw 纹理，找出面板皮肤之外是否还有独立文字批次（若完全没有，则问题在更高层：游戏可能因缺失字体/语言资源而未提交文字 draw）。
- 可选择用 ENTER/DOWN/ESC 盲操作继续 NEW GAME 流程先进入第一章，文字可读性作为并行目标。

## 4. 交付/设备
- APK（含本轮的诊断开关；未设置环境变量时与上轮行为一致）：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,802,075 B**，SHA-256 `afb83e46fd932573f80bb783b65433c54f7cddef881be6c89d656e67136b5733`。
- 证据：`evidence/round15_skip_1B9C9120.png`、`evidence/round15_skip_dim_passes.png`、`evidence/round15_skip_opaque_dark_only.png`、`evidence/round15_host_log.txt`、`evidence/round15_summary.json`。
- 设备已 `force-stop`，删除调试 `env.txt`/`frames`/`shaderdump`，恢复 `BlackActivity`，`deviceLocked=0`；用户数据未动。
