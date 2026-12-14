# 第十七轮：item1 子菜单实测——真实用户 VP6 影片完整播放；可读引擎诊断文本首度显现；item3=设置类界面；item5=EXIT 确认

环境：默认 APK（自动 NO_RING），多次冷启动 pid 19459 / 23088 / 26823 / 27781。启动 15 s 起每 0.7 s SPACE ×16 → UI。

## 1. 主列表（5 项）复核

- 冷启动首先出现的是**静态提示大面板**（extrema≈(0,93/102)(0,185)(0,234)，亮度剖面标题/主体/底条）；在该屏按 UP/DOWN 剖面完全不变 → 不可上下导航，仅 ENTER 确认。ENTER 后进入 5 项主列表。
- 主列表高亮位置（x=1180–1300 剖面）可稳定区分：item1…item5 分别对应相对标题条约 +76/+131/+190/+250/+326 px；r17c_main3 截图 item3 高亮 (507–565, mean 66.7)，r17d_list5 item5 高亮 (649–706, mean 71.3)。

## 2. item1 子菜单：5 个位置，只有两行“点亮”

对 item1 连续按 DOWN/UP 并用剖面采样（r17_s0…s14）：
- 子菜单面板结构：标题亮条(+0..~85) + 固定装饰暗蓝条(+90..~155) + 5 个可选行；其中只有 **pos1（相对偏移约 +213..291）** 与 **pos4（约 +427..499，紧贴底条上方）** 会被渲染成亮蓝高亮条（mean 55–67）；其余位置高亮行较暗（mean 26–30）或未点亮。
- 按 DOWN 位置循环：步数 mod 5 = 1 → pos1 亮；= 4 → pos4 亮；其余暗。UP 亦可反向移动（新进程从初始按一次 UP 即到 pos4 亮）。

### 2.1 pos4：播放真实用户影片 `vt_00_01.vp6`（完整播放约 225 s 后自动返回菜单）

宿主日志（`evidence/round17/host_log_vt_00_01_launch.txt`、`host_log_vt_00_01_complete.txt`）：
```
[void] VirtualAlloc(00000000, 00E41000, 3000, 4) = ...
[void] CreateThread start=0143202F param=023D5E48 id=316 ... suspended
[void] CreateFile(C:\Games\Dead Space 2/movies\en\vt_00_01.vp6) -> /storage/emulated/0/.../files/game/movies/en/vt_00_01.vp6
[d3d9] CreateTexture 1280x736 levels 1 usage 0 format 50 pool 1
[d3d9] CreateTexture 768x384  ... format 50 pool 1   (x2)
... 约 225 s 后 ...
[void] guest thread 316 exits with 0
```
- 用户原始文件 `vt_00_01.vp6` 大小 181,638,532 B（`movies/en` 下最大的一部）；解码期间帧率由 30 → **20–21 fps**、draws 815–824，进程存活；菜单面板缩成中央微小亮块，背景枝条镜头运动（暗场景；屏摄 mean 1–2）。
- **ESC**：约 5 s 内解码线程退出并回到 item1 子菜单（pos4 仍高亮）→ ESC 可取消播放（`evidence/round17/after_esc_cancel_movie_menu.png`）。
- **不按任何键让它播完**：第二进程从 ENTER 起 t+24…t+219 s 持续 ~20 fps/818 draws；t+243 s 起帧率回升 27.4 fps、778 draws，宿主日志出现 `guest thread 316 exits with 0`；t+267 s 屏摄（`evidence/round17/after_vt_00_01_finished_return_to_menu.png`）显示**自动回到 item1 子菜单、pos4 仍高亮**，无任何后续加载/新线程/新 CreateFile。
- 结论：游戏原生 VP6 播放管线能用用户真实影片完整解码/播放并正常结束；此入口是**可观看影片的菜单（预告片/画廊类 EXTRAS 入口）**，不是进入战役的新游戏流程。

### 2.2 pos1：激活后出现“诊断日志文本墙”（真实渲染的可读英文！）

- r17 新进程到达 item1 后 ENTER 于 pos1（亮条 mean 61.5 @rel 224–291）；12 s 后屏摄 extrema (0,180)(0,188)(0,244) mean 6.74、bright>60 像素 123,621，帧率 **30 fps、805 draws**，宿主日志无任何新业务事件（+10 行均帧统计）。
- 此后按住/移动 DOWN 到 pos1 附近仍可见面板中部/右侧透出**大量清晰的小字**。对屏摄裁剪 (800,330)-(1860,720) 放大 2× 并提亮（`evidence/round17/pos1_info_readable_log_text_zoom.png`、`pos1_info_readable_log_text_zoom_later.png`）可读出：
  - `FRONT AND SIDE ENGINES IN GREAT DANGER`
  - `ANALYSIS THEORY...`
  - `AI RESPONSE UPCOMING INCOMING ... SYSTEM FAILURE`
  - `LOADING NEXT SEQUENCE`
  - `SYSTEM ADVANCED IN PROGRESSION RELOADING BOOT`
  - `IF DID NOT COMPLETE SEQUENCE #1 — SYSTEM ERROR`
  - `PURGE LIMIT`
  - `LOADING SEQUENCE FROM MAIN BOOT SYSTEM`
  - `COORDINATES 205.0N, 4050 ... EXPANDED PARAMETERS`
  - `EXECUTING PARTIAL SEQUENCE 10N` / `EXECUTING SHORT PART OF LAST MEMORY`
  - `SESSION EXPIRED`
  - `RUNNING FOLLOWING SCRIPT IN...` / `ION COMPUTATION`
