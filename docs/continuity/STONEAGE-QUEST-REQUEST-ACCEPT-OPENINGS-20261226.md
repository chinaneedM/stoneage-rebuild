# 任务剧情 · 同号交付段的开窗与选择顺序

接续[494 个交付段目录](STONEAGE-QUEST-REQUEST-ACCEPT-INDEX-20261226.md)。[#1369](https://github.com/chinaneedM/stoneage-rebuild/pull/1369) 合入 `cd08e0a8699fe571bb26f0a042a9f22dcccdf907`，树 `11346b16d0b3a4e8fbcd3403519c344f4c53ccd9`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51822400394) 通过。依赖锁、CURRENT、PET 及其他冻结模块保持不变。

## 能打开哪些窗口

**41 个接取编号对应的 134 个交付段均有选中记录。158 组条件中直接选中 135 组。** 余下 23 组在当前测试中受选择顺序影响。按脚本路径、段号和条件组号对照来源，不以条件相同代替窗口一致。这里仅核对开窗，不累计完成任务数。

| 来源 | 交付段 | 条件组 | 直接选中组 | 边界 |
| --- | ---: | ---: | ---: | --- |
| 28 号材料站及终点 | 70 | 93 | 70 | 23 处各 3 段，另有 1 个终点 |
| 15、16、35 的队伍条件 | 3 | 3 | 3 | 复用只读队伍输入及拒绝回执 |
| 其余同号交付 | 61 | 62 | 62 | 46 号一段含两组，分别核验 |
| 合计 | 134 | 158 | 135 | 23 组未直接选中 |

[开窗回执](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json)中新增 178 次独立输入，包括 62 次普通开窗、115 次材料站组合、1 次材料终点。全部只开第一页，保留检查顺序和组号，观察到的物品、活动位、完成位和受控字段均未改变。另从[15、16 号回执](../../research/recovered/STONEAGE-QUEST-REQUEST-ROSTER-20261226.json)和[35 号回执](../../research/recovered/STONEAGE-QUEST-REQUEST-UNCERTAIN-20261226.json)分别核对两套队伍顺序或位置，未转移宠物。

## 28 号为什么少了 23 组

[此前的材料观察](../../research/recovered/STONEAGE-QUEST-REQUEST-STATIONS-20261226.json)在每个站点记录三段各一次，另有终点交付。此次在 23 站分别从空包、仅持第一件、仅持第二件、两件正序和倒序打开，共 115 次。对照第 2 段的两个缺件条件，保留第 5 站条件顺序相反的原始差异。

| 第 2 段的条件 | 观测次数 | 实际选择 |
| --- | ---: | --- |
| 仅第一组满足 | 23 | 前面的持有段先选中 |
| 仅第二组满足 | 23 | 前面的持有段先选中 |
| 两组都满足 | 23 | 第 2 段第一组 |
| 两组都不满足 | 46 | 第 0 段 |

两组都满足时才到达第 2 段，均取第一组。23 个第二组继续单列，未推定它们在所有版本、状态下都不能到达。第 21 站缺数值的发放、终点材料未清除及满包失败仍保留原结论。

## 当前运行边界

- [接取条件](STONEAGE-QUEST-REQUEST-CONDITIONS-20261226.md)已核 81 段和 92 组，交付开窗另算。原有 28 对单一接交窗口中，16 对有同序完成证据，见[配对记录](STONEAGE-QUEST-REQUEST-PAIR-COVERAGE-20261226.md)。
- [消息段](STONEAGE-QUEST-REQUEST-MESSAGE-DEBITS-20261226.md)中的 2593、2603 仍有开窗扣物风险。29、30、37、54、69 有活动和完成位重叠，未写入测试终态。没有改写原件、放开正式存档、启动战斗或验收用户 Windows 实机。
- 后续按目录分别核对 7 个其他编号的 10 段与 350 个负号段。沿用 51 个既有物品交换候选证据。DR、TIME、条件粘连、缺扣物编号和缺外部服务仍需独立依据。

## 复核与回退

```sh
python -m unittest tests.test_stoneage_quest_request_accept_openings
python -m tools.stoneage_quest_request_accept_openings
```

有同一用户 PC 样本及离线依赖时，第二个命令可追加 `--root "$PRIVATE_ROOT"`，应与数字回执逐字节一致。回退按页首主线恢复活动入口和工作流，移除新增的工具、回执、测试和本页，无需迁移玩家数据。
