# 任务剧情生命周期验收入口（来源与运行分层）

基于 #1480 合入 main `dc3a781e97eeb96aa97da4151a6cfe3c4a8fb5b1`，tree `07e5d36aa934ae4c5fb2f1a8c394fab7009e07a7`；其精确候选五项工作流、10 个任务 job、7 项新增测试通过，主线 52346876080 通过。环岛四起点、48 个交接阶段与144个分支原址保持原报告，不再次执行。冻结模块及历史档案不变。

将现有 PC 社区参考载体的 ExChangeMan 295 个来源脚本中，294 个含1349个事件段，另有 `genout/msg_1006_18_22`（34字节、所有事件控制计数为0）按原摘要和CREATE归属单独保留，不造事件段。首次候选运行 52347874958 在总范围断言失败，精确复查固定catalogue发现该口径差异，修正总源脚本/有事件脚本双分母与零段查询。全量索引检查拆为独立job，与既有flag-evidence并行，避免累计时限与无效等待；原有检查不减。解析条件组分别为 REQUEST 92、ACCEPT 654、MESSAGE 1979、CLEAN 7，合计2732；另保留 ACCEPT 15、MESSAGE 5 个未解析例外段。每条观察保留来源报告位置与摘要，依角色解释其结果：接取同输入回复、交付确认返回、消息首窗或早期效果、清理受控返回不能相互替代。独立回复对照单列；联合接取11组没有完整同输入回复，保留单组的原始结论。

## 运行边界

既有23组分段测试、22个明确数量夹具仍限于独立测试。复用此前51段原观察决策后，22个夹具中18段为实际扣物冲突、3段仅应答、1段未接受；与14个有可重放背包回执的段完全不相交。全部51段按14背包重放、21扣物冲突、3仅应答、1未接受、3中心位置、4货币、5 DR未解分列。只让14个原观察重放段进入下一轮准入核验，不将其直接启用为正式功能。四村 WarpMan 送信参考另列四个发物点、四个交付点、12个阶段，实际启用仍需既有私人原件和实时绑定门禁；不宣称真实出生到交付、原生经验、全部地图或玩家实机已通过。该入口不启用任何 ExChangeMan 新交互，不把源回执转换为玩家存档。

## 使用与后续

```sh
python -m tools.stoneage_quest_lifecycle_frontier
python -m tools.stoneage_quest_lifecycle_frontier --script sainasu/event/event02_1
python -m tools.stoneage_quest_lifecycle_frontier --frontier archive_replay_to_runtime_gate
python -m tools.stoneage_quest_lifecycle_frontier --frontier service_boundary
python -m tools.stoneage_quest_lifecycle_frontier --runtime
python -m unittest tests.test_stoneage_quest_lifecycle_frontier
```

下一工作包优先从14个原观察背包重放段寻找足够证据、可共享的安全运行准入；对确缺原址或服务返回的条目保留阻碍，不能以重复对照无限延长任务。该索引不是全游戏完成率，也不覆盖其他函数族（WarpMan、Quiz、TimeMan 等）的全部事件。按现有报告精确引用，不再复制大量源数据。

## 2027-01-01｜按来源区分 22 个异常段

基线 [#1578](https://github.com/chinaneedM/stoneage-rebuild/pull/1578) 合入主线 `81cb58b816c61d3fcca707de8831081686597b44`，树 `90dbf0ded2f70477e4c9adbe4e7ad1dda57f4426`。候选同树四项检查通过，主线检查 53091216554 通过。以上是前序验收。

旧索引把没有分组、缺编号、缺结束标记的段都指向 `source_exception`。本次按脚本路径、段序、脚本和段摘要、创建引用与 [PC 参考目录](../../research/recovered/STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json) 逐段对齐。22 段落在 14 个脚本上，涉及 18 个不同条件摘要和 17 条独立创建引用。展开是 33 对段与创建引用的关联。一个脚本有多个创建位置时，试验只按段计一次。

| 原因 | 段数 | 可核对的记录 | 仍缺的证据 |
| --- | ---: | --- | --- |
| 时间条件 | 10 | 9 个交付、1 个消息。每段 16 次开窗和 4 次未开窗，另有 54 次交付选择 | 其中 27 次出现模拟入格但未清旧物，不能视为真实发奖 |
| 票务 DR | 5 | 五段条件摘要相同，原段摘要各异。每段测试 5 个等级，1、9、10 级选中首组 | 每段第 2 至 4 组仍无选中证据，DR 含义待证 |
| 条件文本异常 | 5 | 1 个交付、4 个消息，共 8 处缺陷 | 不按猜测断句或执行 |
| 缺 EventNo | 1 | giiru/event/garunaev6 第 3 段，脚本 15 段只有 14 个编号 | 保留空值，不套用相邻的 -1 |
| 缺 EventEnd | 1 | poru/titan 第 7 段，脚本 8 段只有 7 个结束标记 | 同条件的其余 8 段均为编号 -1 的消息，不能替 65 号接取段作证 |

原 2732 组已经包含最后两行的条件。与[时钟记录](STONEAGE-QUEST-REQUEST-TIME-WINDOWS-20261226.md)和[票务结构记录](../../research/recovered/STONEAGE-QUEST-REQUEST-TICKET-GROUPS-20261226.json)对齐后，另计 10 个时间组和 20 个票务组，结构口径共 2762 组，其中仍含 15 个未解 DR 组。两个口径均保留，未改写原索引和运行资格。

```sh
python -m tools.stoneage_quest_lifecycle_frontier --exceptions
python -m tools.stoneage_quest_lifecycle_frontier --exceptions --script poru/titan
python -m tools.stoneage_quest_lifecycle_frontier --exceptions --script sainasu/event/nevent01_2
python -m unittest tests.test_stoneage_quest_lifecycle_frontier
```

查询不带脚本时返回总数及来源，指定脚本后返回全部对应异常段。下标从零开始，lifecycle_index 指向原索引 entries，catalogue_index 与 equal_condition_indices 指向目录 source_event_blocks，create_indices 指向 source_creation_references。time_indices 和 ticket_index 分别指向 time_windows、ticket_groups 的 collect 返回明细，defect_index 指向 [条件缺陷记录](../../research/recovered/STONEAGE-QUEST-REQUEST-CONDITION-EXCEPTIONS-20261226.json) 的 entries。下一步对照 65 号接取与同号交付，区分已有独立回复与实际连续证据。回退可单独撤销本次查询、测试、触发路径及入口更新，原始记录及存档均未改动。
