# 收集任务窗口、同档再接与全游戏进度

2026 年 12 月 26 日核对。主仓基线 [502e7313](https://github.com/chinaneedM/stoneage-rebuild/commit/502e7313ce0164202d01e6669c70e70b573b5351)，树 `b430f2431167c434c0ec7365489166b9a69a33b3`。[上一阶段](STONEAGE-QUEST-REQUEST-COLLECTION-RETRY-20261226.md)的 [1618 项测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51934102712)和[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51934958352)已通过。

## 距离完整单机体验还有哪些工作

按[七个交付方向](../RESTORATION-MODULE-FIRST-20261102.md)与[当前模块授权](../../research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json)盘点。四个方向已有阶段成果，待最终验收。任务剧情在做，后面还有玩法与界面声效、全游戏整合两项整体验收。各项规模、依赖、适用版本不同。缺少能够代表完整历史游戏的内容清单及工作量分母，[整款完成率仍未知](../STAGE-A-EVIDENCE-LIMITED-ACCEPTANCE-R1.md)。本表只列经典 PC 项目，后期混合 2.5 样本不能代替大陆 1.82 同版实证。

| 方向 | 已具备的证据 | 距离终验的主要缺口 |
|---|---|---|
| [地图](STONEAGE-MAP-WORLD-1067-JOINT-ACCEPTANCE-20261222.md) | 本批 1067 张地图通过资源与抽样画面检查，2161 帧，2814 条配置传送 | 从合法出生位置连续通行、限时入口和版本差异。147 号两种布局保留待定 |
| [人物与 NPC](../../research/recovered/STONEAGE-CHARACTER-NPC-STAGE-FREEZE-RECEIPT-20261225.json) | 4318 个参考实体、2031 个参考外观，Windows 联测 1313 个功能窗口和四个出生点步行存读档 | 逐路线可达性、实时在场与行为。实体、外观、窗口分别计数 |
| [宠物](https://github.com/chinaneedM/stoneage-pet/blob/ccbd19b689853c7dbc06610f518d127c1ce936cc/docs/continuity/PET-DISPLAY-SOURCE-AUDIT-R1.md) | 1353 组外观资源中 1342 组通过严格预览，另 7 组受限、4 组不完整。已有[独立试养](https://github.com/chinaneedM/stoneage-pet/blob/ccbd19b689853c7dbc06610f518d127c1ce936cc/docs/continuity/PET-DESKTOP-PRACTICE-R1.md) | 同版物种及数值对应，正式捕获、培养、技能与参战。外观数不代表物种数 |
| [物品、装备与商店](STONEAGE-MAP-WORLD-EXPANSION-REACTIVATION-20261217.md) | 武器参考位存读通过。[普通购买 148 处、出售 142 处](STONEAGE-CHARACTER-NPC-R7-UNIFIED-OWNER-UPGRADE-20261222.md) | 穿戴资格、属性重算、消耗与经济系统联动 |
| [任务剧情](STONEAGE-QUEST-STORY-ACTIVATION-20261225.md) | 295 份脚本、1349 个事件段。已取得 2378/2762 组条件选中证据，约 86.1% | 玩家实际取得物品、任务交付及跨系统结算。条件选中不能证明通关 |
| [玩法与界面声效](../RESTORATION-ROADMAP-R2.md) | 有单项参考模型及局部交互验证 | 战斗仍锁定。捕捉、成长、技能、结算及界面声效还须在同一流程复验 |
| [历史整合与观察](../PROJECT-WORK-PACKAGE-EXECUTION-R1.md) | 有统一桌面框架、局部 Windows 运行与临时档验证 | 同一版本、同一角色从出生到成长、存档、重开连续可玩，最后做用户实机验收 |

最能反映玩家体验的是[四村新人委托](STONEAGE-QUEST-COURIER-WORK-PACKAGE-20261225.md)。[联合记录](../../research/recovered/STONEAGE-QUEST-COURIER-GRANT-JOINT-CI-20261225.json)里指定站位和物品的 12 组接取交付通过，做过 24 次存读。四个真实出生条件下的样本均缺可用普通路线，钱包超出本地上限，完整步行与交付为 0/4。限时入口仍要核对，经验没有发放。这个指标只覆盖该例。可玩性的重要验收目标是同一存档从出生走到 NPC、接取、获得所需物品、交付领奖，重开后进度正确且不能重复领奖。

任务中还缺 384 组条件证据，其中 338 改选其他段，23 被遮蔽，8 在服务调用处停止，15 依赖未明的 DR。另有 5 段原件异常。52 个正编号的接取索引含 28 个同号一对一、13 个多段、11 个无同号交付，另列 23 个负编号段。无法直接把 384 组或 52 个编号折合成剩余任务数。

## 13、45 号交付窗口

在上一批满包输入中各取一份固定排列。先打开交付页，再在第一个或第二个回复前换包。逐格保留空位，覆盖每种物品是否在场的组合、逐件移位或重复、改变占位物与清空。原件内的单次回调和临时档保护分别检查。

| [原件对照](../../tools/stoneage_quest_request_collection_drift.py) | 13 号 | 45 号 |
|---|---:|---:|
| 输入数 | 54 | 90 |
| 转为发放接取物品 | 14 | 64 |
| 其中原有一份又发一份 | 14 | 30 |
| 未发物 | 16 | 0 |
| 返回交付奖励 | 24 | 0 |
| 调用位置服务后无已知返回 | 0 | 26 |

第 13 号在保留 2431、材料不足时，有时仍会向空格放入 2431。第 45 号材料不全时可转到发 2764 的路径。以上为受控输入，不能推断原客户端允许玩家在窗口间任意换包。

[两页确认](../../tools/stoneage_quest_request_collection_confirmation.py)在每次回复前核对临时档、当前角色、站点、窗口身份与按钮。140 次实际变化均拒绝，4 次不变对照中 13 号两次完整提交，45 号两次停在服务前段。原 225 种排布下重放 1350 次回复，提交 120 次，拒绝 240 次缺奖和 315 次服务无返回。保留临时档的单写者前提。

## 接取、放弃、再接及提示页

[换包实验](../../tools/stoneage_quest_request_collection_offer_drift.py)共 126 条。再接先执行接取和放弃，保留字段 17 的变化与旧物品。每个回复位置都有一份不变样本和八种替换。原件中接取或再接有 34 次发物、12 次满包、8 次转入 45 的位置服务前段。放弃有 10 次清除标记、8 次保留。另 54 次在提交后才换包，旧发物记录与最终背包须分开看。

[窗口保护](../../tools/stoneage_quest_request_collection_offer_guard.py)接受 14 次未变对照，64 次提交前换包拒绝，48 次提交后换包拒绝旧回执并保持已保存结果。按钮 4 处理提交，按钮 1 在此只作回执。交付窗口的提交时点不同。

[连续存读](../../tools/stoneage_quest_request_collection_session.py)把既有 62 个起点各放在一个临时档，同一档内连续推进。362 次接触、695 次回复，150 次写入和 212 次不变。原本满包的 2 个起点未接取，30 个只有一格的起点放弃后仍持有原物，另 30 个两格起点可再次接取。再接后的两份物品分别保留原格和发放步骤。中断后按磁盘内容恢复，旧页失效。没有接入缺失材料或把独立预置的交付拼在这条路径上。

## 复核与接续

```sh
python -m tools.stoneage_quest_request_ticket_groups --gaps
python -m tools.stoneage_quest_request_status
python -m tools.stoneage_quest_request_collection_drift
python -m tools.stoneage_quest_request_collection_offer_drift
python -m tools.stoneage_quest_request_collection_confirmation
python -m tools.stoneage_quest_request_collection_offer_guard
python -m tools.stoneage_quest_request_collection_session
python -m unittest discover -s tests -p 'test_stoneage_quest_request_collection*.py'
```

两条 drift 命令可用 `--details` 输出数值序列，另加 `--root` 可从匹配的私有原件复核。交付与接取两组序列的 SHA256 分别为 `d917e34e59e73d14f73f7ec5bbdff3b4b65a73ac5f4ad2194a9304b2b651c9ab`、`8432750bcf4ece12a58e4f8c67e61d75137433dc25f2641e398c67bc62fb69b5`。背包按测试替身的首空格策略处理。未改动正式入口、冻结模块或玩家存档，未证明原生保护、战斗掉落或服务返回。

接续核对 13 号缺少接取物时，开窗即补发的容量、失败、已写后提示中断以及重新接触。45 号位置服务继续保留未返回边界。回退可单独撤销本次合入。
