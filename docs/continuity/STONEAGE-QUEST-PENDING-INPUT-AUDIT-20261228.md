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

## 公开回执的复核结果

[#1455](https://github.com/chinaneedM/stoneage-rebuild/pull/1455) 候选 `03dc8faa8d2d9b042991ae156adee0bd7736b2c8`，9 项检查通过。首次治理检查在 checkout 的 git fetch 超时取消，[同一运行第二次尝试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52249990710/attempts/2)通过。合入 `474d92c1ca6c13a8540827cf8eb72f41f5af672a`，树 `9571f817f9ebdd846a063d9e95f38a73a6096ec5` 与候选树一致，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52250596031)通过。#1456–#1459 已关闭，未单独合入。先前错误版本不再作为待合入依赖。

[非站点核验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52249990931)和[站点核验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52249990680)各自使用同一份 12 文件、425 个位置的观测集。两组共找到 10 条五字段相同的关联，不能计为 10 个不同的输入或来源。非站点 6 条中，1 条来自另一脚本，余下 5 条虽同段但字段 30 不同。站点下标 71、76、81、86 均与第 1 站的同一个对照状态相同，各自的脚本却不同。两组精确输入命中和新增直接回复均为 0。非站点 193 次引用对应 192 个不同来源位置，预期样例独立计数。

### 接续核验：425 个位置之外

[#1460](https://github.com/chinaneedM/stoneage-rebuild/pull/1460) 基于上述合入树，首次候选 `c7d892e2852226c00ad82da93151431682b42ec4` 的 [87 文件清点](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52251113659)和[逐位置归属核验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52251113665)通过。范围固定为 `research/recovered/STONEAGE-QUEST-REQUEST-*.json`。文件名至 Git blob 的映射摘要为 `84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3`。

| 清点口径 | 位置数 | 结论 |
| --- | ---: | --- |
| 全部显式 replies 键 | 1330 | 1174 个非空标准数组、148 个空标准数组、4 个布尔门禁、4 个非标准对象 |
| 已纳入现有观测的标准数组 | 356 | 另有 69 个紧凑矩阵单元，合计 425，不重复扣除矩阵 |
| 观测集以外的标准数组 | 966 | 846 个非空，120 个空 |
| 外部非空中首段、组和消息头匹配者 | 249 | 其中 169 个也匹配站点的首段、组和消息头，二者不能相加 |
| 核对脚本后仍可对应目标的候选 | 0 | 249 个位置的脚本或可归属脚本集合，均与目标脚本不相交 |

归属按文件摘要与 JSON 路径逐项绑定。调用顺序只取对应试验自己的顺序和控制变量。对只知道脚本范围的回执，仅在整个范围与目标脚本无交集时排除。站点文件额外出现的 5 个位置来自独立的尾段选项。4 个布尔值均为 limits 下的 false。4 个非标准对象中，1 个消息没有回复，2 个是任务 4 的数量对照，1 个是另一脚本的随机服务停点。没有使用后态倒推前态，也没有把来源不足的比较转成成功。

```sh
python -m tools.stoneage_quest_station_reply_corpus_audit
python -m tools.stoneage_quest_station_uncurated_reply_candidates
```

位置清单摘要为 `a04a76ca20fbde0afb04122e7ab49f6029daa7b6bed667cf5cf123faa2f8b976`，归属核验摘要为 `bb6b3f5aef25185da81cc016d0f0a36d543b6ac4f7a24a354f4520679ac0dd88`。工具输出摘要，调用各自的 `report()` 可取得逐条路径与核对依据。来源变更时先核验差异，不能仅替换摘要放行。

### 结束条件与重新开启

本次核验覆盖指定文件中的显式 replies 及原站点矩阵，不能排除其他格式、其他版本或未归档试验中存在回复。178 个开窗仍为 93 个返回、12 个服务停点、1 个拒绝、72 个待核。输入数不等于任务数，返回不保证发放成功。已有 87 份文件不因重复检索产生新证据。

下一步优先核对独立于上述显式字段的来源。先对照现有服务试验的逐步扫描记录、事件边界与开窗表，区分已经入账的 12 个服务停点和真正缺失的返回、后态，核实不同服务分支的覆盖缺口。只有新增可追溯的同输入直接记录才能改变开窗状态。未取得时保持待核，转到其他有独立证据的任务分支。继续保护原始资源及玩家存档，不改冻结模块或战斗。
