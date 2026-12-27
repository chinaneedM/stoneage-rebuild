# 任务剧情 · 6 号交叉试验的字段 30 归属

接续[五种物品的来源](STONEAGE-QUEST-REQUEST-MATERIAL-OCCURRENCES-20261227.md)。[#1443](https://github.com/chinaneedM/stoneage-rebuild/pull/1443) 合入 `abca4b97807e26e5a51505d7a6e9d9c9a566d331`，树 `b484d220fc65b6123b08c6b3cc5cd5a207af2661`。[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52098308029)通过。上次完整[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52096756681)通过 2,540 项。

## 修正了什么

[端点表](STONEAGE-QUEST-REQUEST-ENDPOINT-CHECKS-20261227.md)曾把四组交叉试验的组名首位当成 6 号的字段 30 输入。[取样逻辑](../../tools/stoneage_quest_request_branching.py)在每次交谈前重新设值，只有站点 21、22 接受这个方向输入。两处 6 号站点 61、62 均未指定。现让取样和[端点比较](../../tools/stoneage_quest_request_multiple_gaps.py)共用 `field30_for_site`，不改变取样行为。原始[交叉试验](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json)保持不动。

| 试验 | 站点顺序 | 逐站指定的字段 30 | 6 号领完物品后的实际下一步 |
| --- | --- | --- | --- |
| 1-2 | 22、21、61、62 | 1、1、空、空 | 本组结束，已完成 2 |
| 2-2 | 21、22、61、62 | 2、2、空、空 | 本组结束，已完成 2 |
| 1-6 | 61、62、22、21 | 空、空、1、1 | 站点 22，接取 2 |
| 2-6 | 61、62、21、22 | 空、空、2、2 | 站点 21，接取 2 |

空表示此接触未另给该字段。不能推断角色真实保存的值，也不等同于指定整数 0。交叉样本的 `event2_field30` 保留 2 号方向，`field30` 只报告用于比较的 6 号领物接触。

## 影响范围

42 对端点比较中，未发现记录差异的从 1 对改为 3 对，只有字段 30 不同的从 2 对改为 0 对。三处都与开窗 19 的起点相同。早期路线后续重写进行位并拒绝发宠，另两条转去 2 号。不能把开窗 19 的独立确认移接到其中任意一条。原有 5 个接取段、12 个结束段未连通，开窗仍为 93 返、12 停、1 拒、72 待核。

```sh
python -m tools.stoneage_quest_request_multiple_gaps --number 6
python -m unittest tests.test_stoneage_quest_request_multiple_gaps tests.test_stoneage_quest_request_branching tests.test_stoneage_quest_request_bidirectional_handoffs tests.test_stoneage_quest_request_reply_reads tests.test_stoneage_quest_request_opening_outcomes
```

本地 59 项通过。未运行客户端或改写玩家档，冻结模块和正式入口不动。回退可整体撤回本次字段归属、测试及文档，无存档迁移。

后续对照 6、31 号的七个发宠停点，核对各自的脚本、扣物条款、试验位置、拒绝分支和最后保留的返回字段。另按档案位置区分模式、摘要和完整扫描。
