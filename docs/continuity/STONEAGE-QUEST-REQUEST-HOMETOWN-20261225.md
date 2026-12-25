# 任务剧情 · 从出生点核对 3、5 号任务首站（2026-12-25）

接续[两村往返](STONEAGE-QUEST-REQUEST-VILLAGES-20261225.md)。[#1354](https://github.com/chinaneedM/stoneage-rebuild/pull/1354) 已合入 `fd242832ac188e500f5732370b40f2d3737578a6`，树 `adfe085349ae571d79ddf1cfffc4c52ab8046275`，[主线检查 51805560462](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51805560462) 通过。PET 仍为 `ccbd19b689853c7dbc06610f518d127c1ce936cc`，树 `e09bf4cd136b5ff5fc29cf4d5906debd25905025`。依赖锁、CURRENT 和冻结模块保持原状。

## 可以走到哪里

**100 层的出生侧与任务侧在现有静态占位下不连通。** 已在任务侧的 818 步往返和四次对话仍可复核。从出生点开档时，不能借用那条试验的首站位置。[数字回执](../../research/recovered/STONEAGE-QUEST-REQUEST-HOMETOWN-20261225.json)分别记录两个出生点到野外的走法、野外至候选守点南邻格的独立测量，以及四个出生楼层的有向通路检查。

| 出生序号与起点 | 定向传送 | 临时档重开位置 | 独立测至 100 (472,298) |
| --- | --- | --- | ---: |
| 1 · 1006 (15,22) | 4054、861 | 5 + 69 步至 100 (706,488) | 再走 280 步 |
| 2 · 2006 (20,16) | 4184、870 | 5 + 30 步至 100 (79,614) | 再走 480 步 |

起始配置和前两次传送的源、目标与[四出生点往返回执](../../research/recovered/STONEAGE-MAP-WORLD-FOUR-BIRTH-ROUNDTRIPS-20261221.json)核对。沿用端游静态碰撞，重新规划步行，不继承旧回执的 1000 万受控余额。第一次落地恰在反向触发格，落地不重触发。14 个只有两个数字的中心作为候选占位避让，未推定其出现范围。两个独立临时档只保存到 100 层各自落点，重开后均为空包、空标记、等级 1、受控余额 99、字段 17 为 20。拒绝跨出生点混档、追加 908、伪造首站位置与直接接取。3、4 两个出生序号只参与楼层分析，未纳入这两份临时档。

## 100 层的断点

- 对 800 × 800 全图计算连通区域，避让触发格和配置占位。斜行要求两个正交邻格均可通行，不能跨越两个不同的四向连通区域。出生侧有 143602 个可达格，任务侧有 81067 个。唯一同时与两侧正交相邻、地形允许但有占位的格是 (472,297)。南侧邻格 (472,298) 和北侧邻格 (472,296) 分属两区。
- 把 2814 条普通边和 14 条时段边都纳入，放宽 100 层以外的层内可达条件。100 层 57 处出口中有 15 处不邻接出生侧。按可触及的其余出口计算，四个出生楼层得到同一 226 层集合，不含 1300、1400。复核 44 个不同的回落点，11 个落在已占用的格上，检查了其第一步和相邻触发格，未见由此进入另一侧的通路。未涵盖特殊服务或动态变化。
- (472,297) 对应 100/sb_ganzo.create 的单格中心和 NPCEnemy 模板。独立参数文件仅本站引用，另有站点共用模板。三个带井号前缀的坐标键指向 100 (472,293)，无未加前缀的传送键。参数中另有等号形式的时间值 60，生成记录未写时间。没有证据确定该值的单位、实际战斗、战后清障或传送行为。保持目的地为空。

## 复测和恢复

公开命令可脱离私人载体运行。私人复算需同一 PC 载体的 mapset、100、1000、1006、2000、2006 五份地图、六份短中心来源、两份传送创建文件以及 sb_ganzo 创建、模板和参数。只提交数字和摘要。

```sh
python -m tools.stoneage_quest_request_crossing
python -m tools.stoneage_quest_request_hometown
python -m tools.stoneage_quest_request_villages_lab --hometown
python -m tools.stoneage_quest_request_villages_lab
python -m tools.stoneage_quest_request_hometown --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/hometown.json"
cmp "$PRIVATE_TMP/hometown.json" research/recovered/STONEAGE-QUEST-REQUEST-HOMETOWN-20261225.json
```

**当前不能签收从新档到任务交付的实机通路。** 恢复时先查同版本的在场条件和通行前后状态。有独立证据再重验。不得移走占位、解释带前缀坐标为实际传送或启用战斗。其他独立缺口见[固定交付满包](STONEAGE-QUEST-REQUEST-FULLBAG-20261225.md)、[跨区资金和首件物品](STONEAGE-QUEST-REQUEST-AFFORDABILITY-20261225.md)、[两层服务](STONEAGE-QUEST-REQUEST-PASSAGE-20261225.md)。仅有静态记录时，按任务目录选取不依赖上述条件的下一组已定位交接。回退以本页开头基线恢复两村工具、工作流和入口，无正式存档迁移。
