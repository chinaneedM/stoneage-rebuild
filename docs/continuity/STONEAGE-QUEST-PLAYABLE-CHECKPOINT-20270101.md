# 任务剧情的可玩进度核对

## 哪些路线已经走通

统计范围是组合桌面入口的隔离测试。使用 PC 社区参考资料，依赖已核对的私人原件和临时存档。只统计四次联合测试都有直接记录的路线。编号、条件组、脚本段和重复测试次数分开计数。

| 编号 | 起点与路径 | 本轮能证明的结果 | 回执字段 |
| --- | --- | --- | --- |
| 1 | 第三、第四村分别开始 | 两条路线均接取、交付、交回凭证并返程，共读档 8 次。没有替换位置或注入物品 | `one_journey` |
| 2 | 第一、第二村分别开始 | 两条路线均接取并在另一端交付，共读档 4 次。没有替换位置或注入物品 | `two_journey` |
| 7、8 | 接续第三、第四村的 1 号完成存档 | 每个出生档经过 7 次事务和 7 次读档。结束时完成列表为 1、7、8，进行列表为 6 | `chain_live_journey` |
| 6 | 与 7、8 同一连续过程 | 到达奖励入口，保留进行状态。没有生成宠物，也没有记录为完成 | `chain_live_journey` |
| 17 | 延续两条连续路线 | 两条都接取并读档，止于材料条件，进行列表为 6、17。未实际取得材料、传送或战斗 | `seventeen_live_journey` |

另有 12 个站点、14 段交换的 55 个样例全部结算并读档，其中 6 个为关键词样例。它们覆盖站点交易，不能作为 55 个独立任务计入整条路线。两次通过同一路线也只算同一编号在不同输入下的验证。

## 如何看条件组数据

- 92 个可解析接取组中，62 个正编号组有同输入接取结果。另 30 个无编号组中，21 个发物，9 个没有发物。11 个联合输入另计。见[接取复验](STONEAGE-QUEST-ISSUE-REPLIES-20270101.md)。
- 654 个可解析交付组中，[367 个确认后返回](STONEAGE-QUEST-DELIVERY-RETURNS-20270101.md)。另有 [241 个确认后服务停点](STONEAGE-QUEST-DELIVERY-SERVICES-20270101.md)，涉及 78 个队伍检查、76 个随机物品、70 个传送和 17 个发宠条件组。367 个返回中包括余额不足后提示返回等情况。即使能打开交付窗口，也不能据此推断已结算。见[报价和队伍](STONEAGE-QUEST-REMAINING-EVIDENCE-20270101.md)及[转选复验](STONEAGE-QUEST-REDIRECT-EVIDENCE-20270101.md)。
- 1,979 个可解析消息条件组中，[普通及长条件消息](STONEAGE-QUEST-LONG-REPLIES-20270101.md)有 1,453 组命中并应答，55 组无窗返回，320 组转选，3 组待定，1 组止于服务。[另 147 组](STONEAGE-QUEST-MESSAGE-EFFECTS-20270101.md)单列标记、物品及特殊入口。7 个清理组有受控返回记录。见[生命周期索引](STONEAGE-QUEST-LIFECYCLE-FRONTIER-20261229.md)。

上述四类合计 2,732 个可解析条件组。一次任务可以用到多个组，同一组也可能被不同阶段共用。当前没有定义并验收过的全部独立任务链清单，因此不报整套任务的完成百分比。另有 15 个交付和 5 个消息的不可解析例外段保留在索引之外。

## 交接冲突

触发受保护的操作时，按读档后的当前步骤提示。详见[交接保护](STONEAGE-QUEST-HANDOVER-GUIDANCE-20270101.md)。这项改动不新增已完成任务。

## 四次联合测试与复查方法

以实际提交成功的联合测试记录为准，在 `one_journey`、`two_journey`、`chain_live_journey`、`seventeen_live_journey` 中核对出生点、交付或完成列表、进行列表及读档次数。另看最终交换回执的 `settled_and_reloaded`。只更新观测到的结果，保留服务前停止、材料未取得和战斗未运行的标记。没有用户存档写入。

核验来源为 [#1591 联合测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53117539848/job/164485134668) 与 [#1592 联合测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53121086148/job/164496292080)，以及 [#1593 联合测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53125512682/job/164510144468) 与 [#1594 联合测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53131941421/job/164530238364)。以上四次测试的路线记录一致。主线核验位置为 `20db256daa9b5ceb44c2b2eb72199161b5f8a7e7`。

两条出生路线的连续任务阶段合计走了 4,044 步，17 号阶段合计 3,334 步。每个出生档延续到 17 号时，原先的 4 件物品按原顺序保留。步数与回读次数只用于比较相同测试，不能据此推断其他存档也可走通。

运行 `python -m tools.stoneage_quest_playable_routes` 可核对[数字摘要](../../research/recovered/STONEAGE-QUEST-PLAYABLE-ROUTES-20270101.json)及来源。归档时先核实作业与提交对应且已成功，再用 `project` 对照每步读档、背包延续、奖励停点及两份交换回执。已有归档只保存筛选后的度量和来源摘要，无法仅凭摘要重新运行原件测试。未在用户电脑上验收。

## 已核验的分段记录

- [答题结算与凭证](STONEAGE-QUEST-QUIZ-VOUCHER-EVIDENCE-20261230.md)已核对 149 题、22 个题池和 30 层。另见[事件 44、47 和 812](STONEAGE-QUEST-EVENT44-47-EVIDENCE-20270101.md)。复入仍缺 2752。
- 已核对 2754 到站、兑换中断和三组共 49 个候选物品。[2603](STONEAGE-QUEST-RELAY-EVIDENCE-20270101.md)已核对续领、重访和交付中断。
- 从 6000 到 41、42 已做分段核验，时间及战斗服务仍未接通。另已核对 22 个异常段和 104 × 33 组对照。

这些检查只说明各段行为。另见[普通消息核验](STONEAGE-QUEST-MESSAGE-REPLIES-20270101.md)。以上均未计入新增通关任务。

## 交付分段依据

[交付72项](STONEAGE-QUEST-ACCEPT-REPLIES-20270101.md)已核。178 个位置中有 165 个返回。[材料差异与46号复访](STONEAGE-QUEST-MATERIAL-REVISITS-20270101.md)已核。[无编号普通组](STONEAGE-QUEST-ORDINARY-INPUTS-20270101.md)124项、[金额回执](STONEAGE-QUEST-CURRENCY-RETURNS-20270101.md)已核。[传送前](STONEAGE-QUEST-TRANSFER-EVIDENCE-20270101.md)69组及[报价和队伍](STONEAGE-QUEST-REMAINING-EVIDENCE-20270101.md)43项已核。[转选与条件变化](STONEAGE-QUEST-REDIRECT-EVIDENCE-20270101.md)已核。交付654组中367组确认返回，241组止于服务。
