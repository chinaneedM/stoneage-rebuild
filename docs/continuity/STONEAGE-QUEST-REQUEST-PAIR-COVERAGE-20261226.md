# 任务剧情 · 28 对交接窗口分类与剩余分组（2026-12-26）

接续[19 对唯一固定点](STONEAGE-QUEST-REQUEST-FIXED-COVERAGE-20261226.md)。[#1364](https://github.com/chinaneedM/stoneage-rebuild/pull/1364) 合入 `f4fd1cee35f8c75f724e062defacbd68319f04a4`，树 `9ea013d230694ebb66ed18d47a62217eba02551d`，[主线复核](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51816838841) 通过。PET、其他冻结模块、CURRENT 和依赖锁未动。

**28 对同号单一接交段全部查到数值证据，其中 16 对在同一组受控窗口中从接取走到完成。** 分类只覆盖本载体 81 个 REQUEST 段中的一部分。58 个带编号段涉及 52 个不同编号，按 28 个单一配对、13 个多段和 11 个无同号交付分组。另有 23 段编号为 -1。

| 受控窗口 | 编号 |
| --- | --- |
| 16 对同序完成 | 1、3、5、8、9、18、19、23、24、25、26、32、33、34、41、42 |
| 4 对交付另有材料输入 | 13、39、40、65 |
| 6 对只验到交付提示并拒绝 | 15、16、35、44、63、64 |
| 1 对服务未返回 | 45 |
| 1 对写入冲突 | 38 |

没有把交付提示、独立材料输入或跨档起点当成游玩进度。复用 [32 至 34 号多点验收](STONEAGE-QUEST-REQUEST-ROUTES-20261225.md)，三次交接的两个位置共八种选择。已预置完成 4，41、42 层的实际通行仍待证。

## 区域与同格

[35、38 号回执](../../research/recovered/STONEAGE-QUEST-REQUEST-UNCERTAIN-20261226.json)保留 100 层区域和 1300 (70,51) 同格两份配置，不指定现场生成点或角色优先级。35 号进行中，18 组只读队伍输入出现 4 个可拒绝窗口，分别对应两组编号及正反顺序，第一组另需 2607。均未转移宠物。

50 级空档先接 37，格 5 收到 2687。下一站以 2697 替换，依次写进行 38、清进行 38、写完成 37，结果进行位和完成位同时含 37。**临时档停在持有 2687、进行 37、无完成标记。** 没有将冲突强改成进行 38。独立的 40 级无标记输入也可见 2697。另两份预置状态都在随机奖励调用处停止。

## 两层相同位置

[44 号接交](../../research/recovered/STONEAGE-QUEST-REQUEST-QUIZ-20261226.json)将 810 层配置 1、2 和 850 层配置 4、5 分开。各层按空包、预占 14 格分别保存。格 5 或 19 拿到 2753，走一步至接收点、两次拒绝交付，走一步返回。四档共 12 次保存，均测试文件替换失败和重试。拒绝后物品和进行位都在。另测撤销会清物并将字段 17 降到 19。未确认奖励。

[站位复核](../../research/recovered/STONEAGE-QUEST-REQUEST-QUIZ-WALK-20261226.json)另有 12 条从受控落点到站、6 条在 809、829、849 层受阻的前段。810 两个触发格各有重叠配置，既有有向集合只选到 809，保留到 829 的另两条原始候选。未把同层测量外推为跨层可通。

## 短中心缺时

[63 至 65 号回执](../../research/recovered/STONEAGE-QUEST-REQUEST-PORU-20261226.json)核对 5 个端点及 1 个辅助点。生成时间都缺失，未补 0。63 号接取后可见交付提示。64 独立预置完成 63 和四件材料后可见提示。两项均选拒绝。独立完成 63 且缺 18544 时，打开提示即可发两份，只有一格时无发放。

从独立完成 63 的空包档能依次接取 64、65。65 的第 7 段缺 End，窗口仍可写活动 65。再次设置相同标记不重复计入。18551、18552 两处发放都停在 NPC 服务，第二处独立预置第一件。另用双件档接取、交付，换得 18553，保留进行 64、完成 63 和 65。模拟发奖失败时，临时档拒绝无奖完成，原来两件仍在。

## 复测与接续

```sh
python -m tools.stoneage_quest_request_quiz
python -m tools.stoneage_quest_request_quiz_walk
python -m tools.stoneage_quest_request_quiz_lab
python -m tools.stoneage_quest_request_uncertain
python -m tools.stoneage_quest_request_poru
python -m tools.stoneage_quest_request_other_lab
python -m tools.stoneage_quest_request_pair_coverage
```

四份数字回执的对应工具可追加 `--root "$PRIVATE_ROOT"` 逐字节复核。两项临时档和分类汇总均不读取个人存档。接续多段、跨编号及负号段审计。回退按页首主线恢复工作流与入口并移除本批专用文件，不涉及正式存档。
