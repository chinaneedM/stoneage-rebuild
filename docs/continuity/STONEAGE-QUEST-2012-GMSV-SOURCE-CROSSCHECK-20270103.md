# QUEST_STORY｜2012 年公开 GMSV 源码的独立交叉核对（2027-01-03）

## 范围与身份

本记录固定一份公开、可直接读取的历史 GMSV 源码，作为混合 2.5 原生二进制之外的独立比较材料；**不把它认定为大陆官方 1.82、台湾 1.0 或 JSS 1999 的同版源码**。

- 仓库：`walkerlin0/gmsv-1`（公开仓库，README 仅称 StoneAge server source code）
- 固定提交：`49928c291c6789013cba56d7c07d389f87cdfb0c`
- 提交时间：2012-05-04 15:13:35 UTC
- 文件：`npc/npc_exchangeman.c`
- Git blob：`38cf67de950726a1f250e26afbdab7b229acddb8`
- 文件长度：119,824 B
- 固定原文入口：[npc_exchangeman.c@49928c2](https://github.com/walkerlin0/gmsv-1/blob/49928c291c6789013cba56d7c07d389f87cdfb0/npc/npc_exchangeman.c)
- 仓库说明：[README](https://github.com/walkerlin0/gmsv-1/blob/49928c291c6789013cba56d7c07d389f87cdfb0/README.md)

该仓库是 `librae8226/gmsv` 的 fork；可见 README、仓库元数据和固定提交没有给出 1.82 版本标签、官方部署来源、构建配置与同版 DATA 绑定。故其证据等级仅为**固定提交的公开历史源码**。它不能替代仍待取得的 1.82 同版 GMSV 原件。

## 可复核的调用与失败处理

以下行号均指固定提交的原文件。

| 函数/位置 | 源码可直接确认的行为 | 边界 |
|---|---|---|
| `NPC_EventAdd` L2552 | 先检查 `NPC_ItemFullCheck`；失败则返回 FALSE | 仅是该源码实现 |
| `NPC_EventAdd` L2697、L2728 | 调用 `NPC_RandItemGet`，调用点不检查返回值 | 随机奖励失败可能不阻止该函数后续路径 |
| `NPC_EventAdd` L2699 | `NPC_EventAddItem` 返回 FALSE 时，`NPC_EventAdd` 返回 FALSE | 与前一条随机奖励调用的处理不同 |
| `NPC_EventAdd` L2640、L2707 | 调用 `NPC_EventDelItem`，调用点不检查返回值 | 删除 helper 结果不向此调用点传播 |
| `NPC_AcceptDel` L2974 | 检查 `NPC_ItemFullCheck` 并在失败时返回 FALSE | 仅证明前置检查 |
| `NPC_AcceptDel` L3263、L3297、L3305 | 分别调用 `NPC_EventDelItem`、`NPC_RandItemGet`、`NPC_EventAddItem`，均未检查返回值 | 不能把总体返回视为每项物品操作成功 |
| `NPC_EventAddItem` L3883–3983 | 创建失败返回 FALSE；插入槽位无效时销毁当前新物品并返回 FALSE | 未见对本函数此前成功循环项的回滚 |
| `NPC_EventDelItem` L3623–3736 | 按物品号扫描并删除匹配项；函数末尾返回 TRUE | 在本固定源码中，数量不足/未找到项没有形成 FALSE 返回；不能推断其他版本相同 |
| `NPC_RandItemGet` L2897–2952 | 以 `rand()%rand_j` 选取列表位置，创建并尝试入包；自身返回成功/失败 | 上层是否检查返回值取决于具体调用点 |
| `NPC_EventWarpNpc` L228–275 | 使用 NPC 的 `meindex` 读取/更新工作计数，并调用 `CHAR_warpToSpecificPoint(meindex,...)` | 该实现移动 NPC 实体，不是玩家 talker |

### 与混合 2.5 原生 GMSV 的有限交叉点

1. 两份独立材料都显示，任务交换不能抽象成“每个物品 helper 的失败都会向上层传播”的统一事务。
2. 两份材料都存在多物品奖励失败时，先前成功项没有明显整体回滚路径的风险线索；2012 源码中的 `NPC_EventAddItem` 直接可读，混合 2.5 则以已验证原生函数窗口和控制流为依据。
3. 2012 源码中 `NPC_AcceptDel` 对 DelItem、RandItemGet、EventAddItem 的调用均不检查返回值；混合 2.5 原生指令级复验已独立确认其 EventAddItem/DelItem 调用点不检查 EAX。两者方向一致，但不证明来自同一版本或同一部署。
4. 2012 源码中的 `NPC_EventDelItem` 末尾无条件 TRUE，是一个需要保留的版本差异候选；不能把它移植到混合 2.5，更不能据此解释 1.82。
5. `NPC_EventWarpNpc` 在该源码中明确把 NPC 的 `meindex` 传给移动函数，支持“WarpNpc 命名不等于玩家传送”的比较线索；仍需对应部署原件才能认证目标版本。

## 第二份独立比较对象：2026 多版本兼容 GMSV

另固定一份持续维护的公开服务端源码：

- 仓库：[BismarckDD/Stoneage](https://github.com/BismarckDD/Stoneage)
- 固定提交：`2f736808ff4361f5429ee919b718c88fabb60346`（2026-09-20）
- 文件：`server/gmsv/npc/npc_exchangeman.c`
- Git blob：`019a9578b122773df90442719ece50ad79fbe1b4`
- 文件长度：136,217 B
- [固定提交原文件](https://github.com/BismarckDD/Stoneage/blob/2f736808ff4361f5429ee919b718c88fabb60346/server/gmsv/npc/npc_exchangeman.c)
- [仓库 README](https://github.com/BismarckDD/Stoneage/blob/2f736808ff4361f5429ee919b718c88fabb60346/README.md) 声称其服务端 DATA 兼容官方 1.82–8.5；同时说明服务端为 x86_64、客户端为 x86_32 的现代工程配置。

**证据分类：多版本 DATA 兼容的现代服务端实现，不是官方 1.82 原始源码或 1.82 同构建二进制。** README 的兼容性声明不能替代文件来源、编译版本与部署身份认证。

固定源码中可直接复核：

- `NPC_EventAdd` L2304 检查 `NPC_ItemFullCheck`；L2459 检查 `NPC_EventAddItem` 返回值；L2457、L2488 的 `NPC_RandItemGet` 调用不检查返回值；L2398、L2468 的 `NPC_EventDelItem` 调用不检查返回值。
- `NPC_AcceptDel` L2749 检查 `NPC_ItemFullCheck`；L3049、L3078、L3084 对 `NPC_EventDelItem`、`NPC_RandItemGet`、`NPC_EventAddItem` 的调用均不检查返回值。
- `NPC_EventAddItem` L3718 起的实现会在物品创建或当前物品入包失败时返回 FALSE，并清理当前新建物品；未见回滚之前循环已成功入包的物品。
- `NPC_EventDelItem` L3431 起的实现末尾返回 TRUE；常规扫描分支没有将未找到足量物品转成 FALSE 的路径。启用 `_ITEM_PILENUMS` 时，非 Break 路径还可能转入堆叠删除函数，必须视编译宏而定。
- `NPC_EventWarpNpc` L104 起仍以 NPC 的 `meindex` 调用 `CHAR_warpToSpecificPoint`；`NPC_RequestMain` L504 起检查 talker 的 NOWEVENT 并选择窗口 0/1。

### 两份公开源码与混合 2.5 原生二进制的交叉结论

2012 历史源码、2026 多版本兼容源码与已保存混合 2.5 GMSV 原生调用者证据，在以下方向上相互一致：AcceptDel 的多个物品 helper 返回值可能不向上层传播；EventAdd 的物品发放检查与随机物品调用检查并不统一；多物品发放缺少明显整体回滚路径；WarpNpc 实现移动 NPC 本体。

但 2012 源码、2026 兼容源码和混合 2.5 保存二进制是三个不同来源层。相似的函数名和控制流不能证明它们属于同一官方版本，也不能补齐 1.82 的原始部署身份。特别是 DelItem 的缺件返回行为、堆叠分支和容量判定存在实现差异，必须留在各自来源层。

## 大陆 1.82 原件获取线索（尚未取得）

找到石器时代 LA 论坛 2018-04-03 发布的主题《石器时代1.82客户端源代码+服务端源代码+DATA》：

- [主题正文](https://shiqi.la/tdsq-15703-1-1.html)
- 主题声称包含 1.82 客户端源码、服务端源码及 DATA。
- 游客可见正文明确显示附件/下载信息被“回复后可见”门禁隐藏；当前公开抓取只可读主题说明，未获得下载 URL、文件名、大小、哈希或压缩包字节。
- 主题第 22 页可读的后续回复仅是讨论/感谢，没有出现公开下载地址：[第 22 页](https://shiqi.la/tdsq-15703-22-1.html)。

因此它是**高相关的待取证线索，不是已取得的来源文件**。不得猜测隐藏链接，不得将主题标题作为文件版本认证。后续优先在有授权的账号环境取得附件，再逐项验证归档结构、客户端/服务端构建身份、GMSV PE/ELF、源码文件清单、DATA 绑定及版本标识。不得代用户在论坛发帖、购买或使用其账号。

## 结论与下一步

- 新增了一份可直接读取的 2012 年公开 GMSV 历史源码比较对象，并固定提交与文件 blob。
- 它为任务交换返回传播、随机物品调用、NPC Warp 对象等提供了独立源码线索；没有改变混合 2.5 已验证结论，也没有关闭大陆 1.82 版本缺口。
- 下一步继续寻找无需用户账号操作的公开镜像、原始构建或同版可验证来源；并在可用的本地原件恢复后，按函数逐项比较 `NPC_EventAdd`、`NPC_AcceptDel`、`NPC_EventAddItem`、`NPC_EventDelItem`、`NPC_RandItemGet`、旗标 helper 与调用者分支。
- 在同版原件取得前，混合 2.5 结论保持版本隔离；不把 2012 源码、后期公开源码或社区保存载体冒充官方 1.82。
- 未启动服务端/客户端，未读写玩家存档，未修改 NPC/PET/地图/装备冻结模块，未触发真实游戏奖励或删除操作。
