# 任务剧情 · 在数值回执里查发宠停点

配套[七处发宠调用](STONEAGE-QUEST-REQUEST-PET-TERMINALS-20261227.md)。[目录查询](../../tools/stoneage_quest_request_pet_archive.py)逐文件读取 `research/recovered/STONEAGE-QUEST-REQUEST-*.json`。按 JSON 值和键分别查找完整的 `_NPC_EventAddPet`，保留文件名与数组下标、字典键组成的路径。未搜索客户端、玩家存档、代码字串或其他资料。下表按保留的位置计数，不能用来计算独立游玩次数或发宠成功率。

## 本次快照

| 来源 | 字符串值命中 | 原始位置 | 归属 |
| --- | ---: | --- | --- |
| [确认试验](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json) | 17 | `trials[i][0][-1][4]` | 13–17 属 31 号，26、27 属 6 号，其他十处另有归属 |
| [携物交付](../../research/recovered/STONEAGE-QUEST-REQUEST-CARRIED-STOPS-20261226.json) | 4 | `trials[key].boundary.stop` | 44-0、44-14、63、64 |
| [消息扣物](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-DEBITS-20261226.json) | 4 | `openings[i].stop` | 33、34、71、72 |
| [消息开窗](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-OPENINGS-20261226.json) | 1 | `patterns[106][3]` | 被下标 489 引用 |

87 份文件共 26 处值命中。另有两个同名键 `summary.section_stops` 和 `summary.stops` 下的总数，均为 17，不重复计入。五组受队伍条件阻挡的同类试验没有进入发宠服务。只保存摘要的记录若没有显式字符串，也不会进入上表。

- 七个目标的结尾均在扫描下标 3。其他任务可能先翻页，试验 33、35、40、41 的最后扫描分别在 4、4、5、6。查询逐条取最后一次扫描。
- 四份携物交付按脚本和选段分别对应确认试验 47、47、41、42。第二份的物理格位不同，第四份另有完成位。输入完全相同的两份也保留各自的位置。
- 下标 489 原本检查 `oev_ed1` 第 1 段第 1 组，实际选第 0 段第 1 组。在消息扣物表中，下标 33 同脚本同选段、少完成 2。下标 34 的五项输入相同，脚本却是 `oev_edb`。这三处分别记录，未补写缺失的响应。

## 查新来源

```sh
python -m tools.stoneage_quest_request_pet_archive
python -m tools.stoneage_quest_request_pet_archive --details
```

每次查询重新读取目录。结果中的 `manifest_sha256` 绑定文件名和各自的 Git 对象，`occurrences_sha256` 绑定位置及其归属。当前两个摘要分别为 `84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3` 和 `00c41c772b29a7c6f7a382541fdfc8bb9340b22deea6f7ca5942d4283f9d742f`。

新文件中的命中保留为 `unreviewed`。未核对该文件、实际脚本、选段和调用后状态前，不得将其视为已知试验或服务结果。四份已绑定的来源缺失、内容变化、路径丢失、键名重复会触发错误。其他文件的增删会改变清单摘要。仅有字符串命中无法证明该服务返回，`service_return=false` 等审计限制也不能解读为服务返回了布尔值。
