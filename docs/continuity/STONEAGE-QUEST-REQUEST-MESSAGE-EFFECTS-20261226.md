# 任务剧情 · 对话开窗写入与清理请求

接续[交付段选择与扣物](STONEAGE-QUEST-REQUEST-ACCEPT-COVERAGE-20261226.md)。[#1373](https://github.com/chinaneedM/stoneage-rebuild/pull/1373) 合入 `336f91f3f5cdabcbe3d09f28cc27d57fee55e503`，树 `cafb0e904e03f2618db51bc02d6024e55919af6e`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51896789553) 通过。CURRENT、锁文件、PET 及冻结模块不变。

## 对话段来源

[769 个 MESSAGE 段](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-INDEX-20261226.json)来自 248 份脚本。764 段可拆为 1979 个候选组，另有 4 段原件异常和 1 个时间条件。按互斥来源归类，其中 649 段为负号且未列物品操作，34 段只有正编号而无物品操作，1 段缺编号，28 段只列物品发放。另 57 段涉及扣物，沿用[95 个早期开窗对照](STONEAGE-QUEST-REQUEST-MESSAGE-DEBITS-20261226.md)，含 3 段只扣物、50 段扣物并发物和 4 段涉及外部服务。正编号共 43 段，已计入各类。

## 首次调用的实际变化

[任务标记核对](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)覆盖 35 段、107 个输入。基础输入选中 31 段，另 3 段通过单独改变物品或 22 号完成标记选中。34 个正号段中有 6 段选中却无窗口。7 号在持有 2414 且尚未进行或完成时，无窗口即写进行位。已进行时重复写，缺物或已完成时止于随机调用。没有替缺编号段填值，该段在基础输入中未进入检查。

107 次中有 1 次新增进行位，34 次重复写原位，6 次转入其他发物段并实际增加物品，25 次其他分流，41 次停在随机调用。7 次实际变化全部拒绝写入临时档，所有档案都已重开复核。

[只列发物的 28 段](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json)共 31 组。最少输入下选中 29 组，另 2 组先持有前项后才选中目标。按目标计算，29 组首次调用就加入物品，另 2 组只开窗。poru/boy04 需要两格，单空位时未发，双空位加入两件。满包对照没有新增物品。100 个临时档案中，60 个单纯发物、2 个同时新增 47 号进行标记，另 38 个无变化。所有档案重开前后字节一致。独立输入和对照次数不能充当自然游玩次数。

## 清理请求

[5 个 CLEAN 段](../../research/recovered/STONEAGE-QUEST-REQUEST-CLEANUP-20261226.json)共 7 组。14 个起点分别测试拒绝和确认。后者在调用清理函数时停止，未向未核验字段供值，不能据入参推定标记已经清除。另 7 次撤去完成标记、5 次改变背包后均转入提示。78 次回调未观察到此前的物品或任务位变化。

## 复核与接续

使用 `python -m tools.stoneage_quest_request_message_index`、`tools.stoneage_quest_request_message_flags`、`tools.stoneage_quest_request_message_credits` 及 `tools.stoneage_quest_request_cleanup`，各模块均可加 `--root` 进行私有核验。保存实验使用 `message_flags_lab` 和 `message_credits_lab` 两个同前缀模块，公开任务工作流已包含。回退可恢复父提交的 R2 活动入口与任务工作流，移除本次新增工具、测试、数字回执及本文。

接续 649 个无物品操作的负号对话段，核对长组、特殊条件、实际分流与外部停点，再按原始段号汇总四类事件。正式入口关闭，战斗锁定。
