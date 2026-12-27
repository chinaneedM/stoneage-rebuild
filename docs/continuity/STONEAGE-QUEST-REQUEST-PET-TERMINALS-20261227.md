# 任务剧情 · 6、31 号七处发宠调用，停在哪里

接续[字段 30 归属](STONEAGE-QUEST-REQUEST-CROSS-FIELD30-20261227.md)。[#1444](https://github.com/chinaneedM/stoneage-rebuild/pull/1444) 合入 `cf698d2ac73800a6e7ae21edf87970b48e439901`，树 `c02e1c9c706686ec9014355e4a13cfbf6defd563`。[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52101090941)和[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52099720251)通过，后者 2,541 项。

**七个独立确认都止于 `_NPC_EventAddPet`。** 未保存该服务的返回值或调用后的状态。调用前最后一次扫描没有扣物或销毁物品的记录。看不到后续结果，无法判断宠物是否入队、任务是否完成，也不能断言调用失败或已回滚。

## 从开窗反查试验

下标从零起算。分别查[开窗](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json)的 `openings`、[确认试验](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json)的 `trials` 和[扣物条款](../../research/recovered/STONEAGE-QUEST-REQUEST-DEBIT-OPERANDS-20261226.json)的 `rows`。扣物列只是脚本条款。

| 任务 | 脚本尾名、段号 | 开窗 | 试验 | 条款下标 | 条款中物品与数量 | 确认前的物理格 |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 31 | ev28_ed1 第 0 段 | 2 | 13 | 132 | 2517，数量省略 | 5 |
| 31 | ev28_ed2 第 0 段 | 3 | 14 | 133 | 2517，数量省略 | 5 |
| 31 | ev28_ed3 第 0 段 | 4 | 15 | 134 | 2517，数量省略 | 5 |
| 31 | ev28_ed4 第 0 段 | 5 | 16 | 135 | 2517，数量省略 | 5 |
| 31 | ev28_ed5 第 0 段 | 6 | 17 | 136 | 2517，数量 1 | 5 |
| 6 | event06_1 第 0 段 | 19 | 26 | 264 | 2414，数量 1 | 5、6 |
| 6 | event06_1 第 1 段 | 20 | 27 | 265 | 2414，数量 1 | 5 |

开窗 2–6 和 19 的完整开窗行在 178 个位置中出现 105 次，开窗 20 所在的另一种行出现 34 次。再比背包格位、进行位、完成位、等级、字段 17 和指定的字段 30，前五站仍有五处一致。服务试验 13–17 的完整扫描和读取摘要相同，26 和 42 也有相同扫描。27 与 51 同扫描。42 属于 64 号，51 属于 47 号。查询保留脚本、段号、组号、段摘要和各表下标。整份原始试验的摘要与补上脚本及输入后的证据摘要分列。

## 拒绝和确认

七份试验都保留四次扫描。下标 0 打开 `[0,12,235]`。从这里分别观察两个选择。

- 下标 1 回复 8，拒绝后返回，没有下一个窗口。
- 下标 2 回复 4，打开 `[0,1,430]`。下标 3 回复 1，进入发宠服务。最后扫描的返回表只有 `ExChangeManEventCheck`、`ItemFullCheck` 和 `EventFile`。后两项各为 `[1]`。没有发宠服务结果。

据此保留两条独立的扫描路径 `[0,1]` 和 `[0,2,3]`。读取过程只保存整组摘要，不能据此还原每个回复的读取明细。

### 6 号的相同输入

[早期试验](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json)中，两件 2414 来自同一组的前两步。随后另一脚本重写进行位，再回到原脚本拒绝。一件、三件的拒绝各自预置。`offers` 存了选段、窗口头、拒绝后的窗口头和状态，没有存按键列表。试验代码可见选择 8，查询中的 `recorded_replies` 仍保留 null。

开窗 20 与 22 从第 5 格一件 2414、进行 6、无完成位、1 级、字段 17 为 20 开始。窗口头和回复 `[4,1]` 相同。开窗 22 在 `event06_2` 第 2 段补到第 6 格并返回。其后态与开窗 19 起点相同。开窗 20 在 `event06_1` 第 1 段停下。三次独立试验没有同组接续。

[消息试验](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)的输入 14 展开为下标 40–42。40 与开窗 19 的起点相同，选中的是 `event06_2` 第 1 段，重写已有的进行 6，窗口头为 `[0,4,231]`。另两次未进行或已完成，均停在 `_rand`。

[从 1 号接续的对照](../../tools/stoneage_quest_request_first_followup_boundaries.py)还保留第 5 格的 2427。两件 2414 位于第 6、7 格，完成位有 1。该对照只投影七列扫描，另留中间返回与读取的组合摘要。无原始资料参数时只核对固定预期。16 个往返试验共用这一边界，没有新增 16 份服务返回。

### 31 号的独立分支

[站点路线](../../research/recovered/STONEAGE-QUEST-REQUEST-STATIONS-20261226.json)从第 7 步的同一后态分别访问五站。31 级、2517 在第 10 格，五次都选择 8 并返回。五个独立确认从 1 级、第 5 格只有 2517 开始。拒绝与确认的输入不同。

[重访试验](../../research/recovered/STONEAGE-QUEST-REQUEST-DELIVERY-REVISITS-20261226.json)的 `checks[3:7]` 只保留成对摘要和两步申请、入格、后态。第 4、5 处的可见列相同，成对摘要不同。不能把摘要校验用的预期对话当成原始逐步记录。

[消息试验](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-SPECIAL-20261226.json)下标 0–8 全部预置已完成 28、31。有宠时的九份摘要只分两组，末站空包与前四站带物品的第一组相同。它们的 `accept_del=[1]` 来自另一段消息。空队对照均停于 `_rand`。这些输入都没有证实宠物来自七个确认中的任何一个。

## 复核和回退

```sh
python -m tools.stoneage_quest_request_pet_terminals
python -m tools.stoneage_quest_request_pet_terminals --number 31
python -m tools.stoneage_quest_request_pet_terminals --trial 26
python -m tools.stoneage_quest_request_pet_terminals --opening 6
python -m tools.stoneage_quest_request_pet_archive --details
python -m unittest tests.test_stoneage_quest_request_pet_terminals tests.test_stoneage_quest_request_pet_archive
```

[终点查询](../../tools/stoneage_quest_request_pet_terminals.py)按任务号、开窗或试验下标三选一。对照项独立列出，`matching_positions` 可查同扫描和同原始试验的位置。完整目录扫描及新来源处理见[全档复查](STONEAGE-QUEST-REQUEST-PET-ARCHIVE-20261227.md)。

新增[终点测试](../../tests/test_stoneage_quest_request_pet_terminals.py) 15 项、[目录测试](../../tests/test_stoneage_quest_request_pet_archive.py) 8 项。本地 213 项关联测试通过。178 个开窗仍为 93 返、12 停、1 拒、72 待核，仍缺 5 个接取段与 12 个结束段的连续记录。未调用原客户端或读取玩家档，未改变正式入口及冻结模块。回退可撤回工具、测试、工作流和文档，无存档迁移。

下一步回查 10、11 号的开窗 53、54，核对同脚本其他选段及各自的实际输入。只在存在相同来源、相同条件的回复时更新结果。
