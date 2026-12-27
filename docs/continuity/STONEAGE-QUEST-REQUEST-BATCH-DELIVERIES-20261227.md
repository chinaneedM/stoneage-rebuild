# 任务剧情 · 多件交付与 18 号确认

接续[发物核对](STONEAGE-QUEST-REQUEST-GRANT-OPERANDS-20261227.md)。[#1432](https://github.com/chinaneedM/stoneage-rebuild/pull/1432) 合入 `51de2cbbb0a3498388cd2ab6ad7a7df37d832c85`，树 `641310f3a27035799fbfa0a08e935bcf75ae4d17`，[任务检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52073327942)与[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52074681268)通过。本次仅读取同一 PC 载体的公开数值记录，未执行游戏或修改原回执。

## 31 个直接发物段

[原始项表](../../tools/stoneage_quest_request_grant_operands.py)中 24 段显式数量大于一，9 段有多项，2 段同时满足。按来源脚本、原段号和段摘要去重，共 31 段。序号从零起算。

| 最高可核实的记录 | 段数 | 核实范围 |
| --- | ---: | --- |
| 带角色状态的交谈 | 6 | 84 次，含中途改选、容量和故障对照。仅 5 段有与主要开窗相同起步且未注入故障或中途换物的确认 |
| 仅有背包观察 | 13 | 99 条，含复核同一次操作的记录。未据此推导任务结束 |
| 仅开窗、拒绝或前置检查 | 12 | 直接发物表下标 188、201–203、210–212、219–221、301、322。缺可核实的发物结果 |

[开窗对照](../../tools/stoneage_quest_request_batch_openings.py)按条件组分别核对 43 份主要输入，其中 34 份选中目标，9 份在同段改选其他组。另有 33 份独立对照，5 份选中，14 份改选，13 份未选段，1 份在提早写入前停止。各表下标不可替换。例如 18 号的直接发物下标 187 对应交付开窗 15，旁边的无编号段 188 对应另一张表的扫描 162、输入 159。

## 84 次交谈中的发物与完成位

[交谈核验](../../tools/stoneage_quest_request_batch_deliveries.py)把起步、交谈中途被试验改变后的输入、请求顺序、实际写入格和返回时的袋内物品分开。20 份起步与该段主要开窗相同，其中 8 份被注入故障、1 份中途改变背包，余下 11 份分属 5 段。起步相同仍不拼接样本。

| 来源编号 | 交谈 | 请求件数 | 入格件数 | 全部发齐的交谈 | 写完成位但未发齐 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4 | 6 | 32 | 30 | 2 | 0 |
| 6 | 5 | 6 | 4 | 2 | 0 |
| 12 | 16 | 26 | 22 | 10 | 0 |
| 18 | 10 | 16 | 11 | 4 | 5 |
| 53 | 46 | 97 | 82 | 23 | 15 |
| −1，boy04 提示 | 1 | 2 | 2 | 1 | 0 |
| 合计 | 84 | 179 | 151 | 42 | 20 |

另 42 份中，14 份只发出一部分，14 份已请求但零入格，6 份未申请发物，8 份中途改选。共有 47 份写入完成位，其中 20 份未发齐。后者包括 10 份创建或插入故障、10 份容量对照。53 号仍保留未扣物却写完成位的观察。以上数字只描述固定试验，不能推算正式客户端故障率。

### 18 号为何仍缺开窗 15 的确认

10 份同段确认都以 15 级和已完成 19 号为起点。开窗 15 是 1 级、进行 18、没有完成位、第 5 格有 2465。另一个无编号输入虽也是 1 级并带 2465，但没有进行 18，实际选择第 3 段。10 份中有 5 份只差等级和完成位，另外 5 份还差格位，均不替代开窗 15。

- 无空格时未申请或写完成位。只余一格时请求 2467、2484，仅第 19 格取得 2467，仍写完成位。创建或插入第二件失败的两个试验保留第 6 格首件，两件均成功的 4 份维持原顺序。
- [18、19 号内部校验](../../tools/stoneage_quest_request_jaruga.py)以前会接受调换顺序且同时改写第 19 格、或把第二件改成重复 2467 的副本。原始文件另有摘要保护。现在逐条核 37 份独立输入和 10 个回执字段。370 次逐字段改动以前可通过 292 次，修正后全部拒绝。

## 背包观察的证据范围

[背包核验](../../tools/stoneage_quest_request_batch_exchanges.py)中 75 条有直接保存的记录，24 条经固定整列摘要复核。只有 44 条保存了实际背包后态。99 条中 61 条全部插入、19 条部分插入、10 条在容量检查停下、3 条无空位、1 条创建故障、5 条插入故障。另列 17 次改选离开、6 个携宠前置开窗，不计入这 99 条。按最后选中的段核实际操作，未把原始选段当成最终结果。

例如 nevent01_1 第 0 段在剩余交换表 windows[14].rows[4] 请求 2437、11872、11872、11863，仅插入 17、18、19 格。最后一次没有成功，外层仍返回 1。mary12 也存在先选第 0 段、末次转到第 1 段只发一件的记录。

## 复验与接续

```sh
python -m tools.stoneage_quest_request_batch_deliveries --coverage
python -m tools.stoneage_quest_request_batch_deliveries --index 187
python -m tools.stoneage_quest_request_batch_deliveries --number 18 --details
python -m tools.stoneage_quest_request_batch_exchanges --details
python -m unittest tests.test_stoneage_quest_request_batch_openings tests.test_stoneage_quest_request_batch_deliveries tests.test_stoneage_quest_request_batch_exchanges tests.test_stoneage_quest_request_jaruga_controls
```

下一步核验 21 号原记录与 22 号独立服务试验，重点检查能否给未返记录虚加后态、扣物或奖励。原开窗数组 72 份输入、5 个接取段、12 个结束段缺口分别保留。未开放正式入口，冻结与战斗锁定不变。回退一并撤回本次工具、检查、测试及接续记录，无存档迁移。
