# 13 号任务的开窗补发、回执中断与再次交谈

2026 年 12 月 26 日。接续[收集窗口与全游戏进度](STONEAGE-QUEST-REQUEST-COLLECTION-WINDOWS-20261226.md)。[#1401](https://github.com/chinaneedM/stoneage-rebuild/pull/1401) 合入 `a091ed4a74bb5d8e0439771d8a1ede66a8eeb20f`，树 `a495dc3eedac463d4148f17523c76bb1a86f9909`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51937529455) 1652 项通过，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51938666110) 通过。

## 哪些情况会在开窗时补发

13 号已接取，缺少 2431 且三件材料尚未集齐时，补发先于提示回复。材料已齐的输入会转交付，不能把本表套用到该分支。七种材料子集分别测试原有简装、满包和仅留一个空格的十五种排列。共 119 种起始背包。

| [原件观测](../../tools/stoneage_quest_request_collection_replacement.py) | 开窗次数 | 开窗结果 | 再次交谈 |
|---|---:|---|---|
| 满包 | 7 | 没有发物请求，提示按钮 1 | 仍满包，没有扣物或写标记 |
| 正常，有空位 | 112 | 先发 2431，再显示按钮 4 | 转到保留或放弃选择，不再补发 |
| 创建失败 | 112 | 仍有置进行中标记调用，无插入 | 去掉测试故障后补回一件 |
| 插入失败 | 112 | 调用过插入及置标记，格位没有新增物品 | 去掉测试故障后补回一件 |

合计 343 条输入。对每条输入，分别保留正常回执和未回复时的工作字段，再用同一角色状态重新交谈。两路对应的再次开窗结果逐项相同。发物失败与成功都可能看到按钮 4，且初始进行中标记本来就在。不能据此确认背包已收到物品。

[临时档保护](../../tools/stoneage_quest_request_collection_replacement_lab.py)只在开窗时写入完整补发。两类回执路径共 686 次回放，224 次已持有不重发，448 次故障后重试补回，14 次仍满包。每个输入走两种路径，不能把这组数字当作额外原件。写入中断、写入后回执丢失、旧页面和存档互换均另设反例。

## 玩家再次交谈时的选择

[复访对照](../../tools/stoneage_quest_request_collection_revisit.py)只从上表首次成功的 112 种背包开始。每个起点分别在已回复和未回复两种情况下进入选择页，每种情况下各自测试按钮 8 与按钮 4。四条路径相互独立。两种选择均保留原有材料和补发物品所在的物理格位。

- 224 条保留路径，进行中标记和字段 17 不变。
- 224 条放弃路径，按钮 4 清除进行中标记，字段 17 从 20 变为 19，没有写完成标记。随后按钮 1 只关闭提示。
- [同档验证](../../tools/stoneage_quest_request_collection_revisit_lab.py)直接沿用补发档、角色和格位来源。回执前换包、旧页或写入失败不能把未提交结果带入存档。已写入但回执丢失的，以重新读取的磁盘内容为准。

这些试验没有制造自然丢失或取得材料的途径。位置服务、战斗、正式档及原生背包的格位分配均未开放。首次失败、复访补回后再进行第三次交谈，不属于上述 448 条记录。

## 全游戏进度的另一个实玩样本

[七个方向及四村新人委托的进度](STONEAGE-QUEST-REQUEST-COLLECTION-WINDOWS-20261226.md)继续有效。四村新人委托的 0/4 只描述那一项真实出生条件下未通过的完整路线。[1 号任务](STONEAGE-QUEST-REQUEST-FIRST-20261226.md)已有两条能从出生点出发并带奖励返乡的临时档路线。本轮重新运行该检查，两份档均达成三次交接、七次保存重开，最终仅有完成标记 1 和奖励 2427。

| 出生编号 | 出发及返回位置 | 步数 | 定向传送 |
|---|---|---:|---:|
| 3 | 3006 层 (21, 16) | 1472 | 22 |
| 4 | 4006 层 (14, 20) | 2066 | 22 |

这里使用等级 1、余额 99 和字段 17 为 20 的受控初始条件，按已验证的静态路段衔接窗口。没有由此证明原始出生余额、实时 NPC 在场或用户 Windows 全程操作。两个任务样本不能相加求整款完成率。

## 复核和衔接

```sh
python -m tools.stoneage_quest_request_collection_replacement
python -m tools.stoneage_quest_request_collection_replacement_lab
python -m tools.stoneage_quest_request_collection_revisit
python -m tools.stoneage_quest_request_collection_revisit_lab
python -m tools.stoneage_quest_request_first_lab
python -m unittest discover -s tests -p 'test_stoneage_quest_request_collection*.py'
```

第一、三条加 `--details` 可查完整数值。再加 `--root` 可用相同私有原件复测。两个规范数值序列摘要如下。

- 补发 `bf5db56b4daa285e09cf0d8fc532ed691137c612ccdfaddb277fa5442d0c40a7`
- 复访 `ec9e2963b06a33d57881da55687f79d79ce20c237d2dc90aa5ecbb2c2dad8bce`

本次没有改变目录条件组选中数，也未把 13 或 45 列为自然通关。后续从[接取交付同序的 16 个编号](STONEAGE-QUEST-REQUEST-PAIR-STATUS-20261226.md)接续，按出生、等级、路径、材料、交付结果和读档证据选取能继续串接的路线。先核 1 号返乡后能否保持同一角色衔接下一任务，不补写余额、移动或来源未明的材料。回退可独立撤销本次合入。
