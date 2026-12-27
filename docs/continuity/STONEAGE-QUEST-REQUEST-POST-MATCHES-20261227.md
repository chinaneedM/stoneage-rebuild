# 任务剧情 · 72 个待核开窗的后态来源

接续[七处发宠停点](STONEAGE-QUEST-REQUEST-PET-TERMINALS-20261227.md)。[#1445](https://github.com/chinaneedM/stoneage-rebuild/pull/1445) 合入 `df1b3bea9ea451ff1ad804a17fd33865eaf7d4c8`，树 `ac74d5e7509135dc8e6a350dea57d699617dfc04`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52101188094)通过 2,564 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52102474808)通过。

**72 份待核开窗中，有 9 份能找到五项状态相同的记录。** 14 处命中里，8 处返回后状态改变，5 处返回后五项均未改变，1 处停在 `_rand`。只有 4 处保留同次试验的下一步。1 处换了脚本，另 3 处字段 30 不同。没有一条能直接补作待核开窗的回复。

## 查到的 14 处记录

[前次比对](STONEAGE-QUEST-REQUEST-REPLY-GAPS-20261227.md)从同脚本的已知回复查输入。这次从另一端查。把[开窗表](../../tools/stoneage_quest_request_opening_outcomes.py)的 72 个待核输入，与 87 份 `STONEAGE-QUEST-REQUEST-*.json` 里的 2,032 个显式 `post` 逐项比较。按背包格位和物品、进行位、完成位、等级、字段 17 精确核对，保留原顺序和数值类型。字段 30 在该数组外，单列比对。45 个站点输入都未命中，另 27 个中 9 个命中。没有显式 `post` 的压缩行、摘要和独立开窗不在后态搜索范围内。

表中下标从 0 起算。每个位置都可以按[查询结果](../../tools/stoneage_quest_request_post_matches.py)里的 `source` 和 `position` 找到包含 `post` 的原始行。目标、来源、下一次接触分列，未记录下一次接触的地方不跨试验拼接。

| 开窗下标 | 任务号 | 相同后态来自哪里 | 还缺什么 |
| --- | --- | --- | --- |
| 7 | 25 | [无编号试验](../../research/recovered/STONEAGE-QUEST-REQUEST-UNNUMBERED-20261226.json) `garunaev4#3` 把 2499 换成 2502。[消息标志](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)第 18 处本来就持有 2502 | 没有同组下一步去 `garunaev1` 第 6 段 |
| 8 | 23 | [消息发放](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json)第 3 处，进行 23，空包，2414 进入第 5 格 | 没有接到 `garunaev3` 的记录 |
| 9 | 26 | `garunaev1#3` 把 2500 换成 2501。消息标志第 6 处已持有 2501 | 没有同组下一步去 `garunaev4` 第 6 段 |
| 10 | 24 | 消息发放第 5 处同样在第 5 格得到 2414，进行 24 | 没有接到 `garunaev6` 的记录 |
| 11 | 27 | 消息标志第 32 处预置 2533，无进行位。停于 `_rand`，选段为 `[-1,-1]` | 停点快照不证明获得物品或服务返回 |
| 31 | 21 | [分支试验](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json) `initial[0]` 从空包取得 2486。唯一同脚本来源，选第 2 段 | 下一步改去 `event20_2`，缺 `event20_1` 第 3 段回复 |
| 32 | 21 | 消息标志第 59 处，持 2488，进行 21、完成 20。实际选 `event20_4` 第 1 段 | 原样保留，未记录随后访问 `event20_2` |
| 36 | 21 | 消息标志第 56 处，空包、进行 21、完成 22，重新写入进行 21 | 五项未变，缺同组下一步去 `event20_6` 的记录 |
| 47 | 2 | [方向试验](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json)的 `active_1` 已持有 2415。路线 1、8 及交叉 `1-2` 第一步各取得 2415 | 后三处下一步都是 `event02_1` 第 1 段第 1 组，回复均为 `[4,1]`。字段 30 依次为 1、8、1，目标为 2 |

两处消息发放的单空格对照把 2414 放在第 19 格，满包对照没有插入。即使同一来源有相同的读取摘要，比较时仍以实际格位为准。四处缺同段回复的下标 31、37、53、54 另见[物品与标志的先后](STONEAGE-QUEST-REQUEST-QUARTET-INPUTS-20261227.md)。

## 复核、更新与回退

```sh
python -m tools.stoneage_quest_request_post_matches
python -m tools.stoneage_quest_request_post_matches --index 47
python -m tools.stoneage_quest_request_post_matches --index 37
python -m tools.stoneage_quest_request_post_matches --details
python -m unittest tests.test_stoneage_quest_request_post_matches
```

筛选只接受待核开窗下标。未命中也保留输入和空数组。外层 `before` 是目标输入，内层 `before` 是来源开始时的五项，`next` 仅取同一有序试验的紧邻一步。状态改变不代表任务完成。五份已核来源绑定文件、版本和位置。每次重新扫描目录，新增相同后态只列作 `unreviewed`，不计入已核数。新增同脚本同输入的连续记录应回看原始选段、回复和服务结果，独立更新证据后才能改判。

本次[新增 15 项测试](../../tests/test_stoneage_quest_request_post_matches.py)，本地关联测试 175 项通过。178 个开窗仍为 93 返、12 停、1 拒、72 待核。5 个接取段与 12 个结束段仍缺连续记录。未使用玩家存档，未运行原客户端，未改正式入口和冻结模块。回退时可整体撤回本次查询、测试、工作流和两份说明，恢复前一接续链接，无存档迁移。

下一步按原位置复查 7–10 的四处换物和发放，核对各自后续交接所需的等级、完成位与实物格位，区分单独起步和连续试验。避免用 2414 同物、相近的窗口或重复写入的进行位替代接续证据。
