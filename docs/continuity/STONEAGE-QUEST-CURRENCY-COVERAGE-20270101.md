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


## 2027-01-01｜确认返回中的余额与物品效果分离复核

复用同一隔离作业 [#1589](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53108736222)，将原始 87 个 GetStone 输入与两个固定 DelStone 位置的 14 个边界/故障输入分开核对。原始回执 SHA256：GetStone `77bde82ce07f80baca7d52196d626775da65719ad10216ceb79be9e24c75a561`；固定费用 `560bd85f75ecaf81984ef8b358056faf9bdbe3551e868d067441ec721e1578bc`。两份回执均重复两次，未连接真实钱包、未写玩家存档。

- **GetStone：** 87/87 个确认输入均在最终确认阶段增加声明金额；249 个格位被清除，但仅 1 件物品实际入格。数量明确写为 1 的 48 个输入均未清格；数量省略的 39 个输入发生清格。另有 13 个输入所声明的物品在初态缺失，12 个对照中补入一个额外单位后确实清除该单位；第 165 项是未声明物品的负对照。第 14 项为明确数量 2、初态仅持有 1 件的短缺例，未清格。不能将金额入账视为物品交付，也不能从这批不同条件推导通用扣物规则。
- **固定 DelStone：** 14 个试验中 9 个发生扣款，5 个未扣款；其中 4 个“已扣款但未入格”来自创建失败或插入失败控制。余额不足的三个边界输入（111 号初始 99/999 对 1000；321 号初始 49 对 50）均未扣款、未请求物品、未入格。足额和多 1 的正常输入均按对应确认阶段扣款并入格；拒绝输入不变。
- **语义边界：** 这证明受控 PC 社区参考载体的脚本回调路径存在“钱与物品分离”及“扣款与插入非原子”的观察结果；不证明官方原服必然如此，也不证明玩家实机、服务端事务回滚或自然任务路线。不得把故障注入结果改写成常规玩家遭遇。

独立复核：`tools/stoneage_quest_currency_returns.py` 与 `tests/test_stoneage_quest_currency_returns.py`；#1589 的 `joint-exchange` 作业通过。验收断言包括 87 组/78 段/11 脚本、53 个既有对照、87 次金额增加、249 次清格、1 次入格、9/14 次扣款及 4 次扣款未入格。后续分析必须继续区分“窗口返回、余额写入、物品请求、物品插入、任务标记和服务返回”，不可将它们合并为一个“交付成功”字段。
