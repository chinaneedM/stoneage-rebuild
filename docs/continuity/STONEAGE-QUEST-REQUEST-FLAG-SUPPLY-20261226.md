# 任务剧情 · 71 分段交付、材料线索与旧窗口拦截

接续[随机发物中断恢复](STONEAGE-QUEST-REQUEST-RANDOM-RECOVERY-20261226.md)。[#1396](https://github.com/chinaneedM/stoneage-rebuild/pull/1396) 合入 `c6678363282e299dc9c36decc6c9300e9993e1c4`，树 `ca6533752c98101e4230c5a4a175044aee1030a4`，[任务验收](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51928356651) 1501 项通过，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51929372475) 通过。冻结模块、CURRENT 和依赖锁不动。

## 两次交付分开验证

[旧观察](STONEAGE-QUEST-REQUEST-FLAG-71-20261226.md)开局带齐八件。本次在同一批 PC 原件上额外设置两个互相独立的输入。只执行已有隔离交谈回调，物品工厂、背包和标记均为受控输入。每个输入均观察确认、取消、创建失败、放入失败及随后两次复访。

| 输入 | 实际清空的物理格，按发生顺序 | 正常结果 | 创建或放入失败后的观察 |
|---|---|---|---|
| 只带 19633 至 19636 | 5、6、7、8 | 第 5 格得到 19645 | 四件已扣，19645 未入包 |
| 第 5 格 19645，随后四格 19637 至 19640 | 6、7、8、9、5 | 第 5 格得到 1292，写完成 122、123 | 五件已扣，1292 未入包，122、123 仍被写入 |

[分段回执](../../tools/stoneage_quest_request_flag_split.py)保留原始观察和顺序。四次失败全部拒写，重读仍为原始持物和标记，完整重试各提交一次。第一次的成功档缺第二批四件，不能直接拼成第二次输入。旧的连续观察仍独立保留，第二步扣格为 9、10、11、12、5。已有[临时存档回归](../../tools/stoneage_quest_request_handoff_recovery.py)扩到 44 组、174 次接触、371 页、157 次提交、17 次无变动接触和 104 次失败拒写。

## 背包与前置对照

- [持物记录](../../research/recovered/STONEAGE-QUEST-REQUEST-FLAG-MASKS-20261226.json)逐一实测 `king/event69_11`，固定 4、69、70 已完成且 71 进行。九种物品各取零或一件，按编号升序放入。512 个输入中 480 个保持原状，16 个得到 19645，16 个得到 1292 并写完成 122、123。后一类若带多余的第一批材料，它们也被扣除，实际清 5 至 9 格。11 条代表记录能逐字节还原全部观察。全批清 176 格，插入 32 次。未覆盖任意排列和数量。
- [前置对照](../../tools/stoneage_quest_request_flag_prerequisites.py)交叉两份脚本、五种背包、三个完成标记的八种组合及 71 的未设置、进行、完成三态。240 例中仅上述完整标记下的 10 例选中，2 例改变状态，其余 230 例停在 `_rand`，不推断返回。已完成 71 不能替代进行 71。该结论只适用这批输入。
- [换包测试](../../tools/stoneage_quest_request_flag_drift.py)在两次交付的六个回复位置分别替换背包。62 例中 32 例没有发物请求，24 例仍请求原物品，6 例改为另一笔交付，其中包含最终确认前替换。反序会改变物理扣格顺序，多一份同编号物品也可能被扣。
- [窗口保护](../../tools/stoneage_quest_request_flag_confirmation.py)在临时档中要求同一角色实例、同一存档、同一脚本段、同一未消费窗口、正确的回复和与开窗时完全相同的状态。56 次换包在创建草稿前被拒绝，6 次不变对照正常提交。另验两段独立输入和预置八件的连续输入共四处确认。取消、重读、重复回复、异角色与同内容异存档均不能借用旧窗口。此保护限于测试层，不能据此声称原生程序会拒绝或回滚。

## 八件材料的表格引用

[物品及编组](../../tools/stoneage_quest_request_flag_materials.py)和[出现场景](../../tools/stoneage_quest_request_flag_encounters.py)按配置、原件摘要、列位和实际物理行交叉核对。场景表共 660 行，每行 33 列。仅把第 11 至 20 列当作组引用，排除 8 个同值坐标或场景编号。下表内每格从左至右为组、变体、物品。列号从 1 起计。

| 场景 | 场景表行 | 19645 在组表第 4 列 | 19645 在组表第 3 列 |
|---|---:|---|---|
| 30611 | 640 | 838 → 1669 → 19633 | 842 → 1673 → 19637 |
| 30612 | 641 | 839 → 1670 → 19634 | 843 → 1674 → 19638 |
| 30613 | 642 | 840 → 1671 → 19635 | 844 → 1675 → 19639 |
| 30614 | 643 | 841 → 1672 → 19636 | 845 → 1676 → 19640 |

两套表都能连到模板 833 至 840。配置表 enemy.txt 的首个物品配对值为 100，另一份 enemy2.txt 为 10。配置表后四行还各有第二件物品引用，另一份该列为空。不得换算成掉率，未验证实际选择、战斗、掉落、取得或行走。50 段随机发物原始参数没有这些材料、19645 或 1292 的数值引用。旧记录中未解析处是空位，空位处理仍待证。

[入口核查](../../tools/stoneage_quest_request_flag_gate.py)覆盖固定的 2205 份 NPC 文件。组号同值的 138 个数字均落在其它字段，变体号无直接命中。71 作为独立数字出现在 56 份文件的 116 行共 167 次。目录无编号 71 的接取段，唯一完成声明在下标 818。额外 10 行 FREE 条件中，`king/event69_13.arg` 的两行读取进行 71 并对 1292 作相反的 EQUIT 条件，紧随其后的目标场景分别为 30691 和 30619。背包内有 1292 不能证明装备条件成立，不能据此宣称传送或任务完成。

## 复核与下一步

```sh
python -m unittest discover -s tests -p 'test_stoneage_quest_request_flag_*.py'
python -m unittest tests.test_stoneage_quest_request_handoff_recovery
python -m tools.stoneage_quest_request_flag_encounters
python -m tools.stoneage_quest_request_flag_masks
python -m tools.stoneage_quest_request_flag_prerequisites
python -m tools.stoneage_quest_request_flag_drift
python -m tools.stoneage_quest_request_flag_confirmation
```

持有同一份私有原件时，材料、入口、场景、持物、前置、分段、换包工具可加 `--root` 指向含 data 的私有目录。持物工具输出应与数值记录逐字节一致。所有新脚本、测试和前置表摘要均纳入任务工作流。回退时独立撤销本次合入，保留前一版 42 组临时档回归。

固定覆盖仍为 2378 / 2762 组。这两份脚本原已覆盖，未增加组数。71 启动、实际材料获取、装备判断与随机服务返回留在各自证据边界。下一步核对其余交付中可变背包与窗口绑定，优先检查会同时扣物和写标记的地方，不解除冻结或启用正式入口。
