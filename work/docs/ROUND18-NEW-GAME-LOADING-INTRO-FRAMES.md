# 第十八轮：突破——主列表 item1 即单人（New Game）入口；双击式确认后真正开始加载；修复 LockBox 与 movnti 两个阻塞；真机首现《死亡空间2》开场实机渲染画面；随后在过场中段遇新 native 崩溃待查

## 1. 从本地原始数据核实菜单语义

工作区 `inputs/game/` 有完整原始游戏副本（exe + 6 DAT + 63 movies）。本轮只读分析：
- `deadspace2.exe` 的本地化标识：`$UIMenu_Continue / $UIMenu_NewGame / $UIMenu_LoadGame / $UIMenu_NewGamePlus / $UIMenu_PreviouslyOnDS`（均有 `_Desc`），另有 `$UIMenu_Easy/Medium/Hard/Hardcore/Impossible`、`$UIMenu_Options`、`$UIMenu_Rewards`、`$UIMenu_Credits`、`$UIMenu_Tutorial`、`$UIMenu_PlayDemo`、`$UIPopup_Internet_NoConnection`、`$UIPopup_QuitGame` 等。`vt_00_01.vp6` 与启动影片名相邻。
- `DS2DAT0.DAT` 偏移约 1.47 MB 起存放明文英文文本池（角色/地点/字幕/UI 文案混合，按某种哈希排序）。短标签/提示含 `Press any key to continue`、`Press any key...`、`Continue`、`new game`、`Start a new game`、`Previously On...`、`Multiplayer`、`TUTORIALS`、`Downloads`、`Concept Art`。
- 因此启动大面板=“Press any key to continue”类提示；**item1 即单人入口**，其 5 行子菜单最可能对应 Continue / New Game / Load Game / New Game Plus / Previously On Dead Space；初始无存档时仅 pos1（New Game）与 pos4（Previously on DS 回放）点亮。上一轮 pos4 播放 `vt_00_01.vp6` 后返回菜单正好符合回放片；本轮验证 pos1 才是新游戏。

## 2. 真正触发 NEW GAME：pos1 需两次 ENTER

稳定操作序列（默认 APK，`VOID_NO_RING=1`）：
1. 冷启动后 15 s 起每 0.7 s `KEYCODE_SPACE` ×16 跳过启动 → 出现静态大面板（约 30 fps、720+ draws）。
2. ENTER 关闭提示 → 5 项主列表（item1 已高亮）。
3. ENTER 进入 item1 子菜单，初始高亮 pos0（暗）。按 **DOWN 一次** → pos1 高亮亮蓝（剖面相对标题条偏移约 +226..292，mean≈49–62）。r18_before.png。
4. 在 pos1 第一次按 **ENTER**：界面仍在但右侧诊断日志背景明显变亮、高亮行外观变化（上一个 ENTER 确认/进入下一步骤；30 fps、805–807 draws；30 s 内无新宿主业务事件）。仅按一次不会开始加载（r17/r18 两次单按实验均如此）。
5. 约 3 s 后第二次按 **ENTER**：立即开始真正加载（见下）。

## 3. 加载阶段与阻塞一：IDirect3DVolumeTexture9::LockBox

第二轮 ENTER 后宿主日志（`evidence/round18/host_log_first_lockbox_trap.txt`）：
```
CreateThread 0143202F id=312
FindFirstFile(C\ds_slot_*.deadspace2saved): no directory
guest thread 312 exits with 0
guest thread 288 exits with 0            (启动/前导线程退出)
... 246 x CreateTexture (DXT5/DXT1 mipmapped, 各尺寸) ...
[com] vol::LockBox is not implemented
FATAL: guest trap at 00000000: unimplemented COM method
```
进程随后死亡，画面为均匀灰 (6..31) mean 31.0。

