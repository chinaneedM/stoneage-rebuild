# 任务剧情 · 满包重试和收集材料的上游引用

接续[交付窗口与存档](STONEAGE-QUEST-REQUEST-HANDOFF-WINDOWS-20261226.md)。[#1398](https://github.com/chinaneedM/stoneage-rebuild/pull/1398) 合入 `483d977e51f3ce67941255954d1d2509cd53c609`，树 `080cd6f5d1f01a32d30ecef7b42c9168799987db`，[任务验收](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51931195003) 1577 项通过，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51932241038) 通过。

## 分开计算领取和后续交付

既有 9 至 12 号任务记录中有三次因背包容量保持原状。按[原接触记录](../../tools/stoneage_quest_request_quartet.py)从头重放到原停点，保留原窗口数据、物品格位、标记、等级和字段 17。然后只在测试副本移去明确指定的占位物 2479，重新交谈。原档不动。没有执行丢弃、出售或移动动作。

| 初始占位数 | 原停点 | 新腾出的占位格数 | 在 12 仍受阻 | 在 9 仍受阻 | 观察到完成 9 |
|---|---|---|---:|---:|---:|
| 13 | 9 | 0、1 | 0 | 1 | 13 |
| 14 | 12 | 0、1、2 | 1 | 14 | 91 |
| 15 | 12 | 0、1、2、3 | 16 | 105 | 455 |
| 合计 | | | 17 | 120 | 559 |

初始占位数是开始这条路线时拿来占格的物品数量。13 件组原停点已带着 2421 和 1052，两者分别在第 18、19 格。这一组任意腾出一个占位格，1357 都能放入该格，保留两件原物品。

14、15 件组在 12 处需要同时容纳 2419 和 2420。原有 14 件时第 19 格本来就空着。合计只有一格或没有空位时，12 处不发物。合计两格时可以领取，后续 11、10 两处各用掉一件并放入一件，到 9 处仍然满包。合计三格时最后一格可接收 1357。按物理格号检查所有组合，不把物品压到背包开头。这里的插入规则由测试替身提供，不能外推原生分配算法或其它任务的容量规则。

## 不能从背包反推唯一来源

[重试对照](../../tools/stoneage_quest_request_quartet_capacity.py)有 696 条独立输入历史、590 种不同起始角色状态、589 种不同末态。角色状态包括物品的物理格位和各项测试字段，不计测试档案名称。

- 14 件组的每条输入都可以在 15 件组再腾出第 19 格后得到相同背包。106 对记录逐项比较相同，仍保留各自原档与腾空位置。
- 13 件组不动，14 件组腾第 18 格，15 件组腾第 18、19 格，三者都能到达 9 处相同的满包停点。这不能证明它们有相同来路。
- 合计 2691 次接触、5519 次回复。1349 段的覆盖口径不变。559 是控制输入下的成功次数，不能当作新增任务数或成功率。

[存读档复验](../../tools/stoneage_quest_request_quartet_capacity_lab.py)给每条历史建立独立临时档，保留既有物品来源标识。2554 次提交、137 次无变动。另测相同背包不同历史、调换存档、第二件发放缺失、原子替换失败、重试与旧步骤。所有写入限于临时档。

## 13 和 45 的七件材料

[原材料对照](../../tools/stoneage_quest_request_collection_sources.py)将七件列为任务接取之外需要补入的物品。本次按同一批 PC 文件核对 [NPC 参数](../../tools/stoneage_quest_request_collection_npc_links.py)和[场景引用](../../tools/stoneage_quest_request_collection_encounters.py)。表格采用原文件位置，行和列从 1 起算。

| 任务 | 物品 | 变体 | 模板 | 所在记录 | 场景编号 |
|---|---:|---:|---:|---|---:|
| 13 | 2428 | 513 | 515 | sb_nusu1.arg 第 9 行 | 10701 |
| 13 | 2429 | 514 | 516 | sb_nusu2.arg 第 8 行 | 10703 |
| 13 | 2430 | 515 | 517 | sb_nusu3.arg 第 9 行 | 10705 |
| 45 | 2760 | 1305 | 678 | 组 711，场景表第 34 行第 13 列 | 100 |
| 45 | 2761 | 1306 | 679 | 组 712，场景表第 90 行第 12 列 | 200 |
| 45 | 2763 | 1307 | 680 | 组 713，场景表第 355 行第 18 列 | 400 |
| 45 | 2762 | 1308 | 681 | 组 714，场景表第 288 行第 14 列 | 300 |

13 的三份参数均能回到唯一创建记录和模板，另有物品参数 2431。三处 enemyno 各含两个编号，只把与物品表链条对应的一项列入上表。两份编组表的 513 至 515 作为组编号指向的是 1055 至 1057，场景表中七次同号组引用均不能用来证明 13 的材料来源。

45 的四个组在第 3 列均有 2764，第 4 列分别是对应材料。每组还含其它变体。第 123、125 行第 6 列的 713 是坐标值，排除。2763 和 2762 的顺序严格保留。两套变体表的配对数值不同，保留差异，不换算概率。

这些结果限定在文件引用。没有验证相遇、战斗、奖励转移或实际取得材料。45 的交付服务仍未返回，不能据此宣称完成。

## 复核

```sh
python -m tools.stoneage_quest_request_quartet_capacity
python -m tools.stoneage_quest_request_quartet_capacity --used 15 --holes 5 12
python -m tools.stoneage_quest_request_quartet_capacity --used 15 --holes 5 12 19
python -m tools.stoneage_quest_request_quartet_capacity_lab
python -m unittest discover -s tests -p 'test_stoneage_quest_request_quartet*.py'
python -m tools.stoneage_quest_request_collection_npc_links
python -m tools.stoneage_quest_request_collection_encounters
python -m unittest discover -s tests -p 'test_stoneage_quest_request_collection*.py'
```

持有同一份私有原件时，首条命令与两项收集核查可加 `--root` 指定含 data 的私有目录。逐条比较的数值序列摘要为 `5bd4cc6174cb44f6feafcccdaf5501aabb1bfe8c8fafd13a93a9ada0a7b9519a`。两个查询例在同一初始条件下仅差第 19 格。格号从 5 到 19，按升序输入，只允许对应原档中确实由占位物占用且在本批范围内的组合。

回退时单独撤销本次合入。任务 9 至 12 的满包对照在以上受控范围内结束。尚未验证真实清包途径、玩家存档、实机交互或原生分配。接续核对 13、45 号收集交付的容量、失败与重试。服务未返回时只保留已见前段。战斗、正式入口和冻结模块不变。
