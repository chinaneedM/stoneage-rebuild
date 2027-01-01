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

## 65 号交付失败后，能否补到同一件物品

已有[三次接触记录](../../tools/stoneage_quest_request_poru_handoffs.py)限定了可以连续读的部分。预先带入两件材料后，依次选第 7 段接取、第 3 段交付、第 2 段重访。交付清除第 5、6 格，18553 放入第 5 格，重访未再发物。另从空包接取的分支在材料来源处停在服务调用，两次调用都没有返回记录。第二次试验单独带入首件。不能从这两次试验推导出两件材料已经自然到手。

### 故障与补领的两种对照

创建失败、插入失败都留下空包、进行 64、完成 63 和 65、等级 1、字段 17 为 20。对每次故障，把该后态与独立补领的初态比较，再把对应正常交付的后态与补领后态比较。格号也是背包的一部分。

| 对照 | 入格 | 补领前后与故障、正常目标的差别 |
| --- | --- | --- |
| [PORU](../../research/recovered/STONEAGE-QUEST-REQUEST-PORU-20261226.json) 的 65 号 controls.refill | 第 5 格，18553 | 前后五项均一致。开窗时已请求创建和插入，随后应答 |
| [MESSAGE-CREDITS](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json) 的 entries[27] | 第 5 格，18553 | 两端都少进行 64 和完成 63，仅核背包会误判 |

两份补领观察各自从指定初态开始。PORU 的输入取自生成试验时的 [controls(65)](../../tools/stoneage_quest_request_poru.py)，已有回执校验该组输入的摘要。五项相符并未证明沿用原故障会话，也没有证明原生存档可恢复。既有临时档对不完整写入的拒绝与正常重试保持独立。

### 扩大比对

[比较工具](../../tools/stoneage_quest_request_fault_credits.py)读取[交接试验里的 104 个故障位置](STONEAGE-QUEST-REQUEST-FAULT-OVERLAP-20261227.md)，逐个对照 31 个消息发物主输入和 63、65 号两份独立补领，共 3432 对。使用原始物理格位，保留失败类型、件次、实际选择、转选及队伍标记。不把预置、填包、同脚本或同物品当成同一输入。每对分别统计初态相同、结果相同、两端背包相同、两端背包相同但其余字段有差异、两端五项均相同。各列有交集，不能相加。完整状态、后续回访与真实补领仍需独立证据。

```sh
python -m tools.stoneage_quest_request_fault_credits
python -m tools.stoneage_quest_request_fault_credits --route supplied-65
python -m unittest tests.test_stoneage_quest_request_fault_credits
```

## 3,432 对比较的复核结果

