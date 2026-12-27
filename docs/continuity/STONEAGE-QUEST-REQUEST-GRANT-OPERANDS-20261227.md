# 任务剧情 · 直接发物的顺序和数量复核

接续[材料去向](STONEAGE-QUEST-REQUEST-MATERIAL-HISTORY-20261227.md)。[#1431](https://github.com/chinaneedM/stoneage-rebuild/pull/1431) 合入 `72293ced3a12123483ebce0e582e0cdb5c3e9ed5`，树 `90ce1ce92303e7fe0df213df94bba9be65a9b41e`，[任务检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52072021893)和[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52073203730)通过。仅处理同一载体的既有数值资料和临时副本。

## 27 号多发一件仍能通过内部比较的问题

在 exchange_both 第二次交谈的副本中，保留第 5 格的 2534，清除第 6 格的 2536 后发 2535。再向第 7 格多发一件 2535，同时修改发物请求、插入格、背包后态和动作序列，原来的[中途核验](../../tools/stoneage_quest_request_intermediate.py)仍接受。原因是只要求每件物品都在允许的编号集合中。原始资料没有改动，外层文件摘要仍有效，未发现实际玩家档多发。

[发物核对](../../tools/stoneage_quest_request_grant_operands.py)保留原始顺序和显式数量。对已有完整发物请求的交谈逐项比较。仅在这批可核对样本里，无数量后缀的每项与一次请求对应，资料仍记 null。拒绝、服务停点和故障另行判断。没有从静态声明推断实际所得。

- 中途 82 段的 94 份回执包括 91 份入格、2 份不变、1 份拒绝。另对 91 份入格副本分别少发一次、替换末件，再对尚有空格的 90 份多发一次，并同步修改格位、动作和后态。272 个改动全部被拒绝。
- [开窗与后续回复](../../tools/stoneage_quest_request_opening_outcomes.py)同时核对请求清单和首个空格。保留满包已请求未插入、服务未返两类例外。[提示窗](../../tools/stoneage_quest_request_message_credits.py)按实际选段而非试验目标核数量，保留只显示提示、无需申请的记录。
- 2417 的一次 15 件、2414 的一次 2 件和一次 1 件、18544 的一次 2 件分别核对。记录相同编号不代表相同数量。

## 直接发物表如何与交谈对应

[物品操作表](../../research/recovered/STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-23-NPC-ITEM-TRANSFERS-R1.json)有 410 个文件、1,246 条操作。用来源路径、字节数、文件摘要及原始 TYPE 行匹配 1,349 段目录。按每条记录的真实位置核对 912 条交谈操作。核对外的记录保留在全表查询中，不分配交谈段号。

| 操作 | 全表 | 已定位到交谈段 |
| --- | ---: | ---: |
| 直接发物 | 532 | 420 |
| 扣物 | 659 | 442 |
| 随机发物 | 55 | 50 |

直接发物分布在 207 份脚本，295 段交付、78 段提示、47 段接取。若使用物品操作表内部的上下文序号充当原始段号，会错配 125 段，其中 99 段没有发物、20 段编号不同、6 段仍是相同编号。按原始行号可避免误配。434 个发物项包含 222 个不同编号，287 项未注明数量，123 项明确为 1，24 项大于 1。9 段有多项，其中 3 段原顺序与按编号排序不同。空项、无法解释的扣物参数以及数量缺失的后缀均不补值。

## 换物前后的证据

- 扩大到全表 532 个直接字段和 55 个随机字段后，2533、2534、2766、2767 仍只在扣物字段出现，合计 5 处。另 5 个随机字段没有精确的生成位置引用，未并入 50 段交谈。
- 2766 在两个独立的无编号脚本第 15 行出现。每处各有单件、同另一物品前后换位、两件共 4 份试验。8 份合计清掉 10 个 2766，夹带的 2416 均保留，随后停在随机调用，未取得返回值。另有 4 份 2767 清除记录，其中 2 份插入 2769，2 份失败。不能当作同一操作。
- 260 份敌人参数表里只有 7 个物品编号引用。与 2535 对应的参数文件及生成位置都已核对，关联楼层 31805、敌人编号 1004。第 6 行列 2535，第 7 行的偷取字段为 1。没有给出物品实际流向。不能据此认定掉落，也不能断言未出现的四种材料不会掉落。

## 复核与下一步

```sh
python -m tools.stoneage_quest_request_grant_operands --item 2535
python -m tools.stoneage_quest_request_grant_operands --item 2766
python -m unittest tests.test_stoneage_quest_request_grant_operands tests.test_stoneage_quest_request_material_stops
python -m unittest tests.test_stoneage_quest_request_intermediate tests.test_stoneage_quest_request_opening_outcomes tests.test_stoneage_quest_request_message_credits
```

下一步从已定位多件或多项的接取和交付段核对其他独立回执，优先排查 18 号开窗 15 的回复证据以及 21 号随机服务边界。无连续回执不更新完成数。72 个待核开窗输入、5 个接取缺段和 12 个结束缺段分开计。战斗锁定、其他模块冻结、正式入口关闭。回退一并撤回核对工具、三个校验入口、测试、工作流与接续记录，原数据无需迁移。
