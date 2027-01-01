# 金额声明、首窗报价与余额回写

这次把 [115 条金额原始记录](../../research/recovered/STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-22-QUEST-CURRENCY-SOURCE-R1.json)逐条接回[当前任务目录](../../tools/stoneage_quest_current_coverage.py)。脚本路径、整文件摘要、类型行、事件行、条件摘要及段落摘要共同定位。同一编号、同一数字或同一行摘要都不足以独立认定段落。

## 目录差异

- 99 条 GetStone 都能定位到交付段，数值与原目录一致。尚不能据此认定有收入。
- 16 条 DelStone 在旧目录中均未作为金额字段列出。9 条交付、5 条接取能补到已有段的独立对照表。两个额外脚本 extra/event/osaisen 与 extra/event/osaisen2 都是 36 号接取、固定 50，均无对应目录段，保留两个不同地址。
- 无编号扫描 0、2、4、6、8 在 11 级显示 33。334、335、336 分别在 50、30、70 级显示 2000、600、2800。以上八处和等级乘数吻合。[321](STONEAGE-QUEST-ORDINARY-INPUTS-20270101.md) 的固定 50 没有在首窗显示，仍停在扣款前。另一个已有段 giiru/event/giruev2_1 声明 1000，本表尚未绑定余额试验。

## 独立试验

按各档案原始位置计数。每次使用受控余额，统计范围只涵盖下列三批。前后两轮保存的同一记录只用一个地址。问答和售票的初始等级、物品或余额与前述扫描可以不同，结果不回填到另一组输入。

| 档案 | 原始样本 | 归入收费段 | 写入余额 | 其中余额归零 | 其中未入格 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [售票](../../tools/stoneage_quest_request_minus_ticket_checks.py) | 269 | 155 | 118 | 93 | 10 |
| [问答入口](../../research/recovered/STONEAGE-QUEST-QUIZ-EXTERNAL-TICKET-CALLBACKS-20261231.json) | 51 | 39 | 21 | 6 | 6 |
| [四处接取](../../tools/stoneage_quest_request_garuna_cost_inputs.py) | 40 | 34 | 22 | 18 | 8 |
| 合计 | 360 | 228 | 161 | 117 | 24 |

售票按结算阶段实际选段归属。10 次开窗时选中免费段，后切到收费段并扣款。另有 20 次扣款前报价由 33 变 36 或相反，实际回写均符合末次报价。问答按报价段收录，含明确拒绝。接取只收录命中对应 REQUEST 段的输入。未选中收费段的样本均未见余额写入。

零余额回写与无回写分列。24 次扣款未入格含特设的创建或插入失败，和余额归零可重叠。这里没有统计实机风险，也没有验证回滚、自然资金来源或玩家存档。12 条扣款声明有独立回写证据。其余 4 条保留原缺口。当前目录及原始记录均不改动。

## 复查

```sh
python -m tools.stoneage_quest_currency_coverage
python -m tools.stoneage_quest_currency_coverage --script chatroom/ticket1000
python -m tools.stoneage_quest_currency_coverage --script poru/mary11
python -m unittest tests.test_stoneage_quest_currency_coverage
```