**修复**（`host/d3d9_resource.c` + `host/d3d9_device.c`，已提交）：
- `CreateVolumeTexture` 增加日志。
- `vol::LockBox`：验证 level/格式；为卷纹理按需分配 guest 可写副本 `sysmem[level]`；RowPitch=d3d_format_pitch(fmt,w)，SlicePitch=RowPitch*rows(h)；向 guest 写 `D3DLOCKED_BOX {RowPitch,SlicePitch,pBits}`（指针在+8）；支持 box 偏移与 D3DLOCK_DISCARD 清零；最多 32 个并发记录。
- `vol::UnlockBox`：调用既有 `d3d_texture_upload_rect(t,0,level,0,0,w,h,GPTR(mem),rowpitch)`，由既有 `run_texture_upload` 用 `glTexSubImage3D` 上传全部切片到 GL_TEXTURE_3D（该纹理的 GL 存储创建/采样/上传路径宿主原本已有）。
- `vol::GetVolumeLevel`：目前仅记录并返回 D3DERR_INVALIDCALL（尚未被调用到）。
- 真机结果：`CreateVolumeTexture 32x32x32 levels 1 usage 0 format 22(X8R8G8B8) pool 1`，同一纹理 **LockBox 成功 12 次**（日志显示每次 rowpitch 128、slicepitch 4096、box=0,0,0 flags0，同一 guest 缓冲 `...CE08`；块体积 32*32*32*4=128KB 吻合；12 次应为逐 mip/逐面生成或 CPU 先填充）。加载越过了该阻塞（日志 `host_log_lockbox_fixed_movnti_trap.txt`）。

## 4. 阻塞二：movnti 未 lift

越 LockBox 后继续加载：**CreateTexture 667 次**、大量 VirtualAlloc，随后新 trap（`host_log_after_lockbox_fix_movnti_trap_full.txt`）：
```
FATAL: guest trap at 00852C6F: movnti dword ptr [ecx - 4], edx
```
进程死亡，灰屏。分析生成代码 `generated/deadspace2/functions_0354.c`：该处函数是 SSE/MMX 优化的图像/像素转换循环（cvt/pack/unpack 系列 + non-temporal stores），lifter 已把 `movntq` 降级为 MEM64，但 `movnti` 留有 6 处 `void_lift_trap(...)` 占位（地址 0x852090、0x8522E8、0x8525C6、0x8528F5、0x852C6F、0x853025）。
**修复**：新增 `tools/patch_movnti.py`——正则解析 6 条 trap，替换为等价普通 32 位存储 `MEM32(reg ± disp) = src`（movnti 不影响标志位，丢弃缓存提示不影响正确性）。真机重编前已运行，6/6 lowered。注意重新全量 lift 后需重跑（同 patch_punpck.py）。

## 5. 加载成功—真机首次进入《死亡空间2》游戏本体渲染！（r18final）

安装含两项修复的 APK（SHA-256 见下）后重复第 2 节操作。第二轮 ENTER 后宿主日志（`evidence/round18/host_log_new_game_load_to_crash.txt`）：
- 线程：`guest thread 288 exits with 0`（前导）、`CreateThread 0143202F id=316`（加载/资源线程）、稍后 `CreateThread 0143202F id=320`。
- **CreateTexture 共 2015 次**、**VirtualAlloc 105 次**（含多块 0x400000 大缓冲与 0x1000000 级分配，地址延伸到 0x1D500000），1 次 VolumeTexture 32x32x32 + 12 次 LockBox；无 FATAL。
- 屏幕先为均匀灰(6..31) loading，约 1–2 分钟（帧持续推进，30 fps；draws 由 122→329→…；fps日志只统计帧节流）后出现真实游戏图像。
- 加载末段出现：`CreateThread id=320`、`CreateFile(C:\Games\Dead Space 2/movies\en\vt_01_01.vp6) -> 用户原始 movies 目录`（47,001,696 B）、`guest thread 320 exits with 0`。这是开始新游戏后由引擎自动播放的过场/影片（vt_01_01 在 vt_00_01 之后，符合开场序列）。

### 5.1 屏摄证据（全部 2376×1080 原始真机截图）
`evidence/round18/`：
- `r18g_now.png`（首个非黑帧，raw extrema 0..255 各通道，mean RGB≈(7.68,5.11,3.71)，亮>60 像素 117,636）：画面右侧出现一名穿白色带胸前装置制服的短发男子半身，前景有橙红色斜向光束、带熔岩纹理的箱体和桌面设备。`first_game_frame_preview_boost.png` 为同帧局部提亮预览（仅放大查看用）。
- `r18h_0.png` … `r18h_5.png`：连续约 40 s 的开场实机画面序列（每 7 s 采一帧）：
  - h0–h2：白色制服的短发男子在金属舱室内，背后有十字符号/舱门，人物表情变化；
  - h3–h4：一名被金属口箍/管件束缚、头部周围伸出红色肉质触须的受试者面部特写，有手持器械/戴手套的手入镜；
  - h5：金属房间/舱门与走道场景。
  - raw 帧整体偏暗（mean RGB 约 5–11/255，亮>60 像素 3.4–16 万），`frames_contact_sheet_boost3x.png` 是统一 ×3.2 提亮的联系表预览，仅供辨认；原始帧未改。
