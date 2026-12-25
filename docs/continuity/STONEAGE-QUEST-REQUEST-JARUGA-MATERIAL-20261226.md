# 任务剧情 · 2468 的来源与交付条件（2026-12-26）

接续[18、19 号同档复访](STONEAGE-QUEST-REQUEST-JARUGA-20261225.md)。[#1358](https://github.com/chinaneedM/stoneage-rebuild/pull/1358) 已合入 `a75cd7a3753f8472b8fb59b7c8071b52a5b65062`，树 `5b70112bb6f8932c8ffbdf19a18adeadd4bcc21b`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51811709354) 成功。冻结仓、依赖锁与 CURRENT 不变。

## 来源尚未闭合

同版两张道具表的 2051、2446 行均为编号 2468，94 列行摘要相同。核对 2205 个 NPC 文件，按数字边界检索只在站点 5 的参数找到 30 处。对照 295 个脚本共 1349 段，16 处持有条件、14 处扣件。420 段固定发放、50 段随机发放的明确数字没有 2468，另有一段非整数随机参数仍未解析。

重新提取 224 份 [ItemList 清单](../../research/recovered/STONEAGE-ITEM05-MIXED25-SHOP-STOCK-AND-ITEMSET-RECONCILIATION-R1.json)，含 184 份有链接及 40 份无链接。1588 个单值、136 个闭区间共展开 2385 个候选，均未命中。此范围不能排除其他服务和采集。

同一载体 bmitem.txt 共 36 行。第 2、14、26 行末组均出现键 22276、G 数值 30000 和两个 2468。这里只核实字段位置，未证明用途、物品方向、数量、启用条件或与任务的关系。不能作为材料来源或资金来源，也不能据此排除其他取得途径。

## 分开核验 14 档

[受控数字回执](../../research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-MATERIAL-20261226.json)用一件一槽、初始余额 99，另给 2478 和对应件数的 2468。实测从 1 至 14 件的余额增量如下。

| 件数 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 增量 | 400 | 1600 | 2400 | 3200 | 4000 | 4800 | 5600 |

| 件数 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 增量 | 6400 | 7200 | 8000 | 10000 | 12000 | 16000 | 20000 |

- 11、12、13 件加带 2467 时，只有 12 件保留它。14 件配 2478 已满 15 槽，清槽后 2481 落在槽 5，不能再加 2467。若保留前一页的实际终点 2465、2467、2484、2478，最多再带 11 件。以上均未推定原生堆叠方式。
- 24 份隔离试件有 20 份写金额，2 份只清凭证，2 份没有结算。重开只读首窗，未再次确认。24 份本地临时档分别验收。44 次中途故障均拒绝保存，包括 14 件档已扣件、余额已改、奖励尚未入包的情况。对每份会写入的档在替换文件时模拟失败，22 次均保留旧值，重试一次后拒绝再次结算。保留空槽和原物理顺序。
- 这些档案独立于上一页的通路。原件中的单次观察与本地事务处理分开记录。没有把 2468 写入行程、把受控金额拼入其他任务、开放商店或改玩家档。

## 复核

```sh
python -m tools.stoneage_quest_request_jaruga_material
python -m tools.stoneage_quest_request_jaruga_settlement
python -m tools.stoneage_quest_request_jaruga_sources > "$PRIVATE_TMP/stock.public"
python -m tools.stoneage_quest_request_jaruga_sources --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/stock.private"
cmp "$PRIVATE_TMP/stock.public" "$PRIVATE_TMP/stock.private"
python -m tools.stoneage_quest_request_jaruga_material --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/amounts"
cmp "$PRIVATE_TMP/amounts" research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-MATERIAL-20261226.json
```

原件模式另需两份 itemset、bmitem 和同版完整 NPC 目录。未证明自然来源之前转入 1 号任务的独立验证。保留此前的守点、服务和扣件差异。回退到上方主线，移除这一批独立工具及回执并恢复流程与入口，无存档迁移。
