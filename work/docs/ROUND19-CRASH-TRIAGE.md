# 第十九轮：开场实机画面可稳定复现；崩溃定位到“向字节码/脚本 VM 处理器传入 0xDEAD0000 失效上下文”；三次自动防护尝试均未消除崩溃（阶段性收束）

## 1. 复现性

安装第十八轮最终库（LockBox + movnti 修复）后按固定 NEW GAME 序列共运行 **4 次**：
- run A（pid 32680，round18 最终）：加载→约 40 s 开场实机画面→灰屏→SIGSEGV；uptime 285 s。
- run B（pid 7297，本轮第二次）：同上，逐 15–16 s 屏摄 `r19_p0..p14`；uptime 约 241 s 后 pid 消失；同样崩溃。
- run C（pid 10882，本轮第三次）：在检测到富画面（frame 5137，19.2 fps/1235 draws）后每 0.55 s 发送 SPACE ×18；仍继续播放（fps30→9.7 draws2883→…），未跳过，最终仍崩溃（frame 7073 后 pid 消失）。结论：SPACE 对该开场过场无效。
- run D（pid 14167/18698/23852，见下防护实验）：同样崩溃。

因此崩溃为确定性/高度可复现（4/4），不是偶发竞态；与用户数据无关，均在开场过场末尾/切换灰屏时发生。

## 2. 第二次运行新增证据（更清晰的开场画面序列）

`evidence/round19/r19_p4.png … r19_p13.png`（原始 2376×1080 屏摄）及提亮联系表 `evidence/round19/second_run_contact_sheet_boost3x.png`（仅 ×3.0 提亮预览）。时间以第二轮 ENTER 后计：
- t≈95 s p4：画面右侧露出白色制服/肩部（加载后的动态影像已开始，draws已上升）；
- t≈111 s p5、t≈143 s p7、t≈159 s p8：Isaac Clarke（短发、白色带 RIG 光条的束缚衣/制服）坐在桌前，背后有橙红色斜向灯光/熔岩纹理装置；这是《死亡空间2》开场精神科问诊过场的真实角色与场景（in-engine）；
- t≈127 s p6、t≈175 s p9：过渡/局部；
- t≈191 s p10、t≈207 s p11、t≈223 s p12、t≈239 s p13：金属舱室内的 Isaac 及随后口部带金属口箍、周围有红色肉质触须的受试者面部特写。
- 帧率/绘制：加载后低绘制灰屏期间 30 fps/100–270 draws；开场影片/过渡峰值 19.3 fps/1235 draws；gm 画面阶段 fps 约 8.5–12.4，draws 2816→2889→2312→1867→1601→1131，与 round18一致。
- raw帧仍然偏暗且仅对角线/三角形区域显示图像（其余纯黑）；尚未解决该渲染完整性问题。
- 本轮无新视频/关卡文件打开日志（vt_01_01 仍为最后打开的用户影片），灰屏后崩溃。

## 3. 崩溃根因定位（比 round18 更深入）

最终 backtrace：`evidence/round19/crash_backtrace_final_barrier_run.txt`；第二轮：`crash_backtrace_second_run.txt`。
```
signal 11 (SIGSEGV), code 2 (SEGV_ACCERR), fault addr 0x00000020dead0018
#00 libds2.so sub_0073AAE0+112
#01 libds2.so sub_0040575E+104
#02 libds2.so sub_00406BC2+956
#03 libds2.so sub_00403184+748
#04 libds2.so sub_004048D6+868 ...
```
寄存器 x20=0x00000000dead0000，x9=0xdead0018；ARM64 带标记地址 0x2000000000 | 0xdead0018 解引用失败。

