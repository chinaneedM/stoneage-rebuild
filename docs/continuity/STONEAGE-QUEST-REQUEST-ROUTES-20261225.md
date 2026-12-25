# 任务剧情 · 多点、中间交接及并行任务（2026-12-25）

接续[接取目录和 3、5 号交接](STONEAGE-QUEST-REQUEST-CHAIN-20261225.md)。[#1344](https://github.com/chinaneedM/stoneage-rebuild/pull/1344) 已合入 `0f072fcbfb23a3c85ecc2db0b10d4d896f7a86c2`，树 `f85e1dd4143b40fc90236e9bf20a82e80ad8547a`，[主线检查 51796199312](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51796199312) 通过。PET 仍冻结于 `ccbd19b689853c7dbc06610f518d127c1ce936cc`，树 `e09bf4cd136b5ff5fc29cf4d5906debd25905025`，无对应 push 检查。依赖锁、CURRENT 和业务范围沿用前包。

## 实测结果

三组共 15 次交接，起点分别显式预置已完成 4、持有 2414、已完成 4。对照共 152 项。回执由私人原件的隔离窗口重测，公开复核只用数值、原段摘要和配置键。物品创建、物理格、角色和标志存储仍用替身。未证实实际行走、NPC 在场和正式存档。

| 任务 | 顺序及结果 | 边界 |
| --- | --- | --- |
| 32、33、34 | 每轮从 6000 (73,54) 接取 2603，交给 41 或 42 (34,25)，依次得 2606、2605、2604 | 同参数对应两条 CREATE。每轮各选其一共 8 组。分页 234 回复 4 已提交，238 仅回执，235 后仍需回复 430 |
| 7、8 | 20401 (14,10) 发 2425，20404 (44,13) 加 2424，20406 (36,34) 交两物完成 7，另开窗口接 8 得 2426，回首点换 1206 | 中间 ACCEPT 保持 7 进行中。2414 全程保留。另有 10 号参数的 MESSAGE 可单独开启 7，未纳入主路径 |
| 41、42 | 接 41 后仍可接 42。交 41 得 2736，42 仍进行中。交 42 换 2735 | 字段 17 的实测输入输出为 20、20、20、21、22，不解释语义。另测丢失后补领和 12 号优先分支 |

[多点回执](../../research/recovered/STONEAGE-QUEST-REQUEST-RELAY-20261225.json) 记录 31 项对照。三次持物但缺当前标志仍可交付，重复物可被一并清除，六次交付发放故障仍写完成。临时档限定精确前态和具体配置，拒绝跨点回包。8 条正常和 2 条故障重试路径合计 60 次提交重开，另核 48 次取消、48 次背包变化、48 次旧页、24 次换点、18 个拒绝初态及 12 次发放失败重试。

[中间与并行回执](../../research/recovered/STONEAGE-QUEST-REQUEST-ROUTES-20261225.json) 分别记录 63 和 58 项对照。7 号中途撤销可仅清 2425 而留 2424。8 号两次、41 与 42 合计四次发物失败仍写完成。补领另有两条连续故障恢复样本。临时档逐次检查物品、进行中与已完成集合和字段 17，37 个异常初态被拒绝，21 次回滚后可重试。另核取消、重复、换线、重开失效、背包改变及写盘替换失败。正式玩家档无变化。

## 复测与接续

```sh
python -m tools.stoneage_quest_request_relay
python -m tools.stoneage_quest_request_relay_lab
python -m tools.stoneage_quest_request_routes
python -m tools.stoneage_quest_request_routes_lab
```

私人复测沿用前包载体和隔离依赖，补齐 event07_1 至 event07_10 及对应 CREATE。输出与本包两份回执逐字节一致。

```sh
python -m tools.stoneage_quest_request_relay --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/relay.json"
python -m tools.stoneage_quest_request_routes --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/routes.json"
cmp "$PRIVATE_TMP/relay.json" research/recovered/STONEAGE-QUEST-REQUEST-RELAY-20261225.json
cmp "$PRIVATE_TMP/routes.json" research/recovered/STONEAGE-QUEST-REQUEST-ROUTES-20261225.json
```

直接接续两类上游。比较 4 号两种完成入口，保留真实格位和发放结果，另核 23、24 号能否供给 2414 并保留上游活动态。跨图和同部署仍需独证。回退按页首基线恢复入口和工作流，无玩家存档迁移。
