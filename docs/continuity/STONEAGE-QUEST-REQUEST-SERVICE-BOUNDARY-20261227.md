# 任务剧情 · 21 号原记录和 22 号服务试验

接续[多件交付](STONEAGE-QUEST-REQUEST-BATCH-DELIVERIES-20261227.md)。[#1433](https://github.com/chinaneedM/stoneage-rebuild/pull/1433) 合入 `09179c902da034e16c0544d8bb981b3e265b4f58`，树 `7dafeccdc4b1307fc1d8363a878a4b8bd846f626`，[任务检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52077437763)与[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52078799291)通过。只核对同一 PC 载体的既有公开数值记录及临时试验档。序号从零起算。

## 哪一步确实记录了选段

[分支原表](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)和[服务原表](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json)都记录了两次提示和答复 4、1，均停在随机发物服务。两份起步同为空包、进行 21、已完成 20、等级 1、字段 17 值 20。能确认的结果有区别。

| 记录 | 已保存的事实 | 证据止于 |
| --- | --- | --- |
| initial 第 3、4、5 步 | event20_4 第 0 段结束 20。随后 event20_6 扣第 5 格在第 2 步取得的 2487，接取 21。event20_5 返回且状态不变 | 既有记录走过中间一步，不能因状态相同省略它 |
| initial 第 6 步 | 重访 event20_4，记录提示、答复、停点和空调用表 | 未存选段、服务返回值或后态 |
| 服务试验 28 | 独立选中 event20_4 第 1 段第 1 组，编号 22。取消答复 8 独立返回。确认答复 4、1 到达服务，未进入扣物 | 无法给 initial 回填段号，也未观察到写入完成 22 |
| without_22 第 0 步 | 沿用与停点相同的五项输入做独立对照，event20_6 选第 3 段，没有窗口或状态变化 | 未取得 2488 |
| later 第 0–2 步 | 起步额外给定完成 22。event20_6 将 2488 放入第 5 格，下一步保留，event20_2 再扣它并在同格发 2489、结束 21 | 只证明给定前提后的连续过程 |

[第 1 段第 22 行](../../tools/stoneage_quest_request_random_operands.py)的五个静态候选是 2490–2494。2488 和 2489 是 later 中另外两段的直接发物。这里没有任何一次随机结果可供填入，也没有推断各候选概率。

## 选段对照与开窗差异

- 同一位置的[三份开窗对照](../../research/recovered/STONEAGE-QUEST-REQUEST-OTHER-ACCEPT-20261226.json)下标 8–10 分别记录第 1 段后拒绝、缺完成 20 未选段并停于 `_rand`、缺进行 21 选第 5 段且无窗口。未选段的停点与确认时的随机发物调用分开。
- [消息对照](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)下标 56–62 都没有改变五项状态。59 与 62 同在第 5 格持 2488，均进行 21、已完成 20。仅 62 还带完成 22。59 选第 1 段并开窗，62 选第 3 段并再次设置进行 21。两次都未记录确认发物。
- [八个开窗](../../tools/stoneage_quest_request_event21_boundary.py)与上表三组分支记录逐项比较。30、33、34、35 有同选段、同组、同首窗且同输入的回复。32 的完成集合只有 20，36 只有 22，分别与 later 第 2、0 步的 20 和 22 不同。31、37 在这三组内没有对应选段的回复。其他来源及全表结论不受这项局部比较影响。

## 核验程序修正

此前原文件摘要及整份试验档比对能拦住改写，但单独调用部分内层核验时可以夹带虚构的返回或物品。现按已固定的试验顺序、脚本、段、组、源段摘要及角色输入核对原始记录。拆分取消和确认前先验整行，再分别核对每个分支。缓存保留序列化初态，调用者获得独立的角色对象。保留不同试验中内容相同的记录。

| 改动副本试验 | 范围 | 已拒绝 |
| --- | --- | ---: |
| 服务记录拆分前 | 63 份，各改后态、奖励或读取摘要 | 189 |
| 取消及确认 | 126 条各改后态、读取摘要或服务返回。另对 63 条确认删前次检查或加物品调用 | 504 |
| 随机服务停点 | 34 份原输入与 111 份对照，各改后态、奖励或读取摘要 | 435 |
| 临时档内层检查 | 111 份对照，各改奖励、返回、重复输入标记或清空前次检查后重算摘要 | 444 |

上述 1,572 次是校验器的改动试验，各层会用到同一原记录。最后一组修正前内层接受 444 次，外层全部拒绝。修正后两层都拒绝，读回的仍是原背包。原有服务决策、分支、随机输入及随机汇总四份输出的序列化摘要与修正前一致。59 段 63 组的确认中，34 组停在随机发物、17 组停在发宠、12 组停在队伍检查，没有新增服务返回。

## 缩写成报告之前也要验完整记录

[多端点核对](../../tools/stoneage_quest_request_multiple_status.py)取 6 号两处、22 号一处和 31 号五处独立确认。[站点核对](../../tools/stoneage_quest_request_station_outcomes.py)也用到其中 31 号的五处。以前即使传入的副本加上奖励、补写服务返回、替换读取摘要、给拒绝分支添加扣物调用或抹去确认前检查，两个内部函数仍可以生成简短结论。现在先验完整记录，五处站点还要验原数组下标 13–17。额外 40 和 25 次改动均已拒绝，连同上表共 1,637 次。另有五次错位对照，单独计。

31 号有三种输入不能互换。连续接取保留第 5–9 格的五件和第 10 格的 2517，等级 31，五处均答复 8。补领对照等级也是 31，只有第 5 格的 2517。独立确认只有第 5 格的 2517，但等级为 1，确认后停在发宠调用。补领对照与独立确认的物品和格位完全相同，等级仍有区别。

[28 号重访表](../../research/recovered/STONEAGE-QUEST-REQUEST-DELIVERY-REVISITS-20261226.json)下标 3–6 每条只含前后两次接触。正常组第 0 次发到第 10 格，第 1 次转入 31 时未再发。创建失败、插入失败两组第 0 次写完成 28 但未入格，第 1 次才把 2517 放到第 10 格并接取 31。三条最后五项状态相同，都能与五处拒绝的起步对上，没有一处与独立确认起步相同。满包组两次都未入格，第二次未接取 31。上述比较没有给任一重访记录追加第三次接触。

## 复验和接续

```sh
python -m tools.stoneage_quest_request_event21_boundary --details
python -m tools.stoneage_quest_request_station_outcomes --handoff
python -m unittest tests.test_stoneage_quest_request_event21_boundary tests.test_stoneage_quest_request_service_decisions tests.test_stoneage_quest_request_service_decisions_lab tests.test_stoneage_quest_request_service_variants_lab tests.test_stoneage_quest_request_random_audit tests.test_stoneage_quest_request_multiple_status tests.test_stoneage_quest_request_station_outcomes
```

保留 178 份开窗中的 72 份待核输入，另有 5 个接取段和 12 个结束段缺连续记录。下一步核查 6 号两处发宠服务与 31 号五处停点的共同条件，分别核对接取、拒绝、独立确认及存读档后的输入。27 号仍缺同档取得 2533 的证据。未开放正式入口，其他模块冻结与战斗锁定不变。回退可整体撤回本次工具、测试、工作流和接续记录，无存档迁移。
