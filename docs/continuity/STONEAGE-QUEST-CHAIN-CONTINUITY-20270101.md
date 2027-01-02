# QUEST_STORY｜现有任务链联合验收与未决服务边界（2027-01-01）

## 本文范围

本记录将已验收的可玩路线、任务交换事务和 3/5 号守点研究分开。所有路线都属于 PC 后期社区参考资料限定的现代单机重构观察；不能据此认证 JSS 1999、台湾 1.0 或大陆 1.82 的官方同部署行为。不得把隔离档案、合成输入或现代回放说成用户实机通关。

## 已联合验收的任务链

来源为 [四轮可玩路线回执](../../research/recovered/STONEAGE-QUEST-PLAYABLE-ROUTES-20270101.json)，Git blob `98a53eb959f21c88e715f631333c571a0d189f02`。四轮记录的来源摘要一致；详细作业见 [#1591](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53117539848/job/164485134668)、[#1592](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53121086148/job/164496292080)、[#1593](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53125512682/job/164510144468)、[#1594](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53131941421/job/164530238364)。

| 出生村 | 任务链 | 事务 | 临时存档读回 | 行走步数 | 结束标记 |
|---|---|---:|---:|---:|---|
| 第三村 | 1→6（发宠奖励只读停点）→7→8 | 7 | 7 | 2,110 | 完成 1、7、8；进行 6 |
| 第四村 | 1→6（发宠奖励只读停点）→7→8 | 7 | 7 | 1,934 | 完成 1、7、8；进行 6 |
| 第三村续接 | 17 号材料门 | 1 | 2 | 1,668 | 完成 1、7、8；进行 6、17 |
| 第四村续接 | 17 号材料门 | 1 | 2 | 1,666 | 完成 1、7、8；进行 6、17 |

1→6→7→8 使用原来源限定的现代 UI、实际桌面点击与临时文件存档读回。每个出生档各 7 次事务、7 次读回；第 6 号宠物奖励仅作只读接触，不生成宠物。随后 17 号只验证接取及材料门停点，没有取得材料、执行传送或战斗。没有注入 2414 等任务材料。父存档保持不变。

独立出生路线还包括：第三、第四村的 1 号任务各完成接取、交付、凭证返还；第一、第二村的 2 号任务各完成接取与异地交付。分别读档 8 次、4 次。它们与上述连续链的出生前置和存档边界分开统计，不合并成同一自然路线。

## 任务交换事务覆盖

同一回执记录 55 个站点—输入样例，覆盖 12 个站点、14 个原脚本段，其中 6 个关键词输入。55 个样例均完成事务与临时存档读回。此数字是站点输入样例，不是 55 条独立任务链，也不代表全部任务覆盖。原始任务文字和关键词仅在受控私人来源绑定时读取，不进入公开回执。

## 3/5 号守点边界

3/5 号相关研究保持独立，不并入上面的 1/6/7/8/17 任务链：

- 已验收守点北侧现代路线及两个方向门的受控行走；路线起点使用明确的位置夹具，不证明出生自然抵达或原守卫已清除。
- 原 `_CHAR_walk` 的局部指令区间已测得：四个 type/event 输入中只有 type=20、event=2 到达局部坐标写入和通知；19/2、20/5、21/2 在局部拒绝出口返回。
- 该局部证据不等于完整移动函数、外层遇敌条件、实际战斗、守卫清除或生产状态改变。战斗仍锁定，守卫格不移除。

## 仍未闭合的任务服务

当前交付条件目录中，241 个确认后服务停点已按服务入口分类：

| 服务入口 | 条件组 |
|---|---:|
| 队伍检查 | 78 |
| 随机物品 | 76 |
| WarpNpc 服务入口 | 70 |
| 发宠 | 17 |
| 合计 | 241 |

这些记录只证明脚本执行到相应服务边界。服务返回、目的地、随机结果、宠物入队、后续任务标记和真实存档后态均不能从入口推断。特别是第 6 号宠物奖励的 `GetPet:44` 不得以相邻的 `_NPC_EventAddEgg` 分析替代；后者不是 `_NPC_EventAddPet` 的已验证实现。PET 模块保持冻结，本任务项目只保留调用来源和未决接口。

## 下一工作包与准入条件

1. 从 241 个停点中按脚本、段序、条件组、同输入回执及服务入口建立精确交叉索引，优先查找可由现有公开来源独立验证的队伍检查和非冻结服务。
2. 对 `_NPC_EventAddPet`、`_NPC_RandItemGet`、`_NPC_EventWarpNpc` 分别保留不同返回契约；不得共享一个假定成功的占位返回。
3. 优先补足无需解除 PET、地图或战斗冻结即可完成的任务源批次，并评估其是否能安全接入现有统一运行栈。
4. 只有原始服务返回、输入身份和后态均有证据，才扩展事务；否则保留只读入口和 OPEN 状态。

禁止以任务编号、条件组数、样例数或事务数计算全游戏完成百分比。当前没有经定义和验收的全部独立任务链清单，整体完成率仍未知。


## 队伍检查服务：已知谓词与未知返回分开

另对照两个独立任务来源：

1. **15/16 号来源谓词试验**（`STONEAGE-QUEST-REQUEST-ROSTER-20261226.json`，blob `58ac02ac80f93ad3a10e7dd29aa428c0b192fd6a`）绑定两个原站点、8 个原始条件表达式。受控输入显示：
   - 15 号分支 `PET>14-74`：以字段输入 `(53=74, 67=0, 8=15)` 可进入报价首窗；阈值相等 14、编号不符、字段 67 改为 1 或五个成员均不匹配时，不进入该首窗。四个不匹配加第 5 个匹配的输入仍可进入首窗。
   - 16 号分支 `PET>29-191`：以 `(53=191, 67=0, 8=30)` 可进入首窗；相等 29 和上述不匹配对照不进入。
   - 观察到的字段读取顺序为 53、67、8，并在重复扫描中再次出现。这些字段在当前任务原始部署中的语义仍未认证；后续源码比较对字段的候选映射另见下节。该批没有确认交付、奖励、宠物转移或玩家写入。
2. **三脚本非数字 DelPet 交付分支**（`STONEAGE-QUEST-REQUEST-ROSTER-DEBITS-20261226.json`，blob `c49878bf5f85c366a4edb4d88d63741e1cb3502c`）：精确覆盖 3 个脚本、6 个段、30 个条件组。30/30 打开确认页并回复，30/30 均止于 `_NPC_PetLvCheckType2`；调用前没有清格，未进入物品扣除，也没有服务返回或完成后态。不能把条件中出现的 `DelPet` 当成已经删除宠物。
3. 另有 63 组任务请求服务决策，`_NPC_PetLvCheckType2` 有 9 个不同段位置、12 次停点观察；它们与上述 30 组不同范围，不相加为独立任务数。当前回执中三类服务（发宠、队伍检查、随机物品）均为 0 个已验证服务返回。

这使队伍检查具备了**部分原条件与受控输入边界**，但没有获得原服务的返回契约。不得将现代谓词夹具直接实现为生产服务，也不得仅凭函数名把字段 8 解释成等级、字段 53 解释成宠物模板或把字段 67 解释成固定标记。


## PET 服务的后续源码比较：仅作竞争假说，不提升原任务证据

复用既有 PET43 派生审计（工具 `tools/stoneage_pet_high_first_43_source.py`、独立验收 `tools/stoneage_pet_high_first_43_accept.py`），其比较对象是后期公开源码仓库固定提交 `1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56`，文件 blob 分别为 `npc_exchangeman.c=5d74290ed6f27163e0698b4375d5dc5e187c77c4`、`enemy.c=65e5a2e352253a214407f07425427f539db5e863`、`util.c=c1e0530194839585281288750fd37a566997f812`。这不是当前任务来源所认证的同一编译版本或同一官方部署。

这份比较代码能支持的有限事实：
- 本轮从固定源码文件 `gmsv/src/npc/npc_exchangeman.c` 直接提取并复核了 `NPC_PetLvCheck`、`NPC_PetLvCheckType2`、`NPC_AcceptDel`、`NPC_EventDelPet`、`NPC_EventAddPet` 五个完整函数体。此为后续源码的逐函数阅读，不提升为当前原任务部署。
- 在该后续实现中，`NPC_PetLvCheckType2` 明确读取 `CHAR_PETID`、`CHAR_ENDEVENT`、`CHAR_LV`；`PET>14-74` 被拆为等级严格大于 14、宠物 ID 等于 74、且 `CHAR_ENDEVENT` 等于调用 mode。若 `CHAR_WORKSHOPRELEVANTSEC==1`，还额外比较 `Pet_Name` 与宠物使用名。相应地，15/16 号受控 roster 输入的字段 53/67/8，在这份后续代码中分别对应 `CHAR_PETID/CHAR_ENDEVENT/CHAR_LV`；但**这只是后续代码对照映射**，不是原 mixed25 二进制字段布局已认证。
- `NPC_PetLvCheck` 对相同条件做数量计数；`*1` 在该实现中是需要匹配的宠物数量。它按宠物栏遍历，达到指定数量后通过。不能把这个解释直接移植到原版本而不先确认原函数一致。
- `NPC_AcceptDel` 的后续实现顺序是：先 `NPC_ItemFullCheck`，再处理 `DelPet`，随后 `GetStone`、`GetPet`、`DelItem`、`DelStone`、`GetRandItem`、`GetItem`。函数中可见前序操作后续失败即返回的路径，但此处没有证明原版本服务端的事务回滚或持久化行为。
- `NPC_EventDelPet` 在该实现中会处理骑乘/默认宠物状态，并在战斗状态下拒绝删除；`NPC_EventAddPet` 会先检查宠物栏空位，再将参数按候选列表处理，以 `ENEMY_ID` 搜索敌人记录并调用 `ENEMY_createPetFromEnemyIndex`。因此该实现的 `GetPet` 参数属于 `ENEMY_ID` 命名空间，**不能直接当作 enemybase 宠物模板 ID**。对当前任务的 `GetPet:44`，仍缺同版本 ENEMY_ID→enemybase 模板的绑定与实际返回。

因此，第 6 号任务 `GetPet:44` 仍不能解释为“发放宠物模板44”，也不能据后续源码计算随机概率、确定候选池或声称宠物已入队。PET 冻结保持不变；只有取得当前来源对应的原始函数/参数绑定及可验证的服务后态，才可将这些比较假说升级为任务实现依据。


## 随机物品与 WarpNpc 服务的后续源码比较

继续读取同一固定后续源码文件的 `NPC_RandItemGet`、`NPC_EventAddItem` 与 `NPC_EventWarpNpc` 完整函数体：

- 后续 `NPC_RandItemGet`：按 `GetRandItem` 候选数量生成一个 1-based 列表位置，取对应条目；先创建物品，再加入玩家物品栏。候选数为 0、创建失败或插入失败会返回失败；插入失败路径会销毁刚创建的物品。此实现不能给当前 76 个 `_NPC_RandItemGet` 停点补随机结果，也不能只凭列表长度推导原部署概率。
- 后续 `NPC_EventAddItem`：按逗号列表逐件创建并加入玩家物品栏；带 `*` 的项按数量循环；创建或插入失败会返回失败，插入失败会清理新物品。它与随机物品服务是不同函数，不得混为同一奖励类型。
- 后续 `NPC_EventWarpNpc`：读取 NPC 自身的 `CHAR_WORK_EVENTWARP`，从 `floor.x.y` 逗号列表中选择下一项，更新 NPC 自身的工作计数，并调用 `CHAR_warpToSpecificPoint(meindex, floor, x, y)`。该函数参数是 NPC 的 `meindex`，不是玩家 `talker`；在这份后续实现中，它移动的是 NPC，不是玩家。

因此，本项目 70 个 `transfer` 停点暂统一称为 **WarpNpc 服务入口**，只代表到达该调用前；不得把它们解释成玩家传送、目的地已确认或地图状态已改变。76 个随机物品停点仍没有服务返回或随机物品后态。以上全部是后续源码比较，不证明当前 PC 混合25载体或官方 1.82 使用了完全相同实现。


固定源码的逐函数定位（同一 commit `1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56`）：[NPC_EventWarpNpc L228](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L228)、[NPC_RandItemGet L2890](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L2890)、[NPC_AcceptDel L2951](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L2951)、[NPC_EventDelPet L3318](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L3318)、[NPC_EventAddPet L3390](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L3390)、[NPC_PetLvCheck L1087](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L1087)、[NPC_PetLvCheckType2 L1188](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L1188)、[NPC_EventAddItem L3876](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L3876)。行号只定位固定后续源码，不构成当前原始二进制的版本等同性证明。


## 2027-01-01｜241个服务停点原脚本参数交叉索引（待CI复验）

新增 `tools/stoneage_quest_service_operand_crosswalk.py`，将每个停点以 `(script, ordinal, group)` 唯一键回连到冻结任务目录的原脚本段，并再次核对源文件 SHA、段序、EventNo、ACCEPT 类型、条件摘要及服务操作字段。索引只输出操作数 SHA、字节长度、数值字面量、条件摘要和来源观察位置，不公开原任务对白或整段原文。

服务操作分型保持独立：队伍检查→`DelPet` 条件入口；随机物品→`GetRandItem`；WarpNpc→`NpcWarp`；发宠→`GetPet`。重复操作数按原出现顺序保留，不压成单值。索引明确标记所有241组均无已观察服务返回、目的地、玩家写入或任务完成证明。

配套 `tests/test_stoneage_quest_service_operand_crosswalk.py` 已接入 R3 工作流。待该工作流对当前 HEAD 实际运行并通过后，才将此交叉索引登记为已验收；失败时按原脚本版本、操作数数量或字段差异逐项修正，不放宽来源身份门禁。

## 2027-01-02｜241个确认后服务停点来源交叉索引验收通过

专项工具 `tools/stoneage_quest_service_operand_crosswalk.py` 与测试 `tests/test_stoneage_quest_service_operand_crosswalk.py` 已在精确提交 `5e7ceed5b3e2b762884b7fadbca8ec751244c68c` 的 GitHub Actions push run `53254949683` / job `164920561647` 完成验收（success）；同一提交的 R3 治理 run `53254949657` 亦通过。测试确认 241 个唯一目标组均绑定精确原始脚本段、脚本 SHA、段 SHA、条件摘要及相应服务指令；分型为队伍检查78、随机物品76、WarpNpc70、发宠17。修订期间修复了历史来源报告字段结构（commands/actions/controls）、额外控制字段、复合参数及重复指令计数口径。此验收只确认静态来源和操作数交叉索引，不证明服务返回、实际目的地、随机结果、宠物入队、玩家写入或任务完成。

下一工作包转入**服务返回证据分层**：逐类检查已有受控试验和原始/后续源码，分别标明入口、调用、返回值、状态写入、持久化读回；仅接受与当前原始载体/版本有明确绑定的证据。既有后期公开源码只能作为比较假说，不提升为混合25当前部署事实。优先从非冻结的随机物品和 WarpNpc 入口开始；队伍检查保留已测谓词与未知返回的区分；发宠仍受 PET 冻结约束。任何没有观察到的返回和后态继续记为 OPEN。整体完成率仍未知。

## 2027-01-02｜服务返回证据分层复核（不提升为服务成功）

对既有独立试验逐项复核后，当前可确认的证据层级如下：

- **241组总入口索引**：已由精确原脚本段与操作数交叉索引验收；服务调用本身未执行，报告对所有条目均保持 `service_return_observed=false`、`player_write=false`、`task_completion=false`。
- **WarpNpc 前缀试验**：`STONEAGE-QUEST-TRANSFER-PREFIXES-20270101.json` 固定输入回执覆盖69组、45段、10脚本；每组只测到 `_NPC_EventWarpNpc` 之前的物品清理/创建/插入回调，包含普通、创建失败、插入失败三种夹具。测试明确没有 `post`、服务返回或目的地。普通夹具中60次清理、69次插入只是服务前置库存回调，不是传送服务结果；因此不能称69次传送成功。
- **队伍/随机/发宠请求决策试验**：`STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json` 覆盖63组，261次扫描；最终扫描保留正确选择，均未进入 `AcceptDel`，返回字段为空。停点分布为 `_NPC_PetLvCheckType2` 9段、`_NPC_EventAddPet` 17段、`_NPC_RandItemGet` 33段。随机分支中有26组发生服务前物品栏清理、5组有扣除回调但未清格、3组未进入扣除；这些都不是随机物品服务返回或奖励到账。
- **后期公开服务端源码**：WORLD07/PET43/PET44等固定提交只提供后续实现的比较线索；不能替代当前混合25载体的原始 handler、部署绑定和服务后态。发宠仍受 PET 冻结约束，不在本任务主线中启用。

因此当前明确缺少的不是更多入口计数，而是与当前原始版本绑定的服务处理函数及其返回/写入路径。后续按服务分别追踪：`_NPC_RandItemGet` 的实际处理器与随机候选读取、`_NPC_EventWarpNpc` 的实际处理器和移动对象、`_NPC_PetLvCheckType2` 的真实返回契约；若只有后期源码则维持比较假说。所有现代夹具必须止于已证边界，禁止为通过测试而合成成功返回。

## 2027-01-02｜当前混合25保存载体的服务端处理器可用性核查

对固定 R18 清单 `STONEAGE-MIXED25-SERVER-FULL-SOURCE-R18.json`（Git blob `f4ac9b805724bcd847c9632cad3c35bc4309a526`）的 `all_server_occurrences` 逐项筛查：清单共 2,245 个服务端保存文件；按 `.c/.h/.cpp/.cc/.exe/.dll/.so/.a/.lib` 扩展名筛查仅 1 个 C 文件 `npc/doujyou/mkarg.c`，没有 `npc_exchangeman.c`、`NPC_RandItemGet`、`NPC_EventWarpNpc` 或 `NPC_PetLvCheckType2` 对应处理器源文件，也没有可用于当前载体的服务端可执行文件记录。R18 自身还明确标注 `early_official_server_roster_restored=0`、`early_official_quest_master_restored=0`，来源是社区保存混合包而非认证的官方干净构建。

这给出一个有边界的结论：**在当前已保存并哈希核验的混合25服务端文件集合内，无法取得上述服务处理器的同载体实现**。这不证明处理器在历史服务器中不存在，也不证明后期公开源码一定不同；它说明不能用当前保存包内不存在的函数体去认证返回契约。仅有任务脚本的 `_NPC_*` 调用名和操作数，不足以还原底层服务函数。

| 服务 | 当前可证范围 | 仍缺证据 |
|---|---|---|
| `_NPC_RandItemGet` | 76个入口的脚本/参数交叉索引；部分服务前库存前缀夹具 | 当前载体 handler、候选选择、返回值、物品写入与存档读回 |
| `_NPC_EventWarpNpc` | 70个入口的脚本/参数交叉索引；69组服务前物品回调前缀 | 当前载体 handler、移动对象、目的地推进、返回值与后态 |
| `_NPC_PetLvCheckType2` | 78个入口；部分原条件谓词及受控输入边界 | 当前载体字段布局、真实返回契约和调用方后续分支 |
| `_NPC_EventAddPet` | 17个入口及参数来源；PET既有后续源码比较 | 当前载体 handler、敌人实例命名空间绑定、宠物栏写入及后态；PET冻结仍有效 |

**停止条件与继续路径**：对当前混合25载体不再重复搜索已完整哈希清单中不存在的 C handler；除非出现可认证的新原始文件/同版本源码、对应二进制及符号/反汇编证据，或版本明确绑定的运行观察。当前可继续的工作是：整理 241 个入口按服务/参数形态/前缀观察状态的批量索引；复核现有现代夹具只验证服务前状态；对后期源码比较单独标记版本与命名空间差异；把四类 handler 缺口保留为 OPEN。不得为了完成任务模块而模拟成功返回。该结论不解除任何模块冻结，也不把任务整体完成率设为已知。

## 2027-01-02｜241组参数语法分类首轮验收与分类器纠错

在提交 `2f728f62a5252b8a4c2ee4b102a900bfd009ff81` 上，`QUEST_STORY service operand crosswalk` run `53256011544` / job `164923943320` 与 R3 governance run `53256011591` / job `164923943770` 均完成 success。该轮确认 241 组参数语法形态汇总覆盖全部目标，且每组仍明确无服务返回、玩家写入或任务完成证明。

复核分类器源码时发现整数正则被错误双重转义，导致纯整数可能落入 `opaque_literal`。已修正为标准整数匹配，并增加精确边界测试：正/负整数、逗号列表、平面/嵌套 JSON 数组、JSON 对象、空值、科学计数法、小数及普通不透明文本。修复提交 `7b1edcd1459fc7723fc5cdf72ac29539922422b3`，新增测试提交 `c29dea561cdd264a923ac41d6ec3df61688e4d43`。两项新提交的专项与治理 CI 尚待运行，不将上一轮成功外推为本轮已通过。


## 2027-01-02｜REQUEST/ACCEPT碰撞组的来源家族绑定与物品引用线索（CI待验收）

新增候选矩阵和来源家族绑定审计：27个未决ACCEPT开窗按既有QUEST09/11/12/13/15/16/21/22/26/31及Integration112/65报告分配到12个来源家族；目标为核验27个ACCEPT文件及全部38条REQUEST候选文件（12条唯一编号组候选+26条碰撞组候选）的路径与SHA。来源报告均属于社区保存的混合25资料或来源未定材料，不提升为官方早期部署。新工具/测试已接入专项CI，当前尚无本轮最终验收结论。

双向物品操作引用的首轮可区分线索：

- 开窗24（QUEST13）：`jaruga/event/event07_1` 的REQUEST含 `GetItem:2425`；`jaruga/event/event07_2` 的ACCEPT含 `DelItem:2425`。这是来源脚本层面的物品引用交集。
- 开窗47（QUEST26）：候选REQUEST `sainasu/event/event02_2` 含 `GetItem:2415`，与 `sainasu/event/event02_1` 的ACCEPT条件 `ITEM=2415` 及 `DelItem:2415` 同号；同脚本候选 `event02_1 REQUEST GetItem:2414` 则不与该ACCEPT的2415条件/扣除项重合。

这些交集仅支持提高相应候选的来源核查优先级，不证明REQUEST实际开启了特定ACCEPT，不证明物品已转移或任务完成。其余碰撞组仍按条件、标志、物品和来源身份保留竞争假说。

编号计数口径复核：15个碰撞开窗涉及7个不同编号组；按唯一编号组去重的静态REQUEST×ACCEPT笛卡尔候选数为28；将同一编号组在多个开窗重复累计为68。26是“开窗×REQUEST候选”比较条数。三者均不是独立任务链数、执行次数或完成率。当前所有27个开窗仍无新增直接回复见证，服务返回、玩家写入和任务完成数仍为0。

旧提交 `3ff86d6957c29d27e4ee43eebfec3a9d48c00295` 的CI仅因旧测试把重复开窗计数误断言为52而失败；后续修订已区分唯一组28与重复累计68，须等待最新HEAD完整通过后再登记验收，不将旧失败或后续排队外推为通过。


## 2027-01-02｜碰撞候选矩阵的条件分支与标志读写方向扩展（CI待验收）

为避免将逗号分隔的OR分支压平，矩阵新增 REQUEST×ACCEPT 条件分支逐组比较：逐一保留请求分支号、接受分支号、各自去重条件项数及精确交集；条件文字未提取则整组比较保持NULL。另将条件项去重数量与原始出现次数分开统计，防止重复条件被误计为独立条件。

标志分析拆分为 REQUEST/ACCEPT 的 ENDEV、NOWEV 读取项与 EndSetFlg 写入项，分别输出 REQUEST写→ACCEPT读、ACCEPT写→REQUEST读、双方写入同号三类交集；任一侧条件文字未提取时，相应读取关系保持NULL。以上仅是静态来源关系，不代表标志在运行时的状态或执行先后。

候选矩阵每条记录现同时保留 REQUEST 与 ACCEPT 的原脚本文件SHA、段SHA、条件SHA；专项回归测试检查文件身份、分支组合数、未知值保留、物品交叉引用及标志方向，不把同号/同路径/操作数相同提升为唯一配对。最新提交须由专项CI通过后才登记验收。


同轮代码复核又发现标志条件五元组的索引语义：条件项结构为 `[field, comparison, number, secondary, quantity]`，标志编号必须取第三项（索引2），不能取比较符号（索引1）。已修正 REQUEST/ACCEPT 标志读取编号提取，并增加整数类型断言；汇总另将条件文字缺失的读写关系单列为 unavailable，不计作无匹配。当前代码和回归测试等待最新专项CI验收。


进一步收紧标志语义：EndSetFlg写入引用与条件读取字段分开记录；ENDEV与NOWEV不再合并成一个标志集合。矩阵分别输出 REQUEST/ACCEPT 两侧的 ENDEV、NOWEV 数值引用交集，并把缺失条件文字导致的未知项单列。交集仅是数字引用比较，不声称 EndSetFlg 的真实运行语义，也不推断两个字段等价。


## 2027-01-02｜QUEST13/QUEST26候选物品的原始itemset行身份复核（专项CI待验收）

进一步对照两份来源家族报告的 `itemset.txt` 原始行SHA、图像别名与候选PNG：

- QUEST13/QUEST26 的物品2414指向同一原始itemset行SHA、同一图像别名24130及同一候选PNG。这证明两份报告引用的是同一份保存载体中的同一物品行；不证明官方部署身份。
- QUEST26物品2415与QUEST13物品2424共享图像别名24173及候选PNG，但原始itemset行SHA不同；不能因图像相同合并为同一物品记录。
- QUEST13物品2425与2426共享图像别名24222及候选PNG，但原始itemset行SHA不同，同样保留为不同物品记录。

新增 `tools/stoneage_quest_collision_item_source_identity_crosswalk.py` 与回归测试，核验上述原始行身份和“图像别名/预览PNG不等于物品身份”的边界，并接入专项CI。该结果补充物品引用候选的来源判别，不证明REQUEST/ACCEPT配对或物品转移。


## 2027-01-02｜27个未决开窗的来源家族分支专项验收通过

GitHub Actions push run `53278364681` / job `164995093705`，提交 `b82d9822f3894dfd7aa4e31c6959b8f8d9a9dc83`，专项工作流整体 `success`。该轮逐项通过：57入口覆盖与去重位置、27开窗回复缺口优先级、REQUEST/ACCEPT来源语义交叉表、15碰撞开窗/26候选矩阵、27个ACCEPT与38条REQUEST候选家族文件SHA绑定，以及四个既有家族回执连接和QUEST11/12/16/13/15/22/21/26/31的全部分支连接。来源分支连接的目标总数覆盖27个未决开窗。

验收边界：该轮确认来源文件、原始脚本段和CREATE所有者连接一致；没有新增直接回复见证，不证明原客户端运行配对、服务返回、物品转移或任务完成。该成功提交早于后续OR分支矩阵、ENDEV/NOWEV分离、标志编号索引纠错及物品itemset身份交叉表，后续新代码仍须由最新专项CI独立验收。


复验补充：更晚提交 `be4ea0c775498a7fb3644d00c45ceb2760828827` 的 run `53278379135` / job `164995144663` 亦整体 `success`。该轮包含并通过碰撞矩阵、38条REQUEST候选家族文件SHA绑定、四个既有家族回执连接，以及QUEST11/12/16/13/15/22/21/26/31全部来源分支测试；未出现失败步骤。它确认静态候选与来源家族连接的完整专项包通过。后续新增的ENDEV/NOWEV分离、OR分支比较、标志索引修正及itemset身份交叉表不在该提交内，仍以新CI为准。


基线矩阵输出（run `53278379135`，提交 `be4ea0c775498a7fb3644d00c45ceb2760828827`）：15个碰撞开窗、26条逐开窗REQUEST候选比较；12条比较同脚本、12条存在精确条件项交集、2条存在物品操作引用交集；该轮26条比较均有条件文字可用。两条物品交集正是QUEST13/24与QUEST26/47。全体仍为0直接回复见证、0服务返回、0任务完成。该轮标志读取字段索引存在后续发现的提取错误，因此不采纳其标志匹配统计；后续已修正为ENDEV/NOWEV分列并须以新版CI复验。


R3启动回执容量修复验收：将R2活动入口压缩到约940字符并保留必需治理关键词，修复先前 `receipt too large`。提交 `61f60c9cbb6c43c23f1b3283b8a811ade606d304` 的治理 run `53279102048` / job `164997450686` 整体 `success`；精确HEAD、NPC/PET冻结收据、恢复范围门禁及PET远端历史pin检查均通过。后续R2活动入口仅作小幅断点更新，当前HEAD仍需最新R3回执复验。


## 2027-01-02｜标志读写按OR分支及字段操作符拆分（专项CI待验收）

候选矩阵新增 `flag_group_comparisons`：对每一组 REQUEST 条件分支×ACCEPT 条件分支，分别保留 ENDEV/NOWEV 的读取三元组（字段、比较符、标志号），并分别比较 REQUEST/ACCEPT 两侧 EndSetFlg 写入编号与对侧 ENDEV/NOWEV 读取编号。这样不会把 `ENDEV=7` 与 `ENDEV!=7` 混成同一种关系，也不会把不同OR分支合并。任一侧条件文字未提取时，分支级比较保持NULL。新增摘要统计和逐分支回归测试，检查摘要与分支明细一致。此项仍是静态数值引用比较，不推断执行先后或运行时状态。


## 2027-01-02｜QUEST13/QUEST26互补REQUEST/ACCEPT结构复原（专项CI待验收）

逐条读取原任务家族报告中的脚本事件，而非只比较物品ID，发现两组更完整的静态结构：

**QUEST26（sainasu/event/event02_1 与 event02_2）**

- `event02_1` REQUEST：`LV>0&SP=1,LV>0&SP=2`，`GetItem 2414`；其 ACCEPT：`NOWEV=2&ITEM=2415`，`GetItem 2414`、`DelItem 2415`、`EndSetFlg 2`。
- `event02_2` REQUEST：`LV>0&SP=0,LV>0&SP=3`，`GetItem 2415`；其 ACCEPT：`NOWEV=2&ITEM=2414`，`GetItem 2415`、`DelItem 2414`、`EndSetFlg 2`。
- 两侧 CLEAN 前置条件也互补：event02_1 在 `ENDEV=2`、`ITEM!=2414` 且 SP=0/3 时清标志2；event02_2 在 `ENDEV=2`、`ITEM!=2415` 且 SP=1/2 时清标志2。

因此静态脚本表现为双向物品引用结构：A侧REQUEST发放2414，对侧ACCEPT要求并扣除2414、再发放2415；反方向亦然。SP分组和CLEAN条件为结构性线索，但SP语义、参与者身份及运行时调用关系尚未由当前版本处理器/客户端实测认证。不得写成已经完成的双人交换。

**QUEST13（jaruga/event/event07_1 与 event07_2）**

- event07_1 的 event7 REQUEST 发放2425；event07_2 的 event7 ACCEPT 条件要求2414、2424、2425，扣除2425与2424并写入标志7。
- event07_2 的 event8 REQUEST 要求 `LV>0&ENDEV=7&ITEM=2414`，发放2426；event07_1 的 event8 ACCEPT 要求 `NOWEV=8&ITEM=2414&ITEM=2426`，发放1206、扣除2426并写入标志8。

这给出一个静态两阶段候选：event7的标志写入编号7，与event8 REQUEST读取的ENDEV=7同号；event8 REQUEST发放的2426又出现在event8 ACCEPT条件与扣除动作中。仍缺客户端实测、处理器/返回证据和状态持久化验证，不能认定真实顺序已经发生。

新增 `tools/stoneage_quest_reciprocal_request_accept_source_structure.py` 与回归测试，绑定四份脚本文件SHA及各事件段SHA，检查条件、物品操作、标志和SP原文，并接入专项CI。该报告只表达静态来源结构，不提升为运行配对、物品转移、服务返回或任务完成。


补充原始标志字段：QUEST26两侧ACCEPT都明确写入 `EndSetFlg 2`；对应CLEAN条件读取字面 `ENDEV=2`，但不据此宣称两者在运行时等价。QUEST13 event7 ACCEPT写 `EndSetFlg 7`，event8 REQUEST条件读取 `ENDEV=7`，event8 ACCEPT写 `EndSetFlg 8`。现已把这三个原始写入及同号引用加入结构报告和测试；`EndSetFlg` 与 `ENDEV` 的底层运行语义仍未认证。


## 2027-01-02｜QUEST26保存点位位索引与同载体原生回放交叉验收（专项CI待验收）

在固定后期 ExChangeMan 条件核与双站受控输入之外，新增同一保存 GMSV 载体的隔离原函数回放，提升证据等级但不改变部署身份边界：

- 精确载体 `gmsv.exe` SHA256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`（1,897,867B）；原保存归档 SHA256 `d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`。
- 在 Unicorn 隔离环境中对原生 `NPC_ExChangeManEventCheck` 逐一回放 field30=0..15，核对 QUEST26 两组 REQUEST 的选择分支；矩阵与SP位索引模型一致。
- 对原生 `_NPC_SavePointCheck` 以四个隔离新角色草稿分别检查位索引0..3，field30=1/2/4/8各只命中对应位；执行止于数组插入边界，不启动服务端、不连接客户端、不保存玩家档。
- 与原 QUEST26 CREATE、NPC、脚本和双站受控输入回执交叉核对。由此可说**该精确保存GMSV载体中的两个原生函数**支持位索引解释；不能说该GMSV已被认证为官方早期部署或实际服务实例。

工具/测试新增固定文件 blob 绑定，交叉表见 `STONEAGE-QUEST26-SP-BIT-SEMANTICS-CROSSWALK-20270102.md`。当前HEAD新增后必须由最新专项CI验收，未验收前不把新交叉表列为通过。历史固定后期源码对照仍保留为独立证据层，不覆盖原生回放结论。

## 2027-01-02｜QUEST26接受与清理旗标helper调用边界复核

同一保存 GMSV 的隔离探针补充了两类受控调用边界：

- 两侧 ACCEPT 受控路线均记录物品移除、创建、插入，随后到达 `_NPC_NowEventSetFlgCls(2)` 与 `_NPC_EventSetFlg(2)` 的helper回调。原始探针回调把前者记作 `clear(2)`，但这只是回调标签，不代表已经清除旗标；两个helper函数体均未执行。
- 两侧 CLEAN 在受控 field30=1/2 下均到达 `_NPC_NowEndEventSetFlgCls(2)` 入口，调用前无状态变化，探针在callee入口停止，没有执行清理。

固定后期源码比较显示：`NPC_NowEventSetFlgCls` 对 NOWEVENT 位作盲切换（XOR），`NPC_EventSetFlg` 设置 ENDEVENT 位，`NPC_NowEndEventSetFlgCls` 才条件性清理 NOWEVENT/ENDEVENT 位。**这只是固定后期源码中的函数体语义，不是保存GMSV helper函数体的直接回放。** 当前可证的是同一保存载体中helper调用名、参数和顺序；旗标实际变化、存档持久化与任务完成仍未证。

交叉表：`docs/continuity/STONEAGE-QUEST26-SP-BIT-SEMANTICS-CROSSWALK-20270102.md`。专项测试现加入回归，明确区分原始回调标签、helper身份和函数体语义来源；以最新 HEAD 的 QUEST_STORY 专项 Actions 后验为准。

## 2027-01-02｜未决 ACCEPT 的谓词等价受控回复复核

六字段输入严格比较后，进一步将目标 ACCEPT 的原始条件按 OR/AND 结构解析，并用独立受控回复记录重算目标输入与对照输入是否同时满足同一显式谓词。新增分析不是简单排除字段名，而是逐项验证谓词真值，并绑定原脚本 SHA、条件 SHA、来源家族报告、回复回执 blob、精确观察位置与 trace；排除故障夹具，保留原始状态差异。

当前锁定 7 个谓词等价受控响应组，覆盖开窗索引 8、10、11、12、47、57、58；其中 6 个仍属于活动待核开窗，索引 11 属于此前已单独审计的终态输入。7 组共绑定 7 条独立受控回复 trace、11 个来源位置。典型例子包括：QUEST26/47 的 field30 差异不在 ACCEPT 的 NOWEV/ITEM 谓词中；QUEST13/57 的等级差异不在其 NOWEV/ITEM 谓词中；QUEST11/8、10 与 QUEST12/12 的等级差异也不进入对应谓词；QUEST12/11 的终态条件和 GENOU/58 的 field17 差异另行保留。

这证明的是：在已提取的原始 ACCEPT 显式条件层面，目标初态与这些受控对照输入均满足对应谓词，且同一来源记录确实返回了窗口/选择结果。它**不证明目标开窗在历史玩家会话中收到该回复**，也不证明原生调度器派发、服务成功、任务连续完成或玩家存档写入。7 组目标状态仍不等于完整六字段状态相同；原始 27 个待核开窗的直接回复见证仍为 0，任务完成证明仍为 0。

实现已并入既有回复差异专项，而非另设重复工具：[工具](../../tools/stoneage_quest_nonstation_reply_gap_priority.py)、[测试](../../tests/test_stoneage_quest_nonstation_reply_gap_priority.py)。测试锁定 7 组名单、7 条 trace、11 个来源位置、谓词字段、活动/终态分层及证据边界。此后继续以专项 CI 的最新 HEAD 结果为准。

专项验收已通过：HEAD `5a12cc20a417ca00d9784c41efc4d5cda51c8a40` 的 QUEST_STORY 专项 Actions run `53291926530` 全部 31 个步骤成功；治理恢复 run `53291926538` 成功。回复差异报告摘要 SHA-256：`60c2a155bf18c7766b591215cae505e6498e9c9183e1bcf63d376cf3d27afecb`。本轮无玩家存档读写，未启用任务玩法。

## 2027-01-02｜23个未决ACCEPT的私人原NPC字节复核与REQUEST关系图

本轮从个人Library重新实际读取 StoneAge-CHAR01-mixed25-all-npc-original-private.zip：995,176B，SHA-256 c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f，2,205/2,205成员CRC通过。对23个待核ACCEPT目标覆盖的20个唯一脚本逐一核对完整文件SHA，并按原事件段SHA定位目标ACCEPT：**23/23文件SHA匹配、23/23 ACCEPT段SHA匹配**。这次只重读NPC ZIP，没有重拉361MB父RAR，也没有新取得GMSV原二进制字节。

有一项重要的源格式细节：giiru/event/garunaev6 的第3号源段是原文拼写为 EvebtNo 的MESSAGE段，目录正确保留其 EventNo=null、TYPE行及段SHA。它仍占用源段ordinal 3，因此目标ACCEPT应保持ordinal 6；若简单按含 EventNo: 的行计数，会漏掉该段并把目标误报为ordinal 5。现有目标编号没有错，错误来自过于简单的独立扫描器。目标脚本内还发现24个REQUEST段，分布于16个脚本；同脚本存在REQUEST不等于它已派发给目标ACCEPT。

随后以原来源目录81个REQUEST段、295个脚本文件、1,349个事件段为范围，逐项比较23个待核ACCEPT。纳入条件为：REQUEST与ACCEPT事件号相同，或REQUEST/ACCEPT六类数值物品引用有交集。得到**64条来源关系候选边**，涉及36个唯一REQUEST段，覆盖全部23个目标；其中32条事件号相同、42条存在至少一项物品引用交集、14条为同脚本关系。物品交集拆分为：REQUEST GetItem与ACCEPT ITEM条件29条、与ACCEPT DelItem 17条、与ACCEPT GetItem 7条；REQUEST DelItem与ACCEPT ITEM条件1条、与ACCEPT DelItem 1条、与ACCEPT GetItem 2条（分类可重叠）。这些数字是关系边数，不是独立任务数、执行次数或成功率。

较强的同事件号＋物品交集候选包括：
- #7：giiru/event/garunaev4 REQUEST给出2502，与 giiru/event/garunaev1 ACCEPT的ITEM条件/扣除2502相交。
- #9：giiru/event/garunaev1 REQUEST给出2501，与 giiru/event/garunaev4 ACCEPT的ITEM条件/扣除2501相交。
- #8/#10：garunaev2 的23号REQUEST与 garunaev3 ACCEPT、garunaev5 的24号REQUEST与 garunaev6 ACCEPT，均涉及2414。
- #24：event07_1 的7号REQUEST给出2425，与 event07_2 ACCEPT的ITEM条件/扣除2425相交。
- #41：ruri02 的39号REQUEST给出2699，与 ruri01 ACCEPT的ITEM条件/扣除2699相交。
- #47：event02_2 的2号REQUEST给出2415，与 event02_1 ACCEPT的ITEM条件/扣除2415相交；另保留同脚本REQUEST给出2414及既有双站证据。
- #57：event13_1 的13号REQUEST给出2431，目标ACCEPT会扣除2431，但2431不在该ACCEPT的显式ITEM条件内；不能把它误称为必要条件。
- #59/#60：event01_1 的34/33号REQUEST给出2603，与 event01_2 相应ACCEPT的ITEM条件/扣除2603相交。
- #14/#15：20501ev1/ev3的REQUEST、ACCEPT之间存在2463、2466、2465、2467、2484等多步物品引用交叉，保留为多段竞争假说，不压成单一线性任务链。

再把64条候选关系连接到原NPC CREATE来源位置。24个REQUEST脚本均有且仅有一个CREATE来源引用；20个目标脚本对应21个CREATE引用（seimu/event/event01_2有两个创建位置）。因此展开为72组REQUEST—ACCEPT NPC来源绑定对：14组指向同一CREATE身份，15组位于同一楼层，57组位于不同楼层，14组坐标完全相同，未解析绑定为0。另有1组是同楼层不同CREATE/不同坐标。QUEST26/47的跨站候选在原CREATE来源中分别绑定floor1000与floor2000；Garuna #7的REQUEST/ACCEPT候选分别绑定floor31003与floor31103。这是静态来源位置关系，不证明NPC实际生成、可达、可交谈或任务派发。

新增报告与复算：
- research/recovered/STONEAGE-QUEST-NONSTATION-PRIVATE-ARCHIVE-SOURCE-RECHECK-20270102.json
- research/recovered/STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json
- research/recovered/STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-NPC-SOURCE-BINDINGS-20270102.json
- 对应工具/测试：stoneage_quest_nonstation_private_archive_source_recheck、stoneage_quest_nonstation_request_accept_source_relation_candidates、stoneage_quest_nonstation_request_accept_npc_source_bindings。

专项CI HEAD 456b8f3238cb762c533e8791c117fe9181b876d2 的source branch inventory run 53299851322全部15/15步骤成功；治理run 53299851332成功。该轮通过的是来源哈希、REQUEST/ACCEPT数值关系和NPC CREATE位置复算，不是运行时回复验收。**直接回复见证仍为0，服务返回仍为0，任务完成仍为0。** 本轮没有读取/写入玩家存档，也没有启动游戏或服务端。

下一步按高优先级候选逐组复核REQUEST与ACCEPT的原始条件、旗标读写和NPC位置；优先10组同事件号且有物品交集的边，再核其余只满足单一数值关系的候选。若无新取得的同版本GMSV原字节或历史玩家运行记录，只能把结论留在静态来源层，不以受控夹具代替直接回复/服务返回见证。

## 2027-01-02｜10组高优先级REQUEST/ACCEPT原条件与假设状态兼容性复核

从原NPC ZIP中逐字提取10组“同事件号＋物品引用交集”候选的REQUEST/ACCEPT条件、原始命令、文件SHA、段SHA和条件SHA；并与NPC CREATE来源绑定交叉核对。10组涉及9个目标开窗，12组NPC绑定对（其中seimu/event/event01_2的两个ACCEPT创建位置均保留），所有条件文本SHA与来源目录一致。

10组的静态关系分层：
- **7组**：REQUEST的GetItem物品属于ACCEPT显式ITEM条件所需物品；代表2414、2425、2699、2415、2603等交集。
- **2组**：REQUEST给出的物品不在ACCEPT的显式ITEM条件内，但会被ACCEPT的DelItem额外扣除：20501ev1的2463、event13_1的2431。
- **1组**：REQUEST给出的2414与同NPC ACCEPT的GetItem奖励2414相同，但不是ACCEPT要求的ITEM；QUEST26另一站event02_2的REQUEST给出2415，才是event02_1 ACCEPT所需并扣除的物品。

另对10组条件执行OR/AND分支解析与抽象约束求解。结果为**10/10在假设REQUEST GetItem成功后，均存在使ACCEPT显式条件成立的抽象状态**。见证会预先设置ACCEPT所需的NOWEV/ENDEV旗标，并补足REQUEST没有提供的其他物品；REQUEST本身不负责写入这些预置旗标。此计算只证明条件在逻辑上不互相矛盾，且在假设发放后存在可满足状态；它不证明真实玩家曾处于该状态，不证明REQUEST派发、GetItem服务成功、旗标真实变化或后续ACCEPT实际收到。

新增报告：
- research/recovered/STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json
- research/recovered/STONEAGE-QUEST-NONSTATION-PRIORITY-CONDITION-COMPATIBILITY-20270102.json
- 对应工具/测试：stoneage_quest_nonstation_priority_request_accept_raw_conditions、stoneage_quest_nonstation_priority_condition_compatibility。

专项CI提交 HEAD d6b9c6d6ea94e40c0357722e488bedcc9b24f63a 的source inventory run 53301046338全部19/19成功；R3治理run 53301654363全部11/11成功。该阶段验收的是原始条件、来源段哈希、NPC绑定和抽象可满足性。**直接回复见证仍为0，服务返回仍为0，任务完成仍为0。** 未读写玩家存档、未启动游戏或服务端。

下一步不再重复增加静态候选计数，而是转向REQUEST/ACCEPT的实际分派机制与旗标写入契约：优先核实原生REQUEST/ACCEPT入口是否会自动设置NOWEV/ENDEV、GetItem的真实返回/失败处理、ACCEPT分支调用顺序。当前个人Library本轮可重新读取的是NPC ZIP；没有重新取得父RAR或同版本GMSV原二进制字节。因此在新原件或可认证的历史运行记录出现前，相关结论继续保持OPEN，不把假设状态当作游戏实测。

## 2027-01-02｜295份原任务脚本精确重建与事件旗标写入全量复核

本轮读取个人Library中的私有观察包 StoneAge-QUEST01-private-original-source-observer.zip（100,574B，SHA-256 920e431fd972c58b2f94aba2997ce9415f77d71baf14d6e07fd26914b9729818；ZIP CRC通过），其中HTML成员577,177B，SHA-256 b69d1275ca1596fe4c0e7aab7af61d222996afeb754b2f2246894a996847b15d。将295份嵌入脚本文本重新编码为CP950后，**295/295文件大小与原SHA-256完全匹配**；按原EventNo/TYPE/EventEnd边界复核，**1,349/1,349事件段SHA、条件SHA、TYPE和EventNo全部匹配**，0差异。该观察包声明源自后期社区混合25保存RAR，不等于官方版本认证；本轮没有重新提取父RAR，也没有重新取得完整GMSV原二进制。

全量事件类型：REQUEST81、ACCEPT494、MESSAGE769、CLEAN5。EndSetFlg实际出现于**76个事件段**（REQUEST1、ACCEPT75），总计79个数字旗标操作数。先前“80段/79个ACCEPT”的说法把操作数和事件段混为一谈，现已纠正。另发现原目录的标量解析器漏掉3个双值CSV ACCEPT：king/event69_11的[122,123]、sainasu/event/event10的[10,12]、sainasu/event/event11的[11,12]；原文均为有效数字，不是非整数。既有request flag writers工具已为这3项保留multi_setters来源，本轮新增独立CP950精确字节复核确认其原始文本与目录一致。

REQUEST侧唯一EndSetFlg写入为extra/event/marju01的EventNo38、EndSetFlg37；它要求NOWEV=37并扣除2687、发放2697。QUEST19原报告已保存其跨NPC链：extra/event/marju的EventNo37 REQUEST提供2687，EventNo38 ACCEPT要求ENDEV37并写入38；marju01的EventNo38 REQUEST再写入37；下游marju02等袋子NPC要求2697并扣除。各NPC静态创建楼层分别为1300、119、122。该链说明源文件中确有REQUEST写旗标的例外，但不证明这些NPC交互的实际顺序、旗标自动生命周期或服务成功。

回看本轮10组高优先级REQUEST/ACCEPT候选：10个REQUEST均无EndSetFlg，10个ACCEPT均写入与自身EventNo相同的EndSetFlg；其中8个ACCEPT条件含NOWEV=EventNo，2个含ENDEV条件。固定后期源码对EndSetFlg的NOWEVENT XOR/ENDEVENT写入规则仅作比较，不得直接套作混合25服务端事实。

新增精确复核报告：research/recovered/STONEAGE-QUEST-SOURCE-OBSERVER-EXACT-BYTE-AND-FLAG-WRITE-CENSUS-20270102.json；工具/测试 stoneage_quest_source_observer_exact_byte_flag_write_census 已纳入专项CI。source inventory run 53303876657（22步）与治理run 53303876685均success。直接回复见证、服务返回、任务完成证明仍为0；未读写玩家存档、未启动游戏或服务端。

下一工作包：停止继续堆叠静态候选数，专查混合25的NOWEVENT/ENDEVENT自动设置与清除入口、REQUEST返回前后的旗标写入顺序，以及EndSetFlg对EventNo=-1和跨事件旗标的处理。先复核既有flag-writer索引与QUEST19/QUEST26受控材料，再寻找可认证的同版原生调用链；没有原二进制或历史运行见证时，保持OPEN，不把固定后期源码语义当成混合25实测。

### EndSetFlg语义分类增量｜EventNo、目标旗标与调用边界

在76个EndSetFlg事件段、79个数字操作数的精确普查上，进一步按EventNo与旗标目标拆分：
- EventNo=-1：14个ACCEPT段、15个旗标操作数；固定后期比较规则不调用NOWEVENT切换helper，只对列出的旗标执行ENDEVENT写入。
- EventNo为正数：62段、64个操作数；其中58个操作数与EventNo同号，21个总操作数中其余为跨号目标（注意统计维度是操作数，不是事件段）。
- 4个正EventNo段只写跨号旗标：marju01 REQUEST 38→37，以及poru/mary04、mary05、mary06分别55→66、57→68、56→67。
- 2个正EventNo ACCEPT为多目标写入：event10写[10,12]，event11写[11,12]。另一个EventNo=-1多目标写入为king/event69_11的[122,123]。

此分类只依据295份脚本文本与1,349段的精确字节重建、原段SHA和目录来源绑定。固定后期源码中“正EventNo先切换当前NOWEVENT、再设置全部ENDEVENT；EventNo=-1跳过NOWEVENT切换”的规则仅作为可检验比较模型。当前混合25原GMSV完整二进制本轮未重新取得；既有隔离探针曾在helper入口截停而未执行helper函数体，故不能将上述比较模型提升为混合25实际旗标状态变化。

机器记录已扩展于 STONEAGE-QUEST-SOURCE-OBSERVER-EXACT-BYTE-AND-FLAG-WRITE-CENSUS-20270102.json；工具/测试增加EventNo=-1、跨号及多目标写入回归。

2027-01-02最终CI复验：来源专项HEAD `ef5c59132573d2a9b4afcd08438c6a2050b48364` 的 source inventory run `53307679708`、R2治理run `53307679688` 均 completed/success。来源专项24/24步骤成功，包含精确字节重建、旗标分类、Seimu 32→33→34 ENDEV链及受控回复交叉表。过程中发现Seimu复核器漏载其固定ITEM_NAMES来源导致NameError，已补充精确Git blob读取/验证并由本轮CI重新通过；该修复只补齐验证器依赖，不改变源数据或研究结论。

### 旗标写入观察索引交叉核对与R3回执治理修复

将全量脚本旗标普查与既有 `stoneage_quest_request_flag_writers` 观察索引交叉绑定。该索引覆盖76个写入段、79个操作数、61个不同目标旗标；52个目标对应正编号REQUEST，1个REQUEST编号173没有声明写入。观察边界分布：33 returned_delta、3 roster_controls、12 service_stop、4 opening_only、5 conflicting_return、6 declined、5 foreign_opening、2 auxiliary_return、6 auxiliary_unverified。该索引不是穷尽性历史执行记录，不能把每个写入声明视为已发生调用。

唯一REQUEST写旗标的37号样本，来源为 `extra/event/marju01` 的EventNo38/EndSetFlg37。既有隔离观察将其标为 `conflicting_return`：后态同时保留输入中预置的NOWEVENT37，并新增ENDEVENT37。**这不表示EndSetFlg把NOWEVENT37写入**；固定后期比较模型下，正EventNo38对应切换NOWEVENT38，另将目标37写入ENDEVENT。该解释与既有观察索引相容，但混合25原生helper函数体在相关探针中并未执行，不能提升为真实服务器状态变化或玩家历史回复。

新增机器记录中的 `flag_writer_observation_crosswalk` 固定了既有工具/测试blob、观察边界和37号跨域重叠，来源专项回归通过。

R3治理专项曾再次出现 `receipt too large`。根因是R2启动回执把完整活动入口与其他验证元数据合并后超过4,096字节。已将R2活动入口压缩至987字节，保留QUEST_STORY唯一写者、模块冻结、证据状态、下一工作包及回退门禁；完整研究细节仍留在本连续性记录与专项报告。最新R2治理run `53308183487` 11/11成功，修复后不再触发容量错误。该治理修复只压缩启动回执，不删减历史证据或放宽项目门禁。


## 2027-01-02｜完整混合25 GMSV恢复、原生任务旗标与交付返回边界

### 完整原始成员恢复

本轮重新取得个人保存的 stoneage-preserved-mixed25-original.rar，父档大小361,255,180 B，SHA-256 d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5。改用独立7-Zip 26.07，从同一父档完整提取 gmsv.exe：

- 原成员长度1,897,867 B；
- RAR头CRC32与提取后CRC32均为6e31b63a；
- 完整成员SHA-256为d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00；
- 7-Zip精确成员测试返回Everything is Ok。

完整PE符号表现可读：COFF符号表偏移1,742,336、5,210项、结束偏移1,836,116；其后字符串表61,751 B完整到达文件尾。四个有原始文件内容的节摘要再次与此前完整GMSV收据一致。此前libarchive提取失败导致的尾部缺失和符号表不完整，仅是旧提取器的历史限制，不再代表当前原件状态。

同一父档中重新提取14份优先NPC源脚本，长度、RAR头CRC32、提取CRC32、SHA-256逐项一致；14份SHA全部匹配此前原始条件收据。原始二进制及脚本字节均未进入公开仓库，只公开可复核摘要和偏移。

### 原生控制流：两种交付路径不能混为一谈

完整GMSV的符号表、函数窗口和调用点显示：

1. **ThanksMsg + EventAdd路径**：NPC_MsgDisp在0x4aea04调用NPC_EventAdd，0x4aea09检查返回值；失败分支在0x4aea0b提前退出，不执行后续NOWEVENT/ENDEVENT写入。成功后设置NOWEVENT；若有EndSetFlg，再翻转当前EventNo的NOWEVENT位并对目标ENDEVENT做幂等OR；CleanFlg随后清理两套旗标。
2. **ThanksMsg + AcceptDel路径**：NPC_MsgDisp在0x4ae4b1调用NPC_AcceptDel，0x4ae4b6检查总体返回值。但NPC_AcceptDel内部0x4b187a调用NPC_EventAddItem后不检查EAX，0x4b18be调用NPC_EventDelItem后也不检查EAX；两者直接跳到后续处理。AcceptDel前置NPC_ItemFullCheck失败会返回0，但单项发放/扣除helper失败没有在这些调用点传播到AcceptDel总体返回值。
3. **EventAddItem失败边界**：ITEM_makeItemAndRegist返回-1时EventAddItem返回0；CHAR_addItemSpecificItemIndex结果大于19时会清理当前新建物品并返回0。多项/多数量循环中若前项已成功插入、后项失败，函数内没有看到回滚先前成功项的路径。因此存在“部分物品已入包但任务旗标未推进”的静态风险。
4. **RequestMain提示门控**：NPC_RequestMain读取EventNo并检查NOWEVENT；目标位不存在时向NPC_MsgDisp发送模式5，存在时发送模式0；该包装函数本身不写旗标。

### 旗标helper隔离运行验证

使用完整GMSV，在Unicorn 2.1.4 x86-32环境中只映射原生代码并hook受控角色整数读写依赖，执行NPC_NowEventSetFlg、NPC_NowEventSetFlgCls、NPC_NowEventCheckFlg、NPC_NowEndEventSetFlgCls、NPC_EventSetFlg、NPC_EventCheckFlg及NPC_RequestMain。对旗标0、2、13、18、19、31、32、34、63进行正反例验证：

- NOWEVENT setter为幂等OR；SetFlgCls为无条件XOR翻转。
- ENDEVENT setter为幂等OR；目标位此前不存在时调用AddFMAdv。
- CleanFlg helper按位条件清除NOWEVENT和ENDEVENT中的目标位。
- RequestMain门控在NOWEVENT缺失/存在时分别发送模式5/0，未发生旗标写入。
- -1哨兵在相关helper中为no-op。

### 证据限制与版本隔离

本轮未启动完整服务端或原版客户端，未执行完整REQUEST/ACCEPT事件脚本，未加载玩家存档，未动态触发GetItem/DelItem失败，也未验证存档持久化、直接回复、服务返回或真实任务完成。父档为保存的社区混合2.5载体，不等于已认证的官方大陆1.82部署。故这些原生语义是混合25精确二进制的证据，必须与1.82可取得的同版GMSV逐项对照后，才能决定哪些行为可作为目标版本事实。

机器收据：
- research/recovered/STONEAGE-QUEST-MIXED25-GMSV-STATIC-SEMANTICS-20270102.json
- research/recovered/STONEAGE-QUEST-MIXED25-GMSV-FLAG-HELPER-UNICORN-20270102.json

NEXT：在隔离环境构造EventAddItem多项发放后续失败、AcceptDel内部GetItem失败、DelItem失败三类边界；再对照可取得的大陆1.82同版原生二进制。不要在真实玩家存档或公开游戏服务中触发失败测试。


## 2027-01-02｜完整混合25 GMSV五个交付返回调用点的隔离复验

从完整且SHA/CRC通过的GMSV中执行五个真实调用者指令窗口，仅把callee返回值受控注入为EAX=0。五组均通过，精确调用点原始16字节、偏移及SHA-256固定于机器收据。

- ThanksMsg → EventAdd：零返回经TEST/JZ进入0x4ae701失败分支，后续NOWEVENT/ENDEVENT旗标helper不执行。
- ThanksMsg → AcceptDel：零返回经TEST/JZ进入0x4ae701失败分支，后续EndSetFlg处理不执行。
- AcceptMsg → EventAdd：零返回直接回到0x4af0e6，调用点未检查EAX；静态后续指令通向NOWEVENT XOR helper。
- AcceptDel → EventAddItem：零返回直接跳至0x4b1132。
- AcceptDel → EventDelItem：零返回直接跳至0x4b0f82。

因此必须区分ThanksMsg与AcceptMsg两种EventAdd调用路径；也不能把AcceptDel内部物品helper的返回值视为向上层成功/失败传播。本轮仅执行调用者短窗口并注入helper返回值，不执行完整helper、任务脚本或真实库存操作，不是实际玩家失败案例。

新增：
- research/recovered/STONEAGE-QUEST-MIXED25-GMSV-DELIVERY-RETURN-EDGE-UNICORN-20270102.json
- tools/stoneage_quest_mixed25_delivery_return_edges.py
- tests/test_stoneage_quest_mixed25_delivery_return_edges.py
- docs/continuity/STONEAGE-QUEST-MIXED25-GMSV-DELIVERY-RETURN-EDGE-UNICORN-20270102.md

当前Library检索尚未找到可认证的大陆1.82同版GMSV原件。下一阶段优先做1.82版本来源认证与相同函数差异对照；在同版原件出现前，混合25结论保持独立版本事实。

## 2027-01-03｜241个历史服务停点原脚本/操作数交叉索引与观察多重性验收

基于当前main e2469ee34629e0bbe3e1d37c8082c2299510e1c0 的 PR #1610，最终head cd7ead4a341f68cf187eb393aa05412238fe9d8。精确HEAD专项CI全部成功：
- 53330045896｜Verify QUEST 241 service source operand crosswalk：success。
- 53330045871｜QUEST_STORY service operand crosswalk：success，导出并上传两份机器回执。
- 治理、PET写权限、O11/O12专项均对同一head成功。

### 241组服务停点来源索引

241/241组以 script + ordinal + group 唯一键回连原脚本事件段，服务分型：roster_check 78、random_item 76、transfer/WarpNpc 70、add_pet/GetPet 17。固定295份原脚本、1,349个事件段的来源目录，并验证脚本SHA、事件序号、ACCEPT类型、EventNo、条件摘要、命令种类/次数、操作数及行级来源。补充接入O70的23个DelPet源段、Hougyoku EventNo45的1个WarpNpc段、32脚本77个原始源段数值回执；这些是来源补充，不是新服务执行。

### GetRandItem覆盖边界与未决计数差异

241组中的76个随机物品服务停点准确连接39个不同ACCEPT源段、859个候选操作数字面。全量原始普查仍为55段（51 ACCEPT、4 MESSAGE）；其中12个ACCEPT段、4个MESSAGE段未出现在这241个已观察服务停点中，不能冒称已连接到停点。原始55行第7列候选计数求和为1,053，而既有普查汇总字段报告1,040，差异13。本轮保留行级值与汇总值、固定回归测试，不擅自改写任何原始行或把差异解释成已查明原因。另保留一个空候选token，0个非数字token；所选原itemset表SHA-256 a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688。

### 观察多重性及证据边界

241个目标组对应246条观察引用：236组各1条、5组各2条；额外5条引用没有形成重复source或重复trace的独立实验。观察记录与原操作数交叉索引保持一一组键相等。service_returns=0、destinations=0、player_writes=0、completed_tasks=0。观察来源、服务前停点或重复引用不能解释为真实服务结果。

### CI产物

quest-service-crosswalk-36381ff22d602544b56d201c40e3d0677d32cc07（55,669 B）包含：
- operand-crosswalk.json：241组原操作数交叉索引，rows SHA-256 b7ff8900d936334bd694da10ddf68b9feaab44e66422fb7b44100a570f0e73c0。
- observation-multiplicity.json：241组观察引用与多重性，收据SHA-256 6329f353b86004d530c543ab21d38e05140da81920f761ac240b746f79a9e3de。

本阶段状态为 SOURCE/OBSERVATION_INDEX_ACCEPTED，不是GAMEPLAY_VERIFIED。没有启动服务端/客户端、没有读取或写入玩家存档，也没有证明任何任务完成。后续公共源码比较继续按其来源版本隔离。下一工作包按协议转向独立原任务家族的共用条件/动作语法批量复核；大陆1.82官方同版GMSV仍未认证。

## 2027-01-03｜全量条件与动作语法盘点

接续241组服务停点原脚本/操作数交叉索引，固定同一原目录Git Blob `52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2` 与保存载体SHA `d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`，对295份脚本、1,349个事件段建立只读语法盘点。事件类型为REQUEST 81、ACCEPT 494、MESSAGE 769、CLEAN 5。

条件表达式：支持AND 509、单原子225、OR 245、未支持4、缺少细节366。条件来源索引923段、细节来源1,039段；来源族绑定为1,228匹配、118仅细节、2仅条件、1处条件覆盖差异。识别字段ITEM/LV/ENDEV/NOWEV/SP/PET，比较符仅确认`=`、`!=`、`<`、`>`；解析器不求值。

动作目录：DelItem 442、GetItem 420、GetStone 99、EndSetFlg 76、DelPet 55、GetRandItem 50、GetPet 25、NpcWarp 56，共1,223次。798组操作数形状已提取；109组有动作细节但未提取到操作数，316组缺少动作细节来源。另有Charm 5、CleanFlg 2、DelStone 1、NotDel 12项补充命令。

下一步优先处理14个尚未纳入十组高优先级原条件核验的目标索引7、9、12、15、31、36、37、38、39、40、51、52、55、58；以64条REQUEST/ACCEPT候选关系、原条件/动作、脚本SHA、事件号及NPC CREATE绑定为交叉约束。4个未支持条件、366个缺条件细节段及425组动作细节/操作数缺口均保持OPEN。

机器工具：`tools/stoneage_quest_condition_action_grammar_inventory.py`；测试：`tests/test_stoneage_quest_condition_action_grammar_inventory.py`。专项CI覆盖241组服务索引、2753首次发放源证、RandItem/WarpNpc语义边界、1,349段语法盘点与有界汇总。所有证据均为静态来源/语法，不证明NPC派发、服务返回、玩家写入、存档读写或任务完成。冻结模块和战斗门禁不变。

## 2027-01-03｜14个剩余非驻点 REQUEST/ACCEPT 候选目标

从23个待接续目标中排除已纳入十组高优先级原条件核验的目标，剩余14个索引为7、9、12、15、31、36、37、38、39、40、51、52、55、58。候选关系报告给出30条边、16份REQUEST脚本、12份ACCEPT脚本；NPC绑定报告对这30条边均给出静态CREATE源引用。

30条候选关系分类：同脚本同EventNo 10、跨脚本同EventNo 12、REQUEST EventNo=-1 7、其他1；8条边有物品数字引用交集。不得由同号、同脚本或物品数字交集选出唯一任务链。

NPC CREATE：30/30条边均有CREATE文件/段SHA、楼层字段与坐标字段；均为PARTIAL_BINDING，origin_class仍UNRESOLVED。12个不同目标CREATE身份、16个REQUEST CREATE身份；11条关系边指向同一CREATE身份，12条同楼层、18条不同楼层、11条同出生坐标。目标39/40指向同一ACCEPT脚本段和同一CREATE身份，但保留两个目标索引。

接续文件：[14目标REQUEST/ACCEPT与NPC CREATE绑定](STONEAGE-QUEST-NONSTATION-14-TARGET-REQUEST-ACCEPT-FOLLOWUP-20270103.md)。机器工具：`tools/stoneage_quest_nonstation_14_target_followup.py`；测试：`tests/test_stoneage_quest_nonstation_14_target_followup.py`。

边界：这些关系是来源候选，不证明NPC派发、实际对话、玩家交付、服务返回、物品转移、存档读写或任务完成。下一步逐项核对14目标原条件与动作操作数，尤其保留7条EventNo=-1候选，不推断派发顺序。4个未支持条件token、366个缺条件细节段及425组动作细节/操作数缺口继续OPEN。

