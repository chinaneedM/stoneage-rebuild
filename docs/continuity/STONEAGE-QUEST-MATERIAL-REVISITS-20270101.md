# 材料差异与 46 号原会话重访

从[交付输入复验](STONEAGE-QUEST-ACCEPT-REPLIES-20270101.md)返回到已有的[分支输入记录](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)。先按原位置核对已记录的输入和结果，再用同一测试角色验证发放失败后的连续反应。分支记录固定为 Git blob `9b4dec5b3305d00cc4b00262cd0fdb0ae8475346`。两份档案中的输入各自保持原样。

## 原位置与角色字段

交付记录用整段摘要，分支记录用条件表达式摘要。[对照程序](../../tools/stoneage_quest_station_material_revisits.py)通过原目录的脚本和段序分别核对两种摘要。以下三对的选段、页面、回复、调用、清格、请求物品、入格次序均一样。但初态与后态还各有一个字段不同。

| 交付下标 | 分支记录及接触下标 | 不同字段 | 交付输入 | 分支输入 |
| --- | --- | --- | --- | --- |
| 12 | exchange27 第 1 项 | 等级 | 1 | 30 |
| 39 | items2-2767 第 0 项 | 完成标志 | 空 | 4、39 |
| 40 | from39 第 1 项 | 完成标志 | 空 | 4、39 |

下标从 0 开始。两份档案不合并成连续记录，以下同条件比较只在分支档案内部进行。

## 相同角色字段下的物品变化

27 号在等级 30、进行标志 27、完成标志为空的两条记录里，格 5 都是 2534。没有 2536 时不清格，有 2536 时清格 6。两次格 5 都保留 2534，格 6 放入 2535。

46 号的五个对照在等级 65、进行标志 46、完成标志 4 和 39、字段 17 为 20 时，最终均只在格 5 持有 2769。由不同方式进入的两次单持 2768 是同一输入。五次记录中有四种不同初态。

| 起始物品 | 选中条件组 | 实际清格 | 记录 |
| --- | ---: | --- | --- |
| 空 | 2 | 无 | from39 |
| 2767 | 2 | 5 | items1-2767 |
| 2768 | 2 | 5 | items1-2768、via_aux |
| 2767、2768 | 1 | 5、6 | items2-2767 |

这批比较保持原始材料、格位和所在段。条件组会随物品改变，不能据此分离数量写法本身的效应。

## 从独立记录到连续观察

旧记录中创建失败和插入失败的末态均与 from39 取得进行标志之后的输入相同。这只能提出重访问题。隔离复验采用五种正常起点和两种故障起点，分别独立重复两次。每次仅初始化一次，保留背包及工作区，沿用同一观察器和上次返回状态。每条在首次交换后连续重访两次，再核对后续交付。故障只施加在首次交换，不给重访预置物品。

[公开测试](../../tests/test_stoneage_quest_station_material_revisits.py)只验证输入、比较逻辑和原档预期，无法代替连续运行。连续结果取自联合验收的 MATERIAL_REVISIT 记录。此处未验证原生存档、玩家自然路线、战斗或通用物品规则。

```sh
python -m tools.stoneage_quest_station_material_revisits
python -m unittest tests.test_stoneage_quest_station_material_revisits
```

## 查询当前证据

[当前查询](../../tools/stoneage_quest_current_coverage.py)并列显示原状态和补充状态。保留原生命周期表的摘要、原始位置、原脚本异常和服务停点。联合作答在组外单列。可用下列命令查看总表和 46 号相关段，也可用 `--script` 限定一个脚本。

```sh
python -m tools.stoneage_quest_current_coverage
python -m tools.stoneage_quest_current_coverage --number 46
python -m unittest tests.test_stoneage_quest_current_coverage
```

- 接取 81 段共 92 组，正编号同输入接取从 52 组增至 62 组。负编号仍为 21 组有发物、9 组未发物。联合输入 11 项不再加到组数中。
- 交付 494 段中的 654 个已解析组，原有返回 135 组，新增 27 组，共 162 组。仅首窗从 240 组减至 213 组。原先仅拒绝的 1 组另记为观察器中断。15 个未解析段继续保留。
- 178 个指定输入实际落在其中 132 组。取得返回的输入 165 个，涉及 119 组。不同的背包排列可指向同一组。以上数字仅衡量档案证据覆盖，不能用来计算游戏完成率。

基线 [#1584](https://github.com/chinaneedM/stoneage-rebuild/pull/1584) 候选 `574a701f056d5557d6e721c2c6a09dd88a46f5fa`，预览 `1069fd7d055ff105b42f84cc4cb6834b7cddfa27`，五项检查通过，[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/53101332783) 12 个作业通过。合入 `0957e488bd8145b75aea697fdba675a1c08766ca`，文件树 `9133a8aeb27f40578caf87482b542a76c08fc5ad` 与候选相同。