- 这些是反复平铺的**科幻系统/诊断日志风格的装饰性背景文字**（D3D9 游戏中真实渲染出的字形，非截图压缩伪影）；说明引擎字体渲染管线对这类文本完全可用，而菜单按钮标签仍不显示。此前“右側极淡小字”即此文本在暗态/半透明面板后的表现；激活 pos1 后文本层显著变亮。
- 机制上 pos1 ENTER 后原高亮行扩展为较宽亮区、背景日志文本亮度大增，随后 DOWN 仍可在子菜单各行移动高亮；无 IO/线程事件，推测为切换/展开信息显示或进入同屏子状态，仍属该画廊/附加内容菜单。

## 3. item3 子菜单：设置类界面

- 主列表 item3 ENTER → 新子界面（`evidence/round17/item3_submenu_fresh.png`）：大号神经束/血管背景 + 右侧故障扫描线条块，小面板含约 3 行（首行亮蓝高亮，下两行暗）。
- 对该高亮首行 ENTER（`evidence/round17/item3_row1_options_screen.png`，14 s 后 extrema (0,215)(0,191)(0,251)、30 fps、749 draws，无新宿主事件）→ 较大面板：
  - 顶部标题条；
  - 第一行亮蓝高亮，右端有 **◄ ► 左右箭头**（典型可左右切换的设置项）；
  - 其下 4 行暗色项目，右端各有数行极淡说明文字；
  - 底部亮条。
- 结论：item3 很可能是 OPTIONS/设置菜单；本轮未改动其中数值。

## 4. item5 = EXIT；item2/item4 在线相关

- item5 高亮后 ENTER → 静态大面板（与启动提示同外观，DOWN/UP 无效）。再按 **ENTER**：进程 pid 26823 消失，前台回到 BlackActivity → **item5 确认框执行退出游戏** ✓。
- item2 ENTER → 大面板；再按一次 ENTER 后会重新/继续网络线程：`CreateThread start=0147FB30 id=312`、socket tcp 4004、connect `198.18.0.207:42127`，日志出现真实 TLS 记录：ClientHello `16 03 00 00 2F 01 ...`、ServerHello `02 00 00 46 03 00 6B ...`、证书等（设备 VPN/代理地址 198.18.0.207），随后回到主列表样式（`evidence/round17/item2_after_second_enter.png`，30 fps/703 draws）。→ 在线子系统/多人相关；主列表第 2 项疑为 MULTIPLAYER/在线服务。
- item4 小面板确认高亮行仍会触发同样的在线登录线程（id=320）+ 仅 ENTER 可关闭的对话框；疑为另一个在线/下载/账户相关子菜单。

## 5. 当前主列表地图（更新）与未解问题

| 项 | 猜测 | 证据 |
|---|---|---|
| item1 | EXTRAS/媒体画廊类（可播放真实影片、诊断文本信息态） | pos4 → vt_00_01 完整播放 225 s 自动回菜单；ESC 可取消；pos1 → 文本墙变亮；无战役加载 |
| item2 | MULTIPLAYER/在线 | 二次 ENTER 出现 TLS 握手记录 |
| item3 | OPTIONS/设置 | 首行 ENTER → 带左右箭头的设置行 + 4 说明行 |
| item4 | 在线/账户相关子菜单 | 确认触发在线线程 + 阻塞对话框 |
| item5 | EXIT | ENTER on confirm → 进程退出 |

**仍未进入单人战役/第一章**：主列表 5 项中暂未发现触发关卡加载（新 CreateFile/大量纹理/新线程链）的入口；item1 的 pos0/2/3 暗行尚未逐个 ENTER 验证是否其实可激活；item3 子菜单除首行外的行未探测；item4 小面板各行未逐一探测。下一轮优先：逐一 ENTER item1 的暗行（pos0/2/3）与 item3 的其他行并监控宿主日志；或考虑主菜单单人入口是否因缺少 EA/在线登录而不可见。文字方面已确认引擎能渲染诊断日志文本，菜单标签缺失属特定标签路径（可继续用 trace 对比 pos1 亮文本时的 draws 找到对应程序/图集，再检查标签为何不提交）。

## 6. 交付/设备
- 本轮无二进制改动：APK 沿用 `deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,802,075 B**，SHA-256 `afb83e46fd932573f80bb783b65433c54f7cddef881be6c89d656e67136b5733`。
- 证据：`evidence/round17/`（14 个文件：真实影片播放前后屏摄、可读文本裁剪放大图、item3 设置界面屏摄、宿主日志含 VP6 打开/线程退出及 TLS 握手）、`evidence/round17_item3_submenu_fresh.png`、`evidence/round17_item3_row1_enter_14s.png`、`evidence/round17_pos4_enter.png`、`evidence/round17_pos1_enter_12s.png`、`evidence/round17_summary.json`。屏幕原始抓帧工作副本 r17_s0…s14/r17_t0…t2/r17c_*/r17d_* 留在 ignored 的 `work/build/`。
- 设备已 `force-stop`、清理调试目录并恢复 `BlackActivity`，`deviceLocked=0`；9.2 GB 用户数据未动。音频仍未见初始化。
