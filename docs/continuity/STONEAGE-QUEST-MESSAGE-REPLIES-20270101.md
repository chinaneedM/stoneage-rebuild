# 普通消息回复与未选中的目标组

本次从[普通消息首窗](STONEAGE-QUEST-REQUEST-MESSAGE-OPENINGS-20261226.md)的 1,046 个目标条件组出发，按原位置复核 982 组带窗口的回复。测试限定于 PC 社区参考资料中的受控输入，未改变玩家存档。计数单位是条件组，不是任务数。可玩路线见[桌面核验进度](STONEAGE-QUEST-PLAYABLE-CHECKPOINT-20270101.md)。

## 两种分母

| 口径 | 有窗应答 | 无窗返回 | 转到别组 | 重复段待定 | 服务前停止 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 基础位置 | 948 | 42 | 52 | 3 | 1 | 1,046 |
| 补充位置 | 34 | 13 | 2 | 0 | 0 | 49 |
| 每个目标组只计一次 | 982 | 55 | 5 | 3 | 1 | 1,046 |

原先转到别组的 52 组中，48 组有补充输入。其中一组有两种补充输入，因此是 49 个补充位置。补充输入有 47 组实际选中原目标，剩下的 5 组继续保留转选。已有停点和重复段仍保留。55 个未显示窗口的输入没有发送任何应答。

## 两个需要连续翻页的位置

980 个窗口的首个应答为 4，随后关闭。基础位置 716 与 717 在首窗各检查 1 次，按窗口实际给出的选项连续翻页 8 次，再应答 4 后关闭。按调用顺序统计的检查次数都是 `[1,1,1,1,1,1,1,1,2,0]`。这也解释了为何首轮要求翻页后不能再次检查条件时验收失败。

每次二次检查都限定在同段同组，没有把另一个选择合并进来。首窗、翻页、最后应答均确认执行返回，格位、进行标志、完成标志、等级、字段 17 和余额保持原值。每个输入独立重复两次。这些结论不覆盖自然路线、画面表现或其他版本。

## 验收依据

[通过的联合复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53125512682/job/164510144468)对应 [#1593](https://github.com/chinaneedM/stoneage-rebuild/pull/1593) 提交 `4c1a6282e5cb4cc0dc9df053fa2d77abdc8b1151`、合并预览 `5cf08c3add610b1da47eb16706a3a322356c4503`。六项检查通过。合入 `15a6a0982f76867da63b0e690e6984df3dae347b`，文件树 `daef360138602f068446e6419f920b17b3400bda` 与复验头相同，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53130953561)通过。

```sh
python -m tools.stoneage_quest_message_reply_evidence --index 716
python -m tools.stoneage_quest_message_reply_evidence --source alternate --index 0
python -m unittest tests.test_stoneage_quest_message_reply_evidence tests.test_stoneage_quest_station_long_messages
```

下一批单独处理超过十组条件的 62 个消息段。按脚本及完整起始状态合并后由 786 个条件位置得到 722 个不同输入。每个输入只观察实际选中的窗口，保留所有目标位置，不将分流后的回复计给原目标。上一批联合检查耗时约 51 分钟，已接近 55 分钟上限。增加本批复验后，将该作业上限调到 70 分钟，保留全部原有检查。
