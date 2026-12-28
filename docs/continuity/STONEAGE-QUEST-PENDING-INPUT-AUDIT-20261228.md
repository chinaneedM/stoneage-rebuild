# 任务剧情｜68 个待核开窗的来源与回复核验

2026-12-28。起点为主线 `60361797132329376801e0cb5c08fdcc225fbdd7`，树 `8801ec30fe8c7cb19db54b08bc65bd8bdc5d8c71`。沿用[非站点覆盖清点](STONEAGE-QUEST-NONSTATION-OPENING-COVERAGE-20261227.md)。72 个待核输入中，下标 11、32、53、54 另见[四个终态审计](STONEAGE-QUEST-TERMINAL-SOURCE-BRANCH-AUDIT-20261227.md)。下标从零开始。

## 私有来源的只读复核

| 对象 | 输入 | 脚本 | 脚本与段序组合 | 静态条件组通过 | 创建引用次数 | 独立创建块 | 地图层 | 双物品表均收录的不同编号 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 非站点 | 23 | 20 | 22 | 23 | 25 | 21 | 20 | 41 |
| 站点 | 45 | 23 | 23 | 45 | 45 | 23 | 5 | 10 |

私有派生包为 PC 社区混合 2.5 资料，SHA-256 为 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`。995176 字节、2205 个成员、解压合计 1930332 字节，逐成员 CRC 通过。原始 RAR 未重读，来源不能上升为官方零售版或历史部署。未上传私人包、姓名、对白、图片或玩家存档。

每个目标复核脚本长度、文件摘要、TYPE 段序、EventNo、行号、整段规范化摘要、条件摘要、选定组及目录中的操作次数和物品集合。保留原行空格，按 LF 拼接 EventNo 至 EventEnd 并补末尾 LF。中间没有事件号的 MESSAGE 仍占段序。核对 CREATE 的文件、偏移、块摘要、六项字段及唯一模板的文件、块、标识与函数集。创建块来自非站点 12 份文件、站点 1 份文件。所有目标坐标落在客户端网格内，DAT 与网格尺寸一致。结果只说明档案内部相符，不证明碰撞、可达、交互、扣物、奖励或原生服务返回。

- 非站点下标 39、40 指向同段不同选择组，40 取第 2 组。47 的字段 30 是 2，不能把字段缺失当作空值。59、60 各有两个创建引用。
- 5 个非站点输入和 45 个站点输入存在显式数量。数量和编号分别记录，按原顺序保留操作，按不同编号核对索引。下标 52 的完成标志为两个操作数 10、12，旧目录的单值投影为空。38、41、55、58 另见未被目录统计的 Charm 行。
- 站点下标 175、176 对应同一段的两种格位顺序。第 23 站第 19 行实际键名为 `elItem`，不归入 `DelItem`，不以此推定原生行为。45 项站点输入的九字段投影 SHA-256 为 `77a4db344ac85b1fa23098729d66eb84f9ad7c73ff3172380e8b6d87088bbef0`，公开测试从完整开窗表重新计算。
- 下标 12 的 31805.MAP 以客户端组 0 为准，另存组 1 的不同摘要。1300 和 3400 的 DAT 首次读错，保留该记录，并逐项核对[独立恢复记录](../../research/recovered/STONEAGE-STAGE-A-INDEPENDENT-RAR-MAP-PIXEL-RECOVERY-R1.json)的载体、文件大小和错误信息。此处不改地图和 NPC 模块。

## 回复证据与边界

[23 项固定目标](../../research/recovered/STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json)逐位置对照现有 147 条比较、41 条预期、5 条其他选段。两组分别检索同一批有来源位置的观测，先比物理格位、进行位、完成位、等级和字段 17，再核对脚本、段序、选择组、段摘要、消息头及字段 30。只对来源可核的观测检查完整返回，服务停点、故障对照、预期和跨脚本同状态均不能算目标的直接返回。独立试验不能接成连续存档。

复用 #1455 的目录和目标数据，修正并合并 #1456–#1459 的候选逻辑。旧检查 52131875560 的语法错误、52132284015 的依赖缺失、52132521479 的消息头缺失、52134320831 与 52134577064 的互缺解析器、52134577059 的旧入口超限均保留原失败记录。沿用主线精简入口，不改启动阈值。

## 复算

公开仓库可运行以下命令。私有验证另需上列摘要的本地文件，缺少时不能用单元测试代替实物复核。

```sh
python -m tools.stoneage_quest_nonstation_source_branch_inventory
python -m tools.stoneage_quest_nonstation_exact_reply_matches
python -m tools.stoneage_quest_station_exact_reply_matches
python -m tools.stoneage_quest_nonstation_raw_source_replay --npc-archive "$STONEAGE_NPC_PRIVATE_ZIP"
python -m tools.stoneage_quest_station_raw_source_replay --npc-archive "$STONEAGE_NPC_PRIVATE_ZIP"
```

私有派生结果 SHA-256 分别为非站点 `2ae60f729e9d34618e6bb6582093a3e2d21b460326f6be4bc06bfb89ea713789` 和站点 `fe82a3796eb6bec2c26bf8abac8487b5668f6d3b7683e0227b1abd4d33fb719a`。公开 CI 只读既有索引、派生回执和合成用例。两种验收分开记录。
