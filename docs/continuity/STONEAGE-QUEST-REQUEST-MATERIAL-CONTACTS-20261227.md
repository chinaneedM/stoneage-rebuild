# 任务剧情 · 区分独立开窗和连续交谈

接续[物品流向](STONEAGE-QUEST-REQUEST-MATERIAL-LINKS-20261227.md)。[#1441](https://github.com/chinaneedM/stoneage-rebuild/pull/1441) 合入 `8c4dce1d7d80631148c8f2de5a62016ee7a63632`，树 `6c8f3cdd81846f0baa9bf36844825846896ee7c7`。主线复验见[该提交的运行记录](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52096443960)。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52095121331)通过 2,523 项。以下结论限仓库内已保存的 PC 数值回执。

## 哪些记录可以相接

[查询工具](../../tools/stoneage_quest_request_material_contacts.py)保留六份来源中 132 组试验、172 个独立位置。按文件和文件内地址核对，只有同组内实际相邻的 40 对位置能续接。148 处返回、20 处停在 `_rand`，另 4 处仅有开窗。各试验以自己的背包、进行位、完成位、等级和字段 17 为起点。

| 来源 | 试验 | 位置 | 同组相邻 |
| --- | ---: | ---: | ---: |
| [23–26 号连续及单项试验](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-20261225.json) | 32 | 48 | 16 |
| [23、24 号接取及转向 7、8 号的对照](../../research/recovered/STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.json) | 44 | 68 | 24 |
| [无编号单项](../../research/recovered/STONEAGE-QUEST-REQUEST-UNNUMBERED-20261226.json) | 6 | 6 | 0 |
| [消息与发物](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json) | 18 | 18 | 0 |
| [消息与标志](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json) | 28 | 28 | 0 |
| [开窗 7–10](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json) | 4 | 4 | 0 |

## 相同第一步，后面发生了什么

以 23 号起步的三组 31 级试验，第一步原记录一致。24 号的三组也是如此。先前两条去 25 或 26 号的记录在第 1 步写入起始任务完成位。另一条转向 7、8 号，将起始任务保留在进行位。步号从零开始。

两条十步记录都在第 5 步完成 8 号，保留第 5 格的 2414，第 6 格由 2426 换成 1206。第 6 步访问另一方，第 7 步回到本方回复 `[8,1]`，五项状态都不变。第 8 步回复 `[4,1]`，清进行位，字段 17 从 20 变为 19。第 9 步重新接取，字段 17 仍是 19。

| 起始任务 | 第 8 步后背包 | 第 9 步新增 | 两件 2414 预置的独立取消试验 |
| --- | --- | --- | --- |
| 23 | 第 5 格 2414、第 6 格 1206 | 第 7 格 2414 | 两件仍在 |
| 24 | 只有第 6 格 1206 | 第 5 格 2414 | 第 5 和 6 格都清掉 |

四组发放故障各有一次同组重试，2414 都在第 1 步进入第 5 格。重试与正常首步的回复和后态相同，原行摘要不同。正常首步另做拒绝分支检查，重试未做。两组 30 级、已置进行位的消息试验在回复前先发物，回复 `[4]` 后再次交谈停在 `_rand`。30 级空进行位的单项试验在首次交谈就停下。

## 同一摘要里的不同来源

`already` 与 `arrives` 都在第 6 格新增 2414，原行摘要相同。前者在开始时已持有第 5 格的 2414，后者由试验在第 1 次回复前放入。同样，`full` 在开始前已满包，`fills` 在第 1 次回复前才变满。记录中的 `replacement` 单列试验干预。它不能计作脚本发物。

排除仅见开窗的四个输入后，起步 42 件 2414，加实际发放 26 件、试验中放入 2 件，减实际扣除 3 件，最后可见 67 件。另有 4 次申请未入格。仅见开窗的输入另含 2 件，后态未知。各项跨试验求和，不能当作单个角色的背包。

## 为什么开窗仍待核

| 开窗下标 | 任务 | 第 5 格 | 数值相同的独立输出 |
| ---: | ---: | ---: | --- |
| 7 | 25 | 2502 | 无编号单项用 2499 换入 2502。另有 `flag:18` 原样保留 |
| 8 | 23 | 2414 | `credit:3` 发物 |
| 9 | 26 | 2501 | 无编号单项用 2500 换入 2501。另有 `flag:6` 原样保留 |
| 10 | 24 | 2414 | `credit:5` 发物 |

四个开窗均为 1 级、字段 17 为 20、对应任务已在进行位。25、26 号还分别有 `credit:2` 和 `credit:4` 的发放结果，与无编号试验的起点五项都相同。发物、换物、开窗分属三份独立记录。`flag:18` 和 `flag:6` 在别的脚本重写已有进行位，未新增物品。六个匹配输出均没有后一步，不能据此认定任何一次原窗回复。

## 查询和验收

```sh
python -m tools.stoneage_quest_request_material_contacts
python -m tools.stoneage_quest_request_material_contacts --opening 7
python -m tools.stoneage_quest_request_material_contacts --case origin-24
python -m tools.stoneage_quest_request_material_contacts --case origin-23.arrives
python -m unittest tests.test_stoneage_quest_request_material_contacts tests.test_stoneage_quest_request_material_links
```

`--details` 输出全表。按开窗查时列出相同输入、相同输出和上述独立发放试验。按试验查时保留所有步骤。`held_2414` 和 `removed_2414` 依次记录物理格、来源和来源步号，`input` 的 -1 代表预置。`replies` 为 null 表示没有采集回复，空列表表示已记录零次回复。只开窗的行省略回复与后态。

新增 [17 项测试](../../tests/test_stoneage_quest_request_material_contacts.py)，本地 123 项关联测试通过。原表仍为 178 例中 93 返、12 停、1 拒、72 待核。5 个接取段与 12 个结束段的连续记录缺口不变。未使用原客户端、私人素材或玩家档。冻结模块及正式入口不动。回退可撤回本次工具、测试、工作流和接续位置，无存档迁移。

接下来回查 21、27 号交付缺少的 2488、2533，对照材料历史未见首次入格的 2534、2766、2767。按固定档案分清声明、试验预置、只在后态可见和确证入格，避免把物品编号出现次数当作发放次数。