[#1579](https://github.com/chinaneedM/stoneage-rebuild/pull/1579) 合入主线 `c8d0be0c73f6296de29355078dff20174f436c63`，树 `ad3604bab84fd0b90ee2c07af14702932fc7249c`，与最终候选同树。五项工作流通过，任务检查 12 个作业全部通过。按日志中 unittest 的运行次数合计 3229 次，未按用例名称去重。[主线检查 53093491434](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53093491434) 通过。

[任务检查 53092656846，作业 164407545883](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53092656846/job/164407545883) 对应候选 `9ad095721db04ee455331608e31f1165ebd24035`。3 项故障比对测试和 15 项生命周期测试通过，比对明细摘要为 `61ae299c640d457157deed17d3cf321067380b5098371c7dcedbf2c6deec6d65`。故障位置包括创建及插入失败。计数单位是故障与对照组成的记录对。

- 56 对的故障后态与对照输入五项相同，其中 54 对的对照结果与对应正常目标不同。只有 2 对的结果与目标五项相同，这 2 对也都满足输入相同。
- 仅比较两端背包时共有 24 对。加查进行标记、完成标记、等级、字段 17 后排除 22 对。剩下的两对都引用同一个独立补领输入，不能理解成两次故障后接续成功。

| 故障来源与步骤（从 0 起） | 独立对照 | 两端背包一致 | 五项均一致 | 区分依据 |
| --- | --- | ---: | ---: | --- |
| [2 号](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json) field-2 步骤 0、field-1 步骤 1 | 消息 3、5 | 8 | 0 | 同为 2414。接取与对照的进行标记不同，交付还多出完成 2 |
| [23、24 号](../../research/recovered/STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.json) origin-23、origin-24 步骤 0 | 消息 3、5 | 8 | 0 | 同为 2414。故障试验等级 31，对照等级 1，起始进行标记也不同 |
| [18、19 号](../../research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-20261225.json) jaruga-18-19 步骤 0、1 | 依次为消息 17、16 | 4 | 0 | 分别涉及 2466、2463。等级 15 与 1 不同，第二步还保留首件 |
| 65 号 supplied-65 步骤 1 | 消息 27 | 2 | 0 | 进行 64、完成 63 两项差异 |
| 65 号 supplied-65 步骤 1 | PORU 的 65 号 refill | 2 | 2 | 前后五项相同，独立初态 |

上述消息下标均指 MESSAGE-CREDITS 的 entries。单独核对这 7 个步骤的创建、插入两类故障，得到 14 个故障位置。它们对应 462 对比较，已覆盖全部 24 对两端背包相同的结果。未将其他步骤中只有输入相同的记录计入该表。

**原试验重试与独立对照要分开。** 23、24 号的 [origin 记录](../../tools/stoneage_quest_request_origin_handoffs.py) 各有两组在原故障之后继续尝试的记录。连续重试与正常接取结果一致。上表的 0 指另外两个消息对照没有五项一致的结果，不能据此否认那四次实际重试。同样，65 号独立补领虽有两对相符，也不能据此确认故障后连续重试。

另核 [MESSAGE-FLAGS](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json) 的 observations 100、103、106。前两处各保留第 5 格的一件材料，18553 入第 6 格。第 106 处与消息 27 的选择、首窗、操作、请求、入格、后态、停止原因七项一致，仍缺进行 64 与完成 63。三处都没有追加进 33 个输入。

### 其余 54 对为何起点相同

将故障后的五项状态去重，54 对实际只有一种起点。背包为空、无进行和完成标记、等级 1、字段 17 为 20。该输入来自 3 个接取位置各自的创建和插入失败，共 6 条故障记录。正常目标如下。

| 来源 | 正常第 5 格 | 新增进行标记 |
| --- | ---: | ---: |
| 2 号 field-1 步骤 0 | 2415 | 2 |
| 2 号 field-2 步骤 0 | 2414 | 2 |
| [3 号](../../research/recovered/STONEAGE-QUEST-REQUEST-CHAIN-20261225.json) early-3-5 步骤 0 | 2416 | 3 |

9 个消息输入与空状态相同。下标 8 至 11、12 至 15 均选第 1 段第 1 组，分别入格 2528 至 2531、2771 至 2774。下标 30 选第 0 段第 1 组，入格 2471。九者都没有新增任务标记。六条故障分别与九个输入匹配，得到 54 对，全部在物品和进行标记两项不同。这些对照可从补领候选中排除，不能把不同人物处的同一空状态当作接续。

合并两次定向复算后，9 个不同步骤、18 条故障记录覆盖了全量比对中所有起点相同或前后背包相同的记录对。field-2 步骤 0 同时出现在两个集合，按原位置去重。

### 在仓库根目录复算

```python
from collections import Counter
from tools.stoneage_quest_request_fault_credits import report

d = report()
assert d["summary"] == dict(faults=104, controls=33, pairs=3432, same_input=56,
                            same_output=2, same_bags=24, same_bags_only=22, same_both=2)
counts = Counter()
for row in d["entries"]:
    name, step, mode, target = row["fault"]
    for c in row["comparisons"]:
        diff = c["input_difference"] + c["output_difference"]
        if "slots" not in diff:
            counts[name, step, c["source"], c["index"], not diff] += 1

expected = {(name, step, "message_credits", i, False): 2
            for name, step in (("field-2", 0), ("field-1", 1), ("origin-23", 0), ("origin-24", 0))
            for i in (3, 5)}
expected.update({("jaruga-18-19", 0, "message_credits", 17, False): 2,
                 ("jaruga-18-19", 1, "message_credits", 16, False): 2,
                 ("supplied-65", 1, "message_credits", 27, False): 2,
                 ("supplied-65", 1, "poru_refill", 65, True): 2})
assert counts == expected

starts = Counter()
for row in d["entries"]:
    for c in row["comparisons"]:
        if c["input_difference"] or not c["output_difference"]:
            continue
        assert row["failed"] == [[], [], [], 1, 20]
        assert c["output_difference"] == ["slots", "active"]
        assert c["source"] == "message_credits" and c["status"] == "selected"
        assert c["selected"] == ([0, 1] if c["index"] == 30 else [1, 1])
        starts[tuple(row["fault"]), c["index"]] += 1
assert starts == {((name, 0, mode, 1), i): 1
                  for name in ("field-1", "field-2", "early-3-5")
                  for mode in ("factory", "insert") for i in (*range(8, 16), 30)}
```

当前 33 个对照的相同输入与相同背包已核完。65 号尚缺同次故障后实际重访，保留待证。后续优先检查尚无同输入直接记录的接取分支，已有独立对照不重复拼接。
