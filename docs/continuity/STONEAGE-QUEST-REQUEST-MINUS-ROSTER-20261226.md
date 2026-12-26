# 任务剧情 · 负号交付中的队伍条件和未拆分条件

接续[异号交付与旧交换对照](STONEAGE-QUEST-REQUEST-OTHER-ACCEPT-20261226.md)。[#1371](https://github.com/chinaneedM/stoneage-rebuild/pull/1371) 合入 `6aa30b9ab56fc5181f519dd718d7f1b139757110`，树 `41d449581e002a72e71bb342bb411632b87e9928`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51895521288) 通过。CURRENT、锁文件、PET 及冻结模块不变。

## 队伍条件

[只读对照](../../research/recovered/STONEAGE-QUEST-REQUEST-MINUS-ROSTER-20261226.json)覆盖 10 份脚本的 48 段 75 组。46 段共 73 组选中目标，其中 72 个交互窗口、1 个提示。另 2 组输入到达姓名读取，停止在首段检查中。没有返回条件结果、选中段或窗口，不能据此声称第二段已被检查。没有回复、移交队员、领奖或写盘。

每个输入另做一次独立对照，去掉末位队员，52 次转到其他段，23 次未匹配。分流里有 30 次仍显示相同类型的窗口。按实际扫描和条件返回判断，禁止按窗口头推断段号。M_3000 有一处额外的物理分块，已按顺序、类型及条件摘要核对。本组目录第 3、4 段对应物理第 4、5 段，后续第 5 至 10 段也要沿用偏移。段号从 0 起，组号从 1 起。

## 未拆分的 15 段

[保留清单](../../research/recovered/STONEAGE-QUEST-REQUEST-MINUS-EXCEPTIONS-20261226.json)覆盖 7 份参数。9 个 TIME 目标共 45 次扫描，前置 36 次均未命中，9 次均在实际时间转换调用前停止。没有补入时间值。5 个 DR 沿用旧交换的开窗记录和受控付费测试，保留条件含义。另 1 段原件异常，保持原样。这里没有新增回放资格。

## 复核与接续

运行 `python -m tools.stoneage_quest_request_minus_roster` 和 `python -m tools.stoneage_quest_request_minus_exceptions --details`，均可加 `--root` 指向私有核验目录复算。公开任务工作流只读取固定回执与目录。回退可恢复父提交的 R2 活动入口及任务工作流，并移除本次新增工具、测试、数字回执与本文。

接续 287 个可拆分且不涉及队伍的负号段。核对 53 号材料差异和另外 6 个声明扣物无编号的段，未证实的扣物与发放不得写入玩家存档。正式入口关闭，战斗锁定。
