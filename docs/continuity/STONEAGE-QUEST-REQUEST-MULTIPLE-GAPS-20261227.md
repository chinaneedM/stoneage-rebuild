# 多端点任务中还缺哪些连续记录

接续[交付存档核对](STONEAGE-QUEST-REQUEST-CHECKPOINT-20261227.md)。[#1421](https://github.com/chinaneedM/stoneage-rebuild/pull/1421) 合入 `c57454ff9665ee35e73136482fe5be33618d7c76`，树 `58c78342fc21d669b00a50e480fd82b638fa7afb`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52054885359)通过 2,251 项，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52056247310)通过。

**现有证据仍有 5 个接取段缺少同一角色的连续结束记录。** 另有 12 个声明结束的段没有出现在已连通的区间里。这 12 个结束段各有独立开窗记录。缺的是从接取走到结束的连续证据，两组数不能相加。段号沿用目录，从 0 起。本文只复核已有的 PC 派生记录，没有调用原件、玩家存档或外部服务。

## 按接取段找断点

从[多端点报告](../../tools/stoneage_quest_request_multiple_status.py)按脚本路径和段号求差。13 个编号有 19 个接取段和 106 个同号交付段。18 个连续观察区间覆盖 14 个不同接取段、12 个不同结束段。中途取物不能算结束。

| 编号和接取段 | 同一记录实际到达之处 | 不能接上的记录 |
| --- | --- | --- |
| 6 · event06_1 第 2 段 | [早期记录](STONEAGE-QUEST-REQUEST-STATUS-20261226.md)携两件 2414 时拒绝。[后续 16 份往返档](STONEAGE-QUEST-REQUEST-SIX-ROUNDTRIP-20261226.md)完成 1 后保留格 5 的 2427，格 6、7 持两件 2414，确认到发宠入口 | 独立单件、双件确认均无服务返回。不能推定发宠、扣物或完成 6 |
| 21 · event20_6 第 2 段 | 完成 20，进行 21，空包。在 event20_4 停于随机服务。相同五项输入的独立记录定位到 22 号第 1 段第 1 组 | [独立后段](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)开头已完成 22，才见 2488 换成 2489。前一档缺服务返回，未见 2488 首次入包 |
| 27 · giruev2_1 第 3 段 | 空包接取，下一次对话后格 5 有 2536，仍在进行 27 | 两次结束都预置 2533。其中一次甚至没有进行 27。另两次给 2534 的试验都只得到 2535，详见下节 |
| 31 · ev28_end 第 1 段 | 31 级只补一件的独立样本在格 5 得 2517。另有 28 首次创建或入包失败、第二次在格 10 补领的连续样本 | 没有补领后沿用该背包完成 31 的返回 |
| 31 · ev28_end 第 2 段 | 28 已发 2517 到格 10，接 31 时不再多发。保留格 5–9 五件。五处确认均选 8，状态没变 | [五个服务停点](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json)均另给 1 级、格 5 单件 2517，缺服务返回 |

**相同结果不能反推出哪一步发了物品。** [连续交付回执](../../research/recovered/STONEAGE-QUEST-REQUEST-DELIVERY-REVISITS-20261226.json)的 `28-normal` 第一次写格 10，第二次没有插入。`28-factory` 和 `28-insert` 第一次都没有插入，第二次才写格 10。三份第二次回执的五项状态完全相同，包括六个实际格位、进行 31、完成 28、等级 31、字段 17 为 20。接续时要保留两次写入的顺序和所属记录。

## 27 号缺的是 2533 的取得记录

[分支回执](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)中，`request27` 第一次只置进行 27。发 2536 的是 giruev2_2 第 5 段，其编号为 -1。`exchange27` 与 `exchange_both` 预置条件不同，前者只有 2534，后者还有 2536。两者都选到第 3 段，最后都是格 5 的 2534 和格 6 的 2535。前者没有清格，后者清除过格 6。两者都没有 2533。`finish27` 和 `finish_active` 则从已有 2533 开始，均在 giruev2_1 第 1 段换为 2527 并置结束 27。

- [两份物品表的行摘要](../../research/recovered/item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json)中，2533 至 2536 各自跨表一致。定义存在，取得途径还需独立证明。
- 固定目录 1,349 段中，2533 只用于 giruev2_1 第 1 段的条件和扣物、giruev2_2 第 1 段的条件。2534 只用于 giruev2_2 第 3 段的条件和扣物。420 个直接发物段中无这两种编号。[50 个随机发物段](../../tools/stoneage_quest_request_random_operands.py)的 959 个数值位置也没有。另一个位置为空，不推断运行时含义。
- [224 份货单](../../research/recovered/STONEAGE-ITEM05-MIXED25-SHOP-STOCK-AND-ITEMSET-RECONCILIATION-R1.json)中，1,588 个单号和 136 个候选范围展开后共 2,385 次，均无 2533 至 2536。[另表](../../research/recovered/STONEAGE-ITEM-MODULE-03-ORIGINAL-COMPOSITION-AND-EXCHANGE-SOURCE-CATALOG-R1.json)的 36 行 bm 物品号和 24 行 gamble 首列数值也没有命中。这里只比较明确的数值列，不能排除未收录来源、其他服务或其他版本。
- [敌表汇总](../../research/recovered/STONEAGE-25-ENCOUNT-CHAIN-R1.txt)给出总数和缺失样例，未逐项列出完整来源。不能用未出现在样例中证明不会掉落。本次未推导战斗行为。

## 按结束段找缺口

从 24 处同号结束声明减去已见的 12 处。按相同路径和段号回查[开窗回执](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json)，12 个缺口各有一条独立输入选中本段第 1 组并收到 235 窗口。不能把选中、确认、结果返回当作同一件事。

| 编号 | 缺失的结束段 | 证据差异 |
| --- | --- | --- |
| 4 | chengren.arg 第 0 段 | [备用入口](STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.md)独立置结束。连续样本走 event04_1 第 0 段 |
| 10、11 | event10 第 1 段、event11 第 0 段 | [两种接取顺序](STONEAGE-QUEST-REQUEST-QUARTET-20261226.md)均走 event11 第 1 段单写 11，再走 event10 第 0 段同时写 10、12。另两段分别声明单写 10 和双写 11、12 |
| 6、21、27 | event06_1 第 0、1 段，event20_2 第 0 段，giruev2_1 第 1 段 | 缺口见上表。独立后段的结束不能倒推接取后的变化 |
| 31 | ev28_ed1 至 ev28_ed5 各第 0 段 | 五处均未见同一档从接取走到结束 |

### 独立开窗与连续记录的差别

- **4 号**的备用入口从 30 级、空包、无进行和完成标记起步。开窗前没有接 4 的记录。
- **10 号**第 1 段的独立输入持 2419，已完成 12，无进行标记。**11 号**第 0 段的独立输入持 2420，进行 11，已完成 10。连续样本在取得两件物品时还没有完成 10 或 12。回查 1,349 段并补入已核对的多值声明，写完成 12 的只有 event10、event11 两处第 0 段，均与另一个标记同写。发 2419、2420 的 event12 第 0 段没有写完成 12。只交换两次交付的次序不能视为已覆盖另两段。
- **21 号**的独立开窗只给完成 20、进行 21 和 2488，未给完成 22。由此只能说这份输入能开窗。它解释不了从空包如何取得 2488，也不能据此说所有交付都必须先完成 22。
- **27 号**的独立开窗给 1 级、2533 和空标记。另两份换出 2527 的结束记录给 30 级。保持三份记录独立。

## 复核方法

仓库根目录运行下列只读检查。按原路径和段号列差集，按列检查候选物品，保持原目录和回执不变。

```python
import json
from pathlib import Path
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue
from tools.stoneage_quest_request_multiple_status import report, sections
from tools import stoneage_quest_request_accept_openings as openings
from tools.stoneage_quest_request_random_operands import by_section

missing = set()
for row in report()["entries"]:
    n = row["number"]
    requests = set(map(tuple, row["requests"]))
    ends = {tuple(a["key"]) for a in row["accepts"] if n in a["flags"]}
    for w in row["windows"]:
        requests.discard(tuple(w["request"]))
        ends.discard(tuple(w["accept"]))
    missing.update(ends)
    if requests or ends:
        print(n, sorted(requests), sorted(ends))

doc = openings.collect()
table = openings._targets(openings.index.collect()[1])
seen = []
vectors = openings._vectors(table, doc["inputs"])
for (path, i, j, actor), result in zip(vectors, doc["openings"], strict=True):
    if (path, i) in missing:
        assert j == 1 and result[:2] == [[i, 1], [0, 12, 235]]
        print(path, i, actor.ids, actor.now, actor.end, actor.level)
        seen.append((path, i))
assert len(missing) == len(seen) == 12 and missing == set(seen)

wanted = set(range(2533, 2537))
blocks = frozen_catalogue()["source_event_blocks"]
multi = {(p, i): flags for p, i, flags in sections.lone.load_report()["sources"]["multi_setters"]}
writers = {}
for b in blocks:
    key = b["script_path"], b["script_block_ordinal"]
    flags = multi.get(key, b["end_set_flags"])
    if 12 in flags:
        writers[key] = flags
    for kind, values in b["item_numeric_refs"].items():
        if wanted.intersection(values):
            print(b["script_path"], b["script_block_ordinal"], b["event_number"], kind, values)
assert writers == {("sainasu/event/event10", 0): [10, 12], ("sainasu/event/event11", 0): [11, 12]}
slots = [i for r in by_section().values() for i in r["slots"]]
assert len(slots) == 960 and slots.count(None) == 1 and wanted.isdisjoint(slots)

root = Path("research/recovered")
shop = json.loads((root / "STONEAGE-ITEM05-MIXED25-SHOP-STOCK-AND-ITEMSET-RECONCILIATION-R1.json").read_bytes())
aux = json.loads((root / "STONEAGE-ITEM-MODULE-03-ORIGINAL-COMPOSITION-AND-EXCHANGE-SOURCE-CATALOG-R1.json").read_bytes())
assert shop["source_archive_sha256"] == aux["source_community_mixed25_RAR_SHA256"] == CARRIER
tokens = [t for r in shop["ordered_argument_tokens"].values() for t in r["tokens"]]
items = [i for t in tokens for i in ([t] if type(t) is int else range(t[0], t[1]+1))]
assert len(items) == 2385 and sorted(set(items)) == shop["projection"]["all_slot_ids_including_zero"]
assert wanted.isdisjoint(items)
assert all(wanted.isdisjoint(ids) for _, ids in aux["bm_rows_in_original_source_order"])
assert all(r[0] not in wanted for r in aux["gamble_rows_in_original_source_order"])
```

## 接续条件

优先复核同版同一角色的来源和返回证据，特别是 27 号的 2533 首次入包、21 号在 22 返回后的完整状态、6 和 31 的服务返回。无新增记录时，比对其余同号交付段中已经独立开窗但未见连续取物的记录，按实际物品和任务标记查明断点。不得自行补足标记。正式入口关闭，冻结模块、战斗锁、玩家档和接续历史均未改动。可单独撤销本次文档更新。
