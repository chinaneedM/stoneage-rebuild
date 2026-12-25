# 任务剧情 · 23 至 26 号交付与路段复核（2026-12-25）

从[出生点断点](STONEAGE-QUEST-REQUEST-HOMETOWN-20261225.md)继续。[#1355](https://github.com/chinaneedM/stoneage-rebuild/pull/1355) 的主线为 `b6a1772a783715d1005b29c4b3dc4458f49a639f`，树 `4e3919c18edb7ced3baaeaa97e4c23d47b1c622c`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51806621669) 通过。PET 冻结在 `ccbd19b689853c7dbc06610f518d127c1ce936cc`，树 `e09bf4cd136b5ff5fc29cf4d5906debd25905025`。依赖锁和 CURRENT 未动。

## 两个占位都保留

100 层的四份生成回执能交叉核实目标及一条对照可供临时加入，其余两条同层对照只用来比对字段。四处均没有显式生成时间。28 条同类待核记录及合成时间测试不能决定实际在场。保持 6316 个静态占位格，直接搜索空闲的 (472,298)，逐步复查斜向两侧。两份临时档均分别在野外落点、南邻格重开。第一份 74 + 280 = 354 步，第二份 35 + 480 = 515 步。拒绝改档、跨档与进入 (472,297)，未触发交互或战斗。

[另一区域的静态路线](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-WALK-20261225.json)按 26 段核对八向、四向和定向触发。23、24 从已在首站的条件开始，分别走 445、423 步停在 31204 (43,27)，朝向 2。前方 (44,27) 有单格占位，入口与 2065 出口邻接的净空区域分别为 1273、69 格。300 (444,494) 有 2055、2057、2070 三个候选。沿用有序普通边 2055，不取能直达 31205 的 2070。无法据此证明实际通行或永久封闭。

## 同一受控状态连续经过五个窗口

[四组交接数字回执](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-20261225.json)使用用户提供的 PC 载体。起始为 31 级，余额 99，字段 17 为 20，空包，无活动及完成标记。位置没有随回调推进。23、24 分别从站点 2、5 接取，在 3、6 交付。站点数字取参数文件末位。两者均保留槽 5 的 2414，23 比 24 多一页，完成写入均在最终确认。之后可任选其一。

| 后续 | 站点次序 | 槽 6 各次结果 | 从 31205 独立起步的后段 |
| --- | --- | --- | ---: |
| 25 | 1、4、1 | 2499 → 2502 → 2504 | 866 步 |
| 26 | 4、1、4 | 2500 → 2501 → 2503 | 845 步 |

中间换件发起编号 -1 的设置请求。分别代入返回 0、1 且均不保存负号标记，两步观察相同。原生标记存储、物品写入和正式存档仍未验证。28 个对照包含错误交付、无前置、重入、放弃、满包及创建和插入失败。中间失败会丢失槽 6，末次失败仍可能完成任务而没有奖励。禁止把这些异常按成功入档。

## 补件成本和扣件差异

[价格复核](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-COST-20261225.json)覆盖四处各十个对照。完成 25 或 26 后，缺少 2414 时补购需 1200。补 2503 或 2504 需 3000，已有同件仍可扣款。相差 1 时不足，恰好够时余 0，多 1 时余 1，满包不扣。八次创建或插入故障均观察到扣款且未退款。四组另给 3000 的试验各补齐一件，再次调用交付点，均生成槽 8 的 2506，槽 5 至 7 保留。与旧模型预期扣掉两件不符。现有 99 还差 2901，未证明资金来源、实地补购或可重复领奖。

## 复算和续接

公开端可单独执行以下命令。私人复算只在同版原件目录运行，既有输入另需对应的创建记录、八个参数、碰撞表及所涉楼层，包括两个 31001 样本。无需启动游戏。frontier 的原件模式额外显示独立斜步计数，其余三份回执逐字节比较。

```sh
python -m tools.stoneage_quest_request_presence
python -m tools.stoneage_quest_request_frontier
python -m tools.stoneage_quest_request_frontier --root "$PRIVATE_ROOT"
for part in garuna garuna_walk garuna_cost
do
    python -m "tools.stoneage_quest_request_$part"
    python -m "tools.stoneage_quest_request_$part" --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/$part.json"
    label=$(printf '%s' "$part" | tr '[:lower:]_' '[:upper:]-')
    cmp "$PRIVATE_TMP/$part.json" "research/recovered/STONEAGE-QUEST-REQUEST-$label-20261225.json"
done
```

继续分别验收两份接取前段和四份独立交付后段的临时档、失败回滚、补件走法及停格证据。不得跨断点接档。4 满包、41/42 服务和其他来源仍见上一页。回退以开头基线还原工作流及入口，移除本批独立核验文件即可，无玩家档案迁移。
