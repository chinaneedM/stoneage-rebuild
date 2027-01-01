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


## 2027-01-01｜服务停点交叉核查扩展：NpcWarp 与 GetRandItem

在241个服务停点的原脚本操作数索引基础上，继续补充两类服务的源数据联接：

### NpcWarp
- 从原 NPC ZIP 逐段清点76个 NpcWarp ACCEPT 声明：75个 EventNo=-1，1个 EventNo=45；477个坐标出现位置、109个不同坐标、25个 floor ID。
- 70个已确认服务停点与既有69个普通 transfer-prefix 组逐键联接；唯一新增组应为 EventNo45 的 extra/event/hougyoku#0。剩余6个普通原声明不混入70个服务停点。
- 25个候选 floor 中21个找到同号原客户端 DAT，4个未闭合（200、500、6000、7777；6000仅有 MAP）。451个可按 DAT 几何检查的坐标在零基和一基矩形边界内；26个坐标属于未闭合 floor。未做可走性/碰撞/服务执行。
- 后续公开源码 NPC_EventWarpNpc 以 meindex 作为移动对象并按 NPC 工作计数器轮转候选点；只作为版本受限的对照，不提升为 mixed25 原编译结论。

### GetRandItem
- 原 NPC ZIP 共有55个含 GetRandItem 的源事件段（51 ACCEPT、4 MESSAGE），1040个数值候选位置、369个不同 item ID。
- 按此前已验 setup.cf，四个 itemset selector 均选 data/itemset.txt；1040/1040 数值候选在该原表目录中找到记录，未匹配0。一个空逗号字段保留 UNPARSED。
- 76个 GetRandItem 服务停点现增加逐段回连：要求匹配51个 ACCEPT 源段的规范化路径、EventNo、条件 SHA 与参数 SHA，并校验原 itemset 来源摘要。此逐组回连仍待 QUEST 专用 CI 实际执行。
- 后续公开源码 NPC_RandItemGet 以 rand()%N 并将0映射为N，使用一基索引1..N；与 GetPet 逗号分支不同，不可套用首项排除规则。原 mixed25 编译函数体仍未通过完整原件符号/函数边界验证。

### 当前发布与门禁
所有新增机器收据、工具、测试和文档均在 PR #1599 的工作分支 qa/quest-service-crosswalk-r2。PR 基于 main 343b562，当前 mergeable，但所有必需 Actions 仍为 queued；不得合并或登记为 main 已验收。PET、NPC、地图、装备及战斗冻结保持不变；QUEST_STORY 仍是唯一活动模块。


### Quizman 2753 会员凭证与 812 号场景的既有证据关联

2027-01-02 复核发现，不能把 2753 描述成一张尚未研究的“第三种普通掉落票”。原 Quizman 控制源码把 2753 作为 MEMBER 凭证使用；原始 `genout/quz_812_28_14`（469 B，SHA-256 `802ffa66b9000402c08fd6f04e147aec10976c0e500a3596a96f2c8c6ac70047`）由 `genout/quizman.create` 第 21 个 CREATE 引用，floor 812、原出生点 (28,14)，ENTRYITEM=2753*1、QUIZNUM=100、LEVEL=31，且没有 WARP 字段。该场景的 GETITEM 数字序列含 100 与 2759；这些字段本身不证明奖励发放。

2753 已由既有事件44/47研究覆盖：44 的确认输入使用 2753，47 的缺票重领分支可再次发放 2753；已有 14 组隔离重领对照。它与 2752 的普通答题入场券、2754 的兑换输入、2759 的 812 满分奖励候选必须分开。2753 与 2754 的物品图号虽同为 24222，完整物品行摘要不同，不能按图号合并。详见 `STONEAGE-QUEST-EVENT44-47-EVIDENCE-20270101.md`、`STONEAGE-QUEST-QUIZ-VOUCHER-EVIDENCE-20261230.md` 与 `STONEAGE-QUEST-QUIZ-812-CONTACTS-20270101.json`。

此关联只闭合“会员凭证—任务44/47—812准入配置”的来源关系；不证明会员凭证的自然取得、44/47 服务返回、真实发宠、812 原生答题成功或自然连续重试。


### 2753 首次发放来源已定位

对完整 NPC ZIP 复查后，2753 的首次发放来源不再是未知：810/850 层的魁司（CREATE 1/4，`quiz/equiz_01`）有 EventNo 44、TYPE REQUEST、条件 `LV>0`，并在原始第 38 行声明 `GetItem:2753`。810/850 层的伊那多（CREATE 2/5，`quiz/equiz_02`）承接该凭证：EventNo 44 接取条件 `NOWEV=44&ITEM=2753`，后续原命令为 `GetPet:14`、`DelItem:2753`、`EndSetFlg:44`。同一脚本的 EventNo 47 MESSAGE 还保留一条带 `PET=77-12`、完成44标志及物品缺失条件的 `GetItem:2753` 再发放分支。

完整数值证据见 `STONEAGE-QUEST-QUIZ-2753-FIRST-ISSUE-SOURCE-R1.json`。本发现把“会员凭证来源”从 OPEN 更新为“原始剧情来源已定位”；但 REQUEST 实际确认、服务返回、真实库存写入及完整自然路线仍未实机观察，故运行时获取状态继续保持未验证。
