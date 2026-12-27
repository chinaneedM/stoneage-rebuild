# 任务剧情 · 23–26、46 号的物品从哪里来

接续[故障后续](STONEAGE-QUEST-REQUEST-POST-FAILURE-20261227.md)。[#1440](https://github.com/chinaneedM/stoneage-rebuild/pull/1440) 合入 `eab7f79b9aa889a6679efadcb8bcba7d5a5bbfb1`，树 `3b50e45c0fae0bddc6e4de65dae23a1d5b087b70`。[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52093913798)通过。上次完整[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52092323048)通过 2,509 项。本文只核查仓库内已有的 PC 数值回执。

## 可以追到哪一步

[物品查询](../../tools/stoneage_quest_request_material_links.py)从[原有历史](../../tools/stoneage_quest_request_material_history.py)按脚本选出 49 组试验、72 个位置。每件物品按试验、格位和进入步骤区分。扣出时先核对持有记录，再看同一步有无新物品占用该格。共 30 格扣除、45 次申请、29 次实际入格、16 次故障。70 处返回，2 处停在 `_rand`。同一试验内有 23 对相邻接触，4 次回到先前脚本。65 种行摘要不足以区分全部位置。

| 物品 | 试验预置 | 实际入格 | 扣除预置 | 扣除前步所得 | 最后仍持有 | 申请未入格 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2414 | 24 | 4 | 0 | 0 | 28 | 0 |
| 2499、2500 各 | 3 | 3 | 2 | 2 | 2 | 2 |
| 2501、2502 各 | 2 | 2 | 2 | 2 | 0 | 2 |
| 2503、2504 各 | 2 | 2 | 0 | 0 | 4 | 2 |
| 2767 | 4 | 0 | 4 | 0 | 0 | 0 |
| 2768 | 4 | 1 | 4 | 1 | 0 | 0 |
| 2769 | 3 | 7 | 2 | 3 | 5 | 2 |
| 2770 | 0 | 3 | 0 | 0 | 3 | 2 |

每行满足预置加入格等于两类扣除加最后持有。各项按物品件数统计，跨试验不共享背包。统计范围包括单独预置及故障试验，不能用来推算正常游玩时的获得率。

## 23–26 号的四条连续记录

[四条五步记录](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-20261225.json)分别从 23 或 24 号走向 25 或 26 号。31 级，初始空包。接取 23 或 24 号时在第 5 格放入 2414。结束时该格没有清空，后面三次接触也始终保留这件物品。

| 接取后半段 | 步 2 的第 6 格 | 步 3 同格换入 | 步 4 回到步 2 的脚本 |
| --- | ---: | ---: | ---: |
| 25 号 | 2499 | 2502 | 扣 2502，插入 2504 |
| 26 号 | 2500 | 2501 | 扣 2501，插入 2503 |

步号从零起算。步 3 保存 `take -1` 原操作，进行位和完成位没有变化。另一种返回值只留下后两步摘要，未另计路线。单独对照里，不带 2414 也有把 2499 或 2500 放到第 5 格的输入。满包与放弃试验均未申请发物，后者清进行位并将字段 17 写为 19。两组最终发放故障合计四处，均扣第 6 格的预置物品、写结束标志，却未放入 2504 或 2503。

## 46 号的同摘要陷阱

[三条连续记录](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)已预置完成 4 以及 39、40、42 之一。接取后空包，在第 1 段第 2 组取得 2769，没有扣 2767 或 2768。最后从第 5 格扣除 2769，在该格放入 2770，完成 46 并将字段 17 写成 21。另两处预置 2769 的故障也写了完成位，未放入 2770。

第 1 段同时声明 2767、2768。在[同站点核对](../../tools/stoneage_quest_request_material_gates.py)的 10 处接触里，9 处选中该段，实际分别扣了 4 件和 5 件。下列三行在原记录里摘要完全相同，都清第 5 格并插入 2769。只有回查前态和前次入格位置才能分辨。

| 试验与步号 | 扣除物品 | 来源 |
| --- | ---: | --- |
| items1-2767 第 0 步 | 2767 | 起步预置 |
| items1-2768 第 0 步 | 2768 | 起步预置 |
| via_aux 第 1 步 | 2768 | 本试验第 0 步放入第 5 格 |

另有双件预置试验选第 1 段第 1 组，清空第 5、6 格后在第 5 格插入 2769。上述四条试验都没有后续交付。即使后态与另一条连续记录的结束前态相同，也不能移接。所查历史没有记录 2767 最初入格。

## 查询和验收

```sh
python -m tools.stoneage_quest_request_material_links
python -m tools.stoneage_quest_request_material_links --item 2499 --item 2502
python -m tools.stoneage_quest_request_material_links --case via_aux
python -m tools.stoneage_quest_request_material_links --opening 40
python -m unittest tests.test_stoneage_quest_request_material_links tests.test_stoneage_quest_request_material_history
```

物品查询保留完整试验，包含只在所选段声明过该物品的样本。多物品取并集，按试验去重，物品统计只列所查编号。另有全部位置计数。`instances` 的 `origin` 为 -1 表示预置，其余为本试验入格步号。`removed_at` 和 `replaced_by` 分别记扣除步号和该步同格新物品。原回执未标数量时保留 null。`opening` 仅标注与独立开窗的差异。

新增 [14 项测试](../../tests/test_stoneage_quest_request_material_links.py)，本地 140 项关联测试通过。原开窗下标 7–10、38–40 的 26 处回复均是不同输入，原表保持 93 返、12 停、1 拒、72 待核。现有 5 个接取段、12 个结束段的连续证据缺口不变。没有调用原客户端，未改玩家档、原回执、冻结模块或正式入口。回退可撤回工具、测试、工作流和接续位置，无存档迁移。

接下来核对 23–26 号的独立消息发物、无编号换物、重写进行位及与 7、8 号同开头的试验。区分与开窗相同的五项输入和同一记录真正走到的下一步。
