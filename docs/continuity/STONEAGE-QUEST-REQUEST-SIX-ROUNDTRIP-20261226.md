# 1 号返乡后的 6 号往返与 17 号缺料核查

2026 年 12 月 26 日。接续[返乡后的六条接取路线](STONEAGE-QUEST-REQUEST-FIRST-CONTINUATION-20261226.md)。[#1403](https://github.com/chinaneedM/stoneage-rebuild/pull/1403) 合入 `e2e1f70fb2949ffc774f305dba0ff238f3d5ca69`，树 `db00fd02f581584d92343b51e86fb9352972fc00`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51941128394) 1697 项通过，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51942198598) 通过。

## 从出生开始能走到哪一步

[全游戏进度对照表](STONEAGE-QUEST-REQUEST-COLLECTION-WINDOWS-20261226.md)沿用地图、人物与 NPC、宠物、装备商店、任务剧情、玩法与界面声效、整合验收七个方向。四个方向阶段冻结仍待联测。任务目录已选中 2378/2762 组，余 384 组。这里新增的是同一角色能连续完成哪些操作的证据，未改变条件组数。完整历史版本的任务、数值和实机流程尚缺统一分母。

| 受控单机流程 | 本次确认到的位置 | 仍须解决 |
|---|---|---|
| 1 号 | 出生 3 和 4 均完成接取、取物、交付，格 5 持有 2427，完成标记为 1，返回原出生点 | 初始余额、动态 NPC 在场和实机流程 |
| 1 号后接 6 号 | 两个出生点各两条接取路线，接取后又各有两条去路和两条回路。16 份独立档均取回两件 2414，回到交付窗口 | 仅核至发宠服务入口。没有获得宠物、扣物或完成 6 号的返回证据 |
| 1 号后接 17 号 | 接取后，保留 2427，格 6 新增 2505。两份临时档均走到 20807 层传送人面前 | 2457、2458、2459 的实际来源、到达交付点和交付结果 |

16 份档覆盖两处出生、两个首次入口及四种往返组合，不能折算为 16 个任务。余额 99、等级 1、字段 17 为 20，初始角色和背包是临时测试输入。未进行用户实机验收。

## 6 号取物时，哪次回复真正改了背包

[原件数值对照](../../tools/stoneage_quest_request_first_followup_boundaries.py)从 1 号终态起步，分沿用工作字段和每次重新交谈清空工作字段两路。两路结果一致。4000 层先显示 235 窗口，回复 4 后再显示 430，回复 1 才发物。回复 8 拒绝不会发物。正常发两件 2414 到格 6、7。拿齐后再次对话只把已经生效的进行标记又置了一次，没有第三件。

| 私有样本中的受控故障 | 首次发放结果 | 同一背包下次对话 |
|---|---|---|
| 第一件创建失败或插入失败 | 没有新增物品 | 仍选第 0 段，发两件 |
| 第二件创建失败或插入失败 | 格 6 保留第一件 | 改选第 2 段，只向格 7 补一件 |

[临时档](../../tools/stoneage_quest_request_six_roundtrip_lab.py)采用整笔写入保护，只有一件的草稿不能提交。测试覆盖回执前中断、创建失败、插入失败、只写一件、写盘失败、旧页重放和档案替换。保护策略和原件故障现象分别保留。格位采用测试背包的首空格分配。

[静态路线](../../tools/stoneage_quest_request_six_roundtrip.py)从 20401 层 (12,14) 朝 0 到 4000 层 (71,98) 朝 0，再回原位。两条去路经 1823 或 1825 后接 1087，两条回路经 1089 后接 1822 或 1824。落在传送格须先步离。独立核对十段，其中四段与上一阶段出生 4 的路线重合。

| 仅计接取后的往返 | 返程 1822 | 返程 1824 |
|---|---:|---:|
| 去程 1823 | 772 步 | 770 步 |
| 去程 1825 | 770 步 | 768 步 |

每份档十二次成功写入后均重开。到达 20401 交付点时，分别核对拒绝、第二页中断和确认。确认后到达发宠服务的调用边界，没有继续执行该服务。临时档始终保留进行标记 6、完成标记 1 和原三格物品。

## 17 号三件材料的范围

在 1349 个任务事件段的物品数字引用中，三件材料各自仅见于三个接收段的条件与扣除项。直接及随机发物的数字引用均未出现这些编号。该结论仅限本批任务目录。三处接收脚本用接取后的实际物品组合分别试验，均在没有选中交付段时停在随机调用边界。没有补写材料，没有将独立预置材料试验接入返乡档，也没有判定这些材料在整个游戏中不存在。

## 17 号的材料线索与实际阻碍

[核查原件的数字引用](../../tools/stoneage_quest_request_seventeen_sources.py)时，分别绑定了 2205 份 NPC 来源、两份物品表、224 份商店参数里的 2385 条货品引用、配置表和备选表。三件材料以及接取物 2505 都有定义，四个编号没有出现在这批普通商店货品里。沿用仓库对字段的解释，逐个核对以下对应关系。

| 待取得物品 | 地图层 | 遭遇编号 | 组合编号 | 变体编号 | 模板编号 |
|---|---:|---:|---:|---:|---:|
| 2457 | 20804 | 261 | 404 | 562 | 527 |
| 2458 | 20805 | 262 | 405 | 560 | 526 |
| 2459 | 20806 | 263 | 406 | 559 | 525 |

三条配置的坐标范围均为 (0,0) 至 (49,49)，组合表出现物品栏均引用 2505。变体表的对应数字在启用版本为 800，在备选版本为 80。单位和实际机制未证，不能换算成掉落概率。与物品号同数的四条变体编号及每张组合表的八处变体引用均按字段排除。没有进行战斗、选取、掉落或奖励结算。

[静态路线](../../tools/stoneage_quest_request_seventeen_approach.py)从 20801 层 (12,63) 出发，经 1182、1184、1186、1188、1190、1192 到 20807 层 (10,37)，朝 2。八向 583 步，仅四向 721 步。20804、20805、20806 的落点分别是 (33,4)、(36,3)、(46,32)，都在对应配置范围内。

[两份临时档](../../tools/stoneage_quest_request_seventeen_gate_lab.py)均从出生开始。在第十次保存重开后，站位仍在传送人面前，完成标记 1、进行标记 17、奖励 2427、接取物 2505 均保留。20807 层 (11,37) 的免费条件同时引用三件材料，参数列有目的地 (13,35)。缺料状态下未执行该服务，也未把到达入口记为到达交付点。

## 复验与接续

```sh
python -m tools.stoneage_quest_request_first_followup_boundaries
python -m tools.stoneage_quest_request_six_roundtrip
python -m tools.stoneage_quest_request_six_roundtrip_lab
python -m tools.stoneage_quest_request_seventeen_sources
python -m tools.stoneage_quest_request_seventeen_approach
python -m tools.stoneage_quest_request_seventeen_gate_lab
python -m unittest tests.test_stoneage_quest_request_first_followup_boundaries tests.test_stoneage_quest_request_six_roundtrip tests.test_stoneage_quest_request_six_roundtrip_lab tests.test_stoneage_quest_request_seventeen_sources tests.test_stoneage_quest_request_seventeen_approach tests.test_stoneage_quest_request_seventeen_gate_lab
```

第 1、2、4、5 条加 `--root` 可从同一 PC 混合 2.5 私有样本复算。带末尾换行的公开输出与原件数值对照逐字节一致。前两条的 SHA256 分别为 `4d9d148717d782f19ddd02a2649b997985dbff7aa81aab2d7498c049138beeca`、`f587781ff3983e6b8ef7ce711933236655f4cf10d2e3cde59e0c9d306ea3135c`。第 4、5 条分别为 `8cbb71a1958e0a26836be0f5a6c03541759df25c527b60483c88f19c9cbc0755`、`dc4a9665369b3f23c7afd0e810deb9a811105257eb98e1fbfdb6c3d346b41c7c`。

接续先查 2 号字段 30 的角色来源与两个入口，不向存档填入对照值。6 号停在发宠入口。17 号已定位材料配置，实际取得和 20807 层服务结果仍待证。不能只按同名或数字巧合补齐。战斗、正式入口与玩家文件继续关闭。回退可独立撤销本次合入。
