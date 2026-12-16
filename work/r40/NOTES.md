# R40 · 设施点选

用隔离副本原地或在存档台同室取样，原始存档、R39 目录、签名资料与用户偏好保持原状。Android 的 SomJs小巧思 方案新增工作台和商店的点选逻辑。iOS 按用户此前安排不跟版。

## 15 号 · 第五章

- [工作台左侧](../../evidence/r40/device/p1b/sideleft2.jpg)可以看到成组舱体和轨道，右侧见[机器和管线](../../evidence/r40/device/p1b/sideright.jpg)。[章节资料](https://primagames.com/eguides/dead-space-2-eguide/walkthrough/clarkes-log-walkthrough/chapter-5)说明这段有可用念力移动的棺舱和通风道，同室带工作台与存档台，商店在来路。现场未确认能直接返回商店的门，未进通风道。
- [列表](../../evidence/r40/device/p1b/benchui.jpg)到 [RIG](../../evidence/r40/device/p1b/tree.jpg)用原生方向键校准。列表状态 4，六行，序号从 0 起。升级图状态 11，共 18 个节点。返回列表后仍能读到旧节点，所以必须核对当前显示的页面。实测原生焦点索引 0 → 7 → 8 → 15，见 [帧表](../../evidence/r40/device/p1b/frames.csv)。
- 只读提取当前页的焦点、节点坐标、上下左右四条导航边。按方向可达的边与面板画出的线条有区别。快照只传递局部序号，不向 Java 暴露客体地址。移动由方向键完成，确认、重置、购买均不属于路径动作。
- [节点校验脚本](check_station.py)只读解析本次节点关系，回放所有 36 种列表位置组合及 324 种 RIG 起止组合，并验证失焦、超时、弹窗、切树和意外位置变化。

## 20 号 · 第十三章

[招牌](../../evidence/r40/device/shop20/sign.jpg)及[原地视角](../../evidence/r40/device/shop20/shopface.jpg)确认存档站旁是商店。按[第十三章攻略](https://primagames.com/eguides/dead-space-2-eguide/walkthrough/clarkes-log-walkthrough/chapter-13)中走道存档台和商店顺序定位，未过门。

## 点选和保护

- [som.inc](som.inc) 只读采集当前面板，标记焦点、列表、每个节点的平面坐标与四条可达边。商店每个页签独立记录滚动起始行、行列和物品数。校准样本的工作台列表为状态 4，节点图为 11，商店入口为 51，商店格子为 8。
- [SomStation.java](SomStation.java) 用游戏画面中心和高度估算点击区域。节点图沿定向边作广度优先搜索。商品页先检查格子序号是否超出该页物品总数，从短末行前往右上格先向上，从右上格到短末行先横移到有效列。单步等待游戏返回预期焦点后才发送下一步。节点最多 30 个，工作台列表最多 6 项，商店只识别 6 列 3 行。
- [SomPad.java](SomPad.java) 只在 SomJs小巧思 且当前面板匹配时接收目标。点击和抬手期间校验页面、页签或当前列表项目和滚动起始行。方向输入间隔至少 175 毫秒，每步等待反馈最长 820 毫秒。节点图整次最长 5.5 秒，其他页最长 3.1 秒。若用户改点、页面改变、导航数据变化或焦点走偏，下次移选前重新检查。即便起点与终点相同也不会自动确定。
- [实机对照](../../evidence/r40/index.html) 可切换点选前后及触点。单次点选的时长包含游戏原生格子之间的逐步移动。实机覆盖范围与交付校验见[本轮记录](../../evidence/r40/RESULT.md)。
