# 任务剧情 · 59 份脚本的 81 个接取段逐段验收

接续[28 对同号窗口](STONEAGE-QUEST-REQUEST-PAIR-COVERAGE-20261226.md)。[#1365](https://github.com/chinaneedM/stoneage-rebuild/pull/1365) 合入 `a179dbf4251b8d8bb6c7e3e2612d9859aa5d81ca`，树 `c96f2fbe03452c34983cf6f84778d67a6a34d31c`，[主线复核](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51817801468) 通过。仅使用本批固定的 PC 载体和用户提供的资料。冻结模块、CURRENT 和依赖锁保持不变。

## 具体验收到了哪一步

**按脚本路径和段序号，81 个 REQUEST 段均有实际选中记录。** 一个编号可能有多个接取段。58 个带编号段只涉及 52 个编号，23 个负号段另列。每段至少验到一次选中，仍有未执行的条件组合、服务和交付。走路、接取、交付和写档分别记证。

| 分组 | 编号数 | 接取段数 | 在受控输入下观察到的结果 |
| --- | ---: | ---: | --- |
| 同号单一接取与交付 | 28 | 28 | 27 段写入进行位，38 号窗口出现冲突。16 对有同序完成证据，4 对依赖另给材料，6 对在提示处拒绝，1 对服务未返，1 对冲突 |
| 存在多段接取或交付 | 13 | 19 | 19 段写入对应进行位。涉及 2、4、6、7、10、11、17、20、21、27、28、31、46 |
| 没有同号 ACCEPT | 11 | 11 | 11 段写入对应进行位。另查跨编号写入 |
| 明写 -1 | 不计 | 23 | 18 段发物，5 段当前输入无变化。未保存负号标记 |

[汇总器](../../tools/stoneage_quest_request_section_coverage.py) 将每条观测绑定到段摘要和回执 blob，拒绝同名替换、重复、缺失、改号和调换结果。排序后行摘要为 `163faa8b160614bbaa2c46c834d719cc16fe942680023f61144821766b01d627`。65 号第 7 段（从 0 计）缺标准结束标记，保留原索引异常。没有补写结束符。

## 多段与跨编号

- [2、6、17 号](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json)核对 4 个接取段、10 个交付段、48 组对照。字段 30 的 0 至 15 分别在两处打开。先办 6 再按字段值 2 办 2 时，三份 2414 被一起取走。换方向结果不同。17 号的三项奖励分别用预置材料验证。
- [20、21、27、46 号](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)中，20 完成后接 21，遇随机服务停下。另给完成 22 的输入不能接回前档。27 号同时带 2534、2536 时只取走后者。65 级且完成 4，再分别预置完成 39、40 或 42，均可接 46。第二条件组容许没有 2767、2768 时得到 2769。暂不放行该交换及下游奖励。
- [28、31 号](../../research/recovered/STONEAGE-QUEST-REQUEST-STATIONS-20261226.json)核对 30 个站点和 85 段。23 处各三种材料分支中有 68 次发物，第 21 站序号 2 缺可核数值，停在询问并拒绝。31 级空包连续观察八个窗口，五件材料仍在包中时可得到 2517、完成 28 并接 31。临时存档只保留前六步。31 号的五处宠物提示均拒绝。
- [无同号交付](../../research/recovered/STONEAGE-QUEST-REQUEST-UNPAIRED-20261226.json)核对 11 个接取段和 11 个异号写入候选。**29、30、37、54、69 的进行和完成标记重叠**。其中 37 沿用上次 38 号窗口的同一次冲突。另六个交付提示在确认前拒绝，54 的两个分支分开测试。索引内未找到 173 的完成写入。
- [负号段](../../research/recovered/STONEAGE-QUEST-REQUEST-UNNUMBERED-20261226.json)逐一取第一组条件构造输入。18 次发物中有 7 次声明扣物，2 次确实清除对应槽位，另 5 次材料仍在。未推定 -1 的原生业务含义。

## 存档边界

[无同号交付存档](../../tools/stoneage_quest_request_unpaired_lab.py)新增 14 份独立临时档，11 次接取写入，4 次重叠和 6 次拒绝均保持原档。37 号沿用旧档验证，不重复计数。30 后接 54 与单独起步的 54 各自保留输入。

[其余选定窗口](../../tools/stoneage_quest_request_section_saves.py)另用 39 份临时档，58 次逐步重开。31 次允许写入。27 次不写入，含 7 次材料保留、6 次状态未变、1 次服务未返、9 次发物不完整、3 次交换输入未证、1 次共同材料扣除存疑。具体保护结果如下。

| 观测风险 | 重开后保留 |
| --- | --- |
| 28 号满包或发放失败仍写完成 | 仍在进行，保留全部原槽位 |
| 46 号交换失败或最终奖励未入包 | 分别保留 2767 与 2768，或保留 2769，字段 17 仍为 20 |
| 6 与 2 共用 2414 | 两项仍在进行，三份物品原位保留 |
| 21 号随机服务没有结果 | 完成 20、进行 21 |

两组共 42 次允许写入的变化逐一注入原子替换失败，再读原档并重试。拒绝分支检查没有调用存盘。这里只验证本项目本地存档的保护效果，未证明原生程序会回滚。所有档案均为隔离测试档，不接玩家目录或正式运行入口。

## 复核、接续与回退

公开环境执行下列命令。持有同一私人输入和离线依赖时，前五个命令可再加 `--root "$PRIVATE_ROOT"`，输出与对应回执按字节比较。测试和命令均纳入现有任务工作流。

```sh
python -m tools.stoneage_quest_request_branching
python -m tools.stoneage_quest_request_divergent
python -m tools.stoneage_quest_request_stations
python -m tools.stoneage_quest_request_unpaired
python -m tools.stoneage_quest_request_unnumbered
python -m tools.stoneage_quest_request_unpaired_lab
python -m tools.stoneage_quest_request_section_coverage
python -m tools.stoneage_quest_request_section_saves
```

接续优先对照实际扣物及完成标记的独立证据，再处理材料取得、跨区通行、服务返回。保留 4 号满包、守点及缺失材料等既有阻碍。未证前维持隔离，勿把另给条件串成玩家流程。任务模块尚未冻结，战斗仍锁定。回退按页首主线恢复工作流、R2 活动入口、共用临时档工具并移除本批新增文件，不迁移玩家数据。