反汇编/生成 C 对照：
1. **sub_0073AAE0**（`generated/deadspace2/functions_0290.c` 约140行）：一个字符串赋值/拷贝方法，`this` 在 ECX，参数字符串在栈。开头 `esi=ecx; ebp=MEM32(esi)`（取原字符串指针）。现代码 ARM64 `sub_0073AAE0+0x70: ldr w15,[x13]`，x13=0x2000000000|x9，x9=0xdead0018 → fault。即其 `this=0xdead0018`。
2. **sub_0040575E**（`functions_0036.c` 约2070行，原生符号0x27c084c）：`esi=ecx; ecx=esi+0x18; call sub_0073AAE0(ecx=this+0x18, arg); MEM8(this+0x10)=1`。传入该方法的 `ecx=0xdead0018` ⇒ 调用者 `this=0xdead0000`。ARM 反汇编确认调用前 `add w9,w10,#0x18; str w9,[ctx+4]; bl sub_0073AAE0`，返回地址 0x27c08b4/+104。
3. **sub_00406BC2**（`functions_0046.c` 约3870行起，巨大函数）：这是一个**按32位哈希操作码分派的解释器/脚本 VM 处理器**。序言 `sub esp,0xA0; push esi; esi=ecx; test byte [esi+8],2; cmp dword[esi+4],2; mov eax,[esi+0xc]; cmp eax,0xAAED6C69 ...` 后接大量 hashed immediates（0xB0BDA83A、0xE1FE5CC1 等）。在 guest VA **0x436886**（及同函数另一分支 0x43692E）调用 `sub_0040575E(ecx=esi)`，此时 `esi=0xdead0000`。原生 ARM 在地址 `0x2806a70` 附近 `ldr w10,[x19,#0x14]; str w10,[x19,#0x4]; bl sub_0040575E`，返回地址被回栈记录为 `sub_00406BC2+952/956`。
4. **sub_00403184**（`functions_0017.c` 约579行）：间接调用 `RECOMP_ICALL` 的调度/消息泵类函数，把该 VM handler 调起；调用栈说明 `esi` 成为/保持 0xdead0000 的过程在该调用链中。0xDEAD0000 **不是** lifted 代码里的立即数（全库只有 `0xDEADBEEF` 少数代码常量），更像引擎运行时的毒化/休眠哨兵指针（已释放对象或未初始化内存），也可能是某个被调用函数破坏寄存器状态造成的值污染。
5. 崩溃前最后宿主日志事件：`[d3d9] CreateVolumeTexture 32x32x32 ...`（第二个体积纹理；未超过日志打印上限的显示为 LockBox 12次仅是第一张的）及少量 VirtualAlloc；画面刚由开场内容变均匀灰。没有 FATAL/trap，说明原生提升代码直接段错误。

## 4. 本轮尝试的防护（均未能解决，保留记录供接手）

脚本 `tools/patch_vm_deadguard.py`（修改 ignored 的 generated/deadspace2/functions_0046.c，重新 lifter 后需重跑）：
- 第1版：在 sub_00406BC2 入口比较 `esi=ecx` 高16位是否0xDEAD→跳正常早退标签。编译进库（objdump可见 `mov w12,#0xdead; cmp w12,w9,lsr#16; b.eq epilogue`），但运行仍崩（pid14167）。
- 第2版：在调用点前加普通 C 守卫 + 最终改为外部 `void_vm_ctx_barrier(uint32_t)`（定义在 `ext/android-win32-d3d9-host/host/d3d9_gl.c` 末尾，内联汇编 `__asm__ volatile("" : "+r"(v))` 阻断优化），生成C `if ((void_vm_ctx_barrier(esi)&0xFFFF0000)==0xDEAD0000) { eax=0; goto L_00436AB1; }`。确认机器码含 `bl void_vm_ctx_barrier; and w8,w0,#0xffff0000; cmp w8,w20; b.ne ...`。但再次运行仍崩（pid23852），栈顶同，`sub_00406BC2+956` 返回地址与机器码中屏障所在路径不一致——**编译器为同一 guest 调用点生成了多个 specialized/duplicated native call路径**，当前守卫只覆盖了其中一条非崩溃路径。
- 结论：该路线可能可行但需针对实际崩溃的原生路径（native `sub_00406BC2+956` 的 call 之前）做检查，或直接保护 callee `sub_0040575E` 并在 caller 返回后对同一失效 esi 的读取做安全退出；更根本应查清 esi 何时/如何变为0xdead0000（可能是某函数未保留 g_esi 的 ABI/提升 bug，或引擎已释放 VM context）。当前最终 APK 含入口守卫+外部屏障实验代码（不影响已证实的加载/开场路径，仍未消除崩溃）；若想干净基线可用未加该守卫的 round18 APK(0d33d416…)或回退 patch_vm_deadguard.py 后重编。
- 另一个强烈建议：在宿主 native 信号处理（若有）或 Android tombstone 增补额外调试信息；注意不要花时间重复已知无效的 SPACE 跳过思路。

## 5. 证据清单（本轮）

`evidence/round19/`：
- 原始帧 `r19_p4.png r19_p5.png r19_p7.png r19_p8.png r19_p10.png r19_p11.png r19_p12.png r19_p13.png r19x_p13.png`；`second_run_contact_sheet_boost3x.png`。
- `crash_backtrace_second_run.txt`（pid7297）、`crash_backtrace_final_barrier_run.txt`（pid23852）。
- `host_log_second_run_to_crash.txt`、`host_log_run_with_entry_and_inlined_guard.txt`、`host_log_run_with_runtime_barrier_guard.txt`（均含加载/开场阶段事件与第二次体积纹理创建等末尾）。
- `evidence/round19_summary.json`。
