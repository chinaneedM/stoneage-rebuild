# 2026-12-20｜守卫配置补充了两处跨区线索

从 [#1097](https://github.com/chinaneedM/stoneage-rebuild/pull/1097) 的合入点 `0d5fab9e` 继续。该批 5/5 通过，[区域检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/50618032671/job/156189124966)含 34 项，合入后 R3 50618143642 通过。R1 私人输入按字节复核，事件 40 的[原记录](STONEAGE-MAP-WORLD-EVENT40-ACCESS-20261220.md)保持不变。PET 仍为 `ccbd19b6`，历史 CURRENT 保持原身份。

## 新发现的证据范围

[此前的交通筛查](../../research/recovered/STONEAGE-MAP-WORLD-ALL-SOURCE-TRANSPORT-CI-20261220.json)列出 WarpMan、FMWarpMan、airplane 和 bus 四类。这次另查 NPCEnemy 的目标坐标。把 [CHAR01](../../research/recovered/STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json) 的配置点、模板和 [CHAR09](../../research/recovered/STONEAGE-CHARACTER-NPC-MODULE-09-ORIGINAL-NPCENEMY-ROSTER-BRIDGE-R1.json) 的参数逐条关联，279 条引用、260 份文件，按配置顺序计算的汇总摘要与原记录一致。保留重复引用。基础 826 图与另外 241 个候选楼层分开核对。

| 互斥类别 | 配置引用数 |
| --- | ---: |
| 自定义目录单列 | 1 |
| 其余新格式单列 | 1 |
| 未列为传送动作 | 29 |
| 目标仍在同层 | 229 |
| 基础区内换层 | 17 |
| 基础区到扩展区 | 1 |
| 扩展区到基础区 | 1 |

两处跨区参数均有 `dieact=1` 和 `onebattle=1` 的数值。[既有模型依据](../../research/mechanics/STONEAGE-NPCENEMY-CORE-R1.md)和 [WORLD08](../../research/recovered/STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-08-NPCENEMY-APPEARANCE-OUTCOME-R1.json)中的后代代码将第一项与胜后传送联系起来，第二项涉及已有战斗占用检查。这提供了待验证的解释。早期官方行为、保存版编译选项、是否满足条件、胜后去向和人员范围均未证实。20309 的四个守卫配置均为 `dieact=0`，后代代码中的隐藏及复现分支不能证明原版允许穿过该格。

## 两组静态路线

| 分段 | 核对结果 |
| --- | --- |
| 30605 | 从 30604 普通入口所指的 (7,24) 到守卫 (7,9) 旁的 (6,10) 有 14 步路径。守卫参数另指 30607 的 (7,11)。 |
| 30607 | 从参数坐标出发，1 步到 (6,10)，邻接交互点 (7,9)。从邻格再走 14 步可到 (7,24)，原出口指向 30604 的 (20,53)。该出口仍属候选。 |
| 30689 | 30695 的条件脚本第二段指向 (12,34)。以此为独立起点，核对 32 个原传送格，含起点共触及 26 个落点。经 7 次同层传送，85 步可到守卫 (46,29) 旁的 (45,28)。守卫参数另指 30670 的 (15,9)。 |
| 30670 | 从参数坐标出发，3 步到 (14,6)，邻接 (15,5)。从该邻格再走 23 步可到普通出口 (15,29)，其目标为 30695 的 (41,27)。 |
| 30695 | 从上述普通出口对应的落点出发，11 步到 (31,16)，邻接条件入口 (31,15)。保留脚本分段，不执行条件。 |

30607 的客户端 DAT 与服务器 LS2MAP 两个静态图层逐格一致，使用服务器碰撞和 MAPSET。30689 使用原 DAT 和 ADRN 重算客户端碰撞网格，摘要与先前记录一致。该算法来自后代参照。两图均未挂入正式拓扑。其余三图使用基础配置的有向碰撞。每段排除目标人物格，遇到传送就停止本地扩展，只有明确的同层目标才继续检查。未模拟动态占位。步数仅表示一条已核对的路径。

[派生数据](../../research/recovered/STONEAGE-MAP-WORLD-ENEMY-FRONTIER-20261220.json)可用原 R1 私人运行输入在仓库根目录复核。公开检查没有私有数据。

```sh
python3 -m tools.stoneage_map_world_enemy_frontier --inputs-zip "$RUNTIME_INPUTS" --verify
```

**接续**　先核对 30605、30689 两个配置点在现有地图初始占位清单中的缺失原因，并与 30691–30694 同组配置逐行比对。保留自定义目录和新格式的独立边界。行动仍限地图，未开启任务、战斗、角色创建或实际传送。普通实走仍为 193/223，新增活动边为零。
