# 任务剧情 · 494 个交付段的开窗与扣物边界

接续[负号队伍条件与例外](STONEAGE-QUEST-REQUEST-MINUS-ROSTER-20261226.md)。[#1372](https://github.com/chinaneedM/stoneage-rebuild/pull/1372) 合入 `e2a02d01c5fce610a50c24a3c83e1a27b93edb9b`，树 `f3de404531cf970872ffc7d5dcae32ec31f642ed`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51896077337) 通过。CURRENT、锁文件、PET 及冻结模块不变。

## 494 个交付段

191 份脚本按脚本、目录段号、段摘要和组号对齐。同号、异号、两类负号及未拆分条件互斥。51 个旧交换段全部在负号内，逐个复核原有开窗组和缺口，不另加。段号从 0 起、组号从 1 起。

| 范围 | 段 | 至少一次开窗 | 可拆条件组 | 选中目标组 |
| --- | ---: | ---: | ---: | ---: |
| 同号 | 134 | 134 | 158 | 135 |
| 异号 | 10 | 10 | 10 | 10 |
| 负号、不涉及队伍 | 287 | 286 | 411 | 395 |
| 负号、队伍 | 48 | 46 | 75 | 73 |
| 负号、未拆分 | 15 | 5 | — | — |
| 合计 | 494 | 481 | 654 | 613 |

441 段的全部组均选中过，35 段只有部分组选中过，3 个可拆段未选中过。另有 15 段保留原条件，5 个 DR 沿用旧开窗，9 个 TIME 卡在时钟转换，1 个原件异常。开窗含提示，不能据此认定任务可自然到达、能确认交付或已收齐奖励。

41 个未选中组中，28 号的 23 组受选择顺序影响，16 组转到别段或同段其他组，2 组停在姓名读取。3 个可拆且未开窗的段是 event30_1 第 4 段、kikukuev 第 0 和第 1 段。event30_1 第 4 段与第 0 段的两项排除条件书写顺序不同，实际选择第 0 段。保留观测边界，不作全输入不可达结论。

## 负号交付对照

[411 组与 6 个附加对照](../../research/recovered/STONEAGE-QUEST-REQUEST-MINUS-OPENINGS-20261226.json)逐次核对两遍扫描和返回。4 处关键词从原件读取，省略时均转到提示。event20_2 在已有 20、21 完成及 161 进行标记时，对照 160 完成标记的有无，分别选到第 4 段和第 2 段。hekisei01 改变 2769 持有状态后仍未选中目标第 2 组。M_3000 另 6 段已按物理位置偏移校正，目录第 5 至 10 段对应物理第 6 至 11 段。未把数字显示当作实际扣款。

## 扣物和保存风险

[53 号材料对照](../../research/recovered/STONEAGE-QUEST-REQUEST-OTHER-DEBITS-20261226.json)含 52 个输入。6 个初始分流，8 个在确认前丢失条件，38 次抵达模拟发放。后者均见扣物返回 1，实际清空 0 格，全部写完成标记并在复开时转到第 7 段。加入 0、1、2、3 件分别有 6、5、4、23 次。受控背包的实际变化优先于成功码。另有 46 次取消对照。98 个临时档案均拒绝发布观察结果，重开保持原状，包含三件均加入却未扣物的 23 次。没有修改正式存档。

[6 段无编号扣物](../../research/recovered/STONEAGE-QUEST-REQUEST-ROSTER-DEBITS-20261226.json)的 30 组均可取消，确认后到达队伍检查，尚未返回，也未进入物品扣除。独立复测另一条 MESSAGE 首窗移除 2593 的记录，不能把两份脚本拼成实机路径。

## 复核与接续

运行 `python -m tools.stoneage_quest_request_accept_coverage --details` 输出逐段清单。三个数字回执由 `tools.stoneage_quest_request_minus_openings`、`tools.stoneage_quest_request_other_debits` 和 `tools.stoneage_quest_request_roster_debits` 核对，可加 `--root` 指向私有目录复算。临时存档测试使用 `python -m tools.stoneage_quest_request_other_debits_lab`。回退可恢复父提交的 R2 活动入口与工作流，移除本次新增工具、测试、回执及本文。

继续 769 个 MESSAGE、5 个 CLEAN 的来源和副作用核验。玩家入口关闭，战斗锁定。