- `r18h_6.png`：内容消失后再次出现的均匀灰屏 mean≈31。
- **渲染仍不完整**：这些帧仅对角线/三角形区域有图像，其余大面积为纯黑（可能为视口/裁剪/scissor 或某些全屏几何未正确渲染；也可能是开场风格化遮罩）。不影响“引擎已加载并在真机渲染出实际游戏角色/场景内容”的结论，但距离“正常可玩画面”仍需修复。

### 5.2 帧率/绘制
出现游戏画面的阶段：draws 高达 **2884 → 2529 → 2287 → 2103 → 1758 → 1656 → 1112** 每帧，fps **8.4–10.2** 持续约 40 s（重度开场过场渲染），随后短时 15.8 fps/1112 draws；这远高于菜单的 ~720 draws，说明加载的是实际关卡/角色场景资源。

## 6. 新阻塞：开场画面之后 native SIGSEGV

- 进程 pid **32680** 在约 07:31:03 崩溃（Process uptime 285 s），fatal：[crash_backtrace.txt](evidence/round18/crash_backtrace.txt)：
  `signal 11 (SIGSEGV), code 2 (SEGV_ACCERR), fault addr 0x00000020dead0018`
  寄存器 x20=`0xdead0000`、x9=`0xdead0018`，显然访问了以 `0xDEAD0000` 填充/作为哨兵基址的失效对象 +0x18。
- 调用栈（libds2.so 内 lifted 函数名）：`sub_0073AAE0+112` ← `sub_0040575E+104` ← `sub_00406BC2+948` ← `sub_00403184+748` ← `sub_004048D6+868` ← `sub_008220D0+440` ← `sub_006B8B00+2520` ← `sub_006D8300+136` ← `sub_007A6C90+820` ← … 共24帧，最后经 `void_call_guest → void_host_main → run_game`。崩溃时屏幕先变成均匀灰（可能加载/切换下一场景/过场），未捕获到 FATAL trap，也无 `ds2-crash.txt` 可读（shell 权限拒绝，pull 为 0 字节）。
- 尚未知 `0xdead0000` 是引擎自有带 poison 的已释放对象（UAF）还是宿主某 API 返回/保存异常导致；下一轮优先由崩溃栈顶 `sub_0073AAE0`（RVA/VA 0x73AAE0）逆向分析指令/参数，并检查宿主缺失的音频/ DirectSound 初始化是否导致对象未建立。截至崩溃日志仍完全未见 `[dsound]/[audio]/waveOut` 初始化成功日志（仅有 import winmm!waveOutSetVolume missing）。
- 因而：**已通过 NEW GAME 进入游戏本体开场过场的实机渲染，但尚未确认进入第一章可操作玩法场景**；虚拟触控手柄 UI 尚未实现（目前仅 adb 按键→nativeKey），音频未接入。

## 7. 交付
- 新 APK：`deliverables/DS2Game-arm64-0.1.0-internal.apk`，**45,806,171 B**，SHA-256 `0d33d416355c9ea6852500b43810625e39b784c772f6a0432331bad31200f908`。包含：VolumeTexture LockBox/UnlockBox、movnti lowering（已编入 libds2.so）、诊断开关 `VOID_SKIP_SKIN68`（仅 env 启用，不影响默认）。默认仍自动 `VOID_NO_RING=1`。
- 源码：`ext/android-win32-d3d9-host/host/d3d9_resource.c`、`d3d9_device.c`、`d3d9_gl.c`；生成代码补丁脚本 `tools/patch_movnti.py`（需在重新 lift 后运行一次）。
- 证据：`evidence/round18/`（18 个文件：原始游戏画面帧 r18h_0..6/r18g_now、联系表、加载灰屏、三阶段宿主日志、系统 crash buffer）、`evidence/round18_summary.json`、本文件。
- 设备已清理 env/frames/shaderdump，应用已停止，前台恢复 BlackActivity，`deviceLocked=0`；9.2 GB 用户数据未改。
