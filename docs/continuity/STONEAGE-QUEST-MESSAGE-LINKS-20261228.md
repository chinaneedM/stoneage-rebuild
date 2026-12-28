# 消息首窗与独立回复的原址对照

基于 [#1476](https://github.com/chinaneedM/stoneage-rebuild/pull/1476) 合入后的 main `e32c41697ef536bc1c3f6495d526a789fb728186`，tree `31d6e6415d98e5c1b6a6ac85578cab812b1417d8`。此前任务检查 52277188093 通过 3,119 项测试，主线检查 52278348521 通过。

## 普通首窗与后续回复

在 1,046 个 OPENINGS 和 49 个 ALTERNATES 位置中，用脚本、起始格位、进行位、结束位、等级、字段 17 和实选段组核对 16 份档案的 529 个对照与 1 个正常接取位置。16 个首窗找到 19 条关联。以下下标从零开始，位置省略最外层的 observation 或 observations。无窗口指独立对照没有窗头和回复。

| 档案 | 下标 | 原目标 | 实选段与组 | 对照类别 | 独立记录位置 |
| --- | ---: | --- | --- | --- | --- |
| OPENINGS | 128 | [9, 1] | [9, 1] | 消息回复 | SINK.controls.missing_2706 |
| OPENINGS | 148 | [1, 1] | [1, 1] | 消息回复 | SINK.controls.held_7 |
| OPENINGS | 177 | [3, 1] | [1, 1] | 接取对照 | ROUTES.transfer.controls.0-factory、ROUTES.transfer.controls.0-insert、ROUTES.transfer.controls.0-pass-lost-1、ROUTES.transfer.main.0 |
| OPENINGS | 178 | [2, 1] | [2, 1] | 无窗口 | ROUTES.transfer.controls.wrong-site |
| OPENINGS | 198 | [3, 1] | [3, 1] | 无窗口 | DIVERGENT.without_22.0 |
| OPENINGS | 500 | [3, 1] | [3, 1] | 消息回复 | RURI.controls.without_4 |
| OPENINGS | 609 | [1, 1] | [1, 1] | 消息回复 | PORU.63.controls.end63 |
| OPENINGS | 630 | [6, 1] | [6, 1] | 消息回复 | PORU.64.controls.without_63 |
| OPENINGS | 704 | [1, 1] | [1, 1] | 消息回复 | QUIZ.controls.with47_0 |
| OPENINGS | 705 | [2, 1] | [2, 1] | 消息回复 | QUIZ.controls.end0 |
| OPENINGS | 707 | [1, 1] | [1, 1] | 消息回复 | QUIZ.controls.with47_1 |
| OPENINGS | 708 | [3, 1] | [3, 1] | 消息回复 | QUIZ.controls.end1 |
| OPENINGS | 709 | [5, 1] | [3, 1] | 消息回复 | QUIZ.controls.end1 |
| OPENINGS | 718 | [2, 1] | [2, 1] | 无窗口 | CHAIN.controls.3-done |
| OPENINGS | 732 | [4, 1] | [4, 1] | 消息回复 | ROUTES.interlock.controls.no-4-0 |
| ALTERNATES | 15 | [3, 1] | [3, 1] | 无窗口 | ROUTES.transfer.controls.end-7 |

- 11 个消息首窗对应 10 个独立回复。708、709 都选中第三段第一组，共用一处。704、707 的回执内容相同，但脚本和位置不同，分别计入。
- 4 个无窗口对照均无变化。177 的 4 个接取对照仅正常记录在第 6 格插入物品 2425 并写入进行位 7。创建失败、插入失败、回复前物品变化各自保留。
- 以上共有 18 个独立地址。首窗与对照分别记录，不能据此推定两次接触连续发生。未匹配的首窗也不能推定没有后续回复。

## 31 个转选交付段的入口

这些位置与上表互不重合。原目标均为消息，实际打开 12 个无编号交付段。

| OPENINGS 下标 | 个数 | 同脚本对照 | 核验结果 |
| --- | ---: | --- | --- |
| 0、2、4、6、8 | 5 | MINUS 例外 0 至 4 | 落在第 0 段第 1 组，第二至四组仍未决 |
| 1、3、5、7、9 | 5 | MINUS 同下标 | 原格位有物，交付对照空包 |
| 191 | 1 | MINUS 219 | 有结束位 20、21，独立交付对照没有这两位 |
| 574 至 593 | 20 | MINUS 293 | 20 个不同目标均转选第 2 段第 1 组，起始物品各异 |

前十个位置中，除 3 外都有同脚本、同等级及同起始格位的售票对照。9 份旧档都缺少进行位、结束位、字段 17，保留原档与复用地址。位置 3 的起始物品为 2054，目标交付段引用 2602。位置 191 不继承独立对照中第 5 格的 2486。这里没有增加[交付组核验](STONEAGE-QUEST-ACCEPT-GROUP-OUTCOMES-20261228.md)的返回数。

## 长条件与队伍变化

47 处 PATHS、HANDOFFS 转选对应 25 个 LONG 位置，其中 22 个位置同时出现在两表。23 处检查顺序完全相同，另 24 处多一次未命中的第 0 段检查。12 个长条件位置还与带结束位 17 的两种关键词对照重合。另列 2 个重复开窗。12 个 PRIORITY 对照对应 8 个 MINUS 首窗，均只差格位。

SPECIAL 的 12 至 17 各比对空包空队、带物空队、带物原队。前 3 组带物后空队选段不变，后 3 组发生变化。空队试验有 4 次重写进行位 55 或 57。19、20 的 5 份对照只有等级不同，保留未命中。

| 结束位 | 实选段与组 | 独立回复 |
| --- | --- | --- |
| 空 | [4, 1] | 回复 4，无变化，与 OPENINGS 732 共用 |
| 4 | [3, 1] | 回复 4、1，写入进行位 41 |
| 42 | [2, 1] | 未找到同输入回复 |
| 4、42 | [2, 1] | 未找到同输入回复 |

以上为 PC 参考档案中的数字记录，不推定官方版本、自然路线或实机效果。保留原始档案和既有 178 个编号交付输入的统计。

## 复核

```sh
python -m tools.stoneage_quest_request_message_reply_links
python -m tools.stoneage_quest_request_message_accept_links --index 191
python -m tools.stoneage_quest_request_long_message_checks --index 569
python -m tools.stoneage_quest_request_message_special_links --index 22
python -m unittest tests.test_stoneage_quest_request_message_link_scope
```
