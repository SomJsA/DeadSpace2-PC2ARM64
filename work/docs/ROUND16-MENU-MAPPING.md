# 第十六轮：真机盲操作测绘主菜单（5 个可选项及其响应）

环境：默认 APK（自动 `VOID_NO_RING=1`），单实例 pid 16268；启动 15 s 起每 0.7 s `KEYCODE_SPACE` ×16 进入 UI（frame 1016：30 fps、725 draws）。所有输入经 `input keyevent` → `GameActivity` → `nativeKey → void_input_key`。

## 1. 启动大面板 → 主列表

- 启动画面为大号全息面板（extrema≈(0,93)(0,185)(0,234)，亮度条 [(~320,388) 标题条, (396–678) 面板主体, (~687,756) 底条]），`screencap` 显示无文字标签。
- 按 **ENTER** → 主列表（`evidence/round16_main_list.png`）：标题亮条 + **5 个可选项** + 底部装饰亮条；各项为带左侧小缺口的高亮条。
- 通过 `screencap` 在 x∈[1180,1300] 的亮度剖面自动定位高亮条：DOWN 依次使高亮下移，位置相对标题条顶部的偏移约 **+76 / +131 / +190 / +250 / +326 px（item1…item5）**；item5 再按 DOWN 回到 item1（循环）。UP 反向移动。由此确认恰好 **5 个可选项**。

## 2. 五项逐一测试（ENTER 后响应）

| 项 | ENTER 后画面 | 宿主日志新事件（相对按下前新增行） | 判断线索 |
|---|---|---|---|
| **item1** | 新子界面：大面板叠在动态枝条背景上，右侧多行**极淡的引擎日志风格小字**（`evidence/round16_item1_submenu.png`、`round16_item1_enter_10s.png`）；面板内多行条目 | `CreateThread start=0143202F id=316/328` → **`FindFirstFile(C\ds_slot_*.deadspace2saved): no directory`** → 线程退出；+8 行后无其他文件/纹理/线程活动 | 打开时扫描 DS2 存档 `ds_slot_*.deadspace2saved`；无存档。**疑为 LOAD GAME / 单人子菜单**。在其高亮行再按 ENTER：+24 行均为帧统计，仍无加载活动，画面不变（可能选中的是空/禁用槽位） |
| **item2** | 回到启动大面板样式（extrema (0,93)(0,185)(0,234)） | `CreateThread id=312`（网络线程）、`socket(tcp)=4004`、`connect 198.18.0.207:42127 = -1 (115)`、多次 `recvfrom/sendto`（+38 行） | 触发在线连接 → 大面板应为**在线错误/提示对话框**；ESC 可返回列表 |
| **item3** | 另一子菜单界面：不同镜头（紫色锥形光、枝条），面板多行（`evidence/round16_item3_submenu.png`，extrema≈(0,198)(0,177)(0,224)） | 仅 +8 行帧统计，无业务事件 | 纯本地子菜单，疑为 **OPTIONS**（或 EXTRAS） |
| **item4** | 小面板：标题条 + 高亮行 + 暗行 + 底条（`evidence/round16_item4_submenu.png`、`round16_item4_enter.png`） | 进入时无事件；对该子菜单高亮行再按 ENTER → 出现 `CreateThread id=320`、`socket(tcp)=4004`、connect/recvfrom 等网络活动，并弹出**大面板 OK 对话框**（extrema (0,102)(0,185)(0,234)）；该对话框 ESC/BACK 无效，**只有 ENTER 能关闭并返回 item4 子菜单** | 子菜单动作触发在线连接 → 疑为 **MULTIPLAYER/在线选项** 提示（连接失败/需登录） |
| **item5** | 大面板样式（extrema (0,93)(0,185)(0,234)），无业务日志新增 | 仅帧统计 | 疑为 **EXIT 确认框**或信息提示；ESC 返回列表且高亮保持 item5（大面板未实测 ENTER，以免直接退出应用） |

导航行为补充：
- 从子菜单按 **ESC** 返回主列表并保持/回到某项高亮（item4 子菜单 ESC → 列表高亮 item4；item3 子菜单 ESC 后高亮出现在较低位置）。
- 网络错误大面板（item2 或 item4 确认后）需要用 **ENTER** 关闭；普通子菜单 ESC 即可返回。
- 全程 30 fps / 约 720–790 draws/帧，进程存活，无陷阱。

## 3. 结论与下一轮

- 主菜单 5 项中尚未触发关卡加载或进入第一章；根据响应 item1 最可能是单人（读档/开始）入口，但其右侧日志文字仍不可读，只能看到界面结构。
- 下一轮：在 item1 子界面内用 UP/DOWN 逐行移动高亮并观察亮度剖面的位置变化（和主列表同样方法），对每一行 ENTER 监测宿主日志是否出现新线程/纹理/文件读取（如关卡加载、影片播放）；若 item1 仅为 LOAD GAME 空列表，则返回主列表继续核对其他项（item3 子菜单同样逐行探测）。
- 仍可用诊断实验恢复文字（自结论文档 ROUND15：标签字形未提交到最终帧，需查字体/字形路径或语言资源）。

## 4. 交付/设备
- 本轮无二进制改动：APK 沿用 `deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,802,075 B**，SHA-256 `afb83e46fd932573f80bb783b65433c54f7cddef881be6c89d656e67136b5733`。
- 证据：`evidence/round16_main_list.png`、`round16_item1_submenu.png`、`round16_item1_enter_10s.png`、`round16_item1_option_enter_15s.png`、`round16_item2_dialog.png`、`round16_item3_submenu.png`、`round16_item4_enter.png`、`round16_item4_submenu.png`、`round16_item4_row1_enter.png`、`round16_item5_dialog.png`、`round16_host_log_menu_mapping.txt`、`evidence/round16_summary.json`。
- 设备已 `force-stop`、清理调试目录并恢复 `BlackActivity`，`deviceLocked=0`；用户数据未动。音频仍未初始化。
