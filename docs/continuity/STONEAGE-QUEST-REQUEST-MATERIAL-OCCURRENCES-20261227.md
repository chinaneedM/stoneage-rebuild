# 任务剧情 · 2488、2533、2534、2766、2767 从哪里进入背包

接续[独立交谈](STONEAGE-QUEST-REQUEST-MATERIAL-CONTACTS-20261227.md)。[#1442](https://github.com/chinaneedM/stoneage-rebuild/pull/1442) 合入 `14226c50f03d811c93440774b491d5d99ae1470d`，树 `7e55e7286bf07318332afcb9f4500f7a60de57ba`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52096756681)通过 2,540 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52098152124)通过。

## 可证的发放只有一处

对[接取与结束断点](STONEAGE-QUEST-REQUEST-ENDPOINT-CHECKS-20261227.md)中的 21、27 号，以及[材料核查](../../tools/stoneage_quest_request_material_gates.py)未见直接或随机发放的四种编号，逐值查仓库中 87 份 `STONEAGE-QUEST-REQUEST-*.json`。五种编号共出现在 6 份文件的 43 个整数位置。按 JSON 路径分列，同一物品在申请和后态里可以出现多次。

| 物品 | 扣物条款 | 输入向量 | 起步预置 | 申请 | 后态可见 | 实证入格 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2488 | 1 | 4 | 0 | 1 | 6 | 1 |
| 2533 | 1 | 2 | 2 | 0 | 3 | 0 |
| 2534 | 1 | 1 | 2 | 0 | 4 | 0 |
| 2766 | 2 | 7 | 0 | 0 | 0 | 0 |
| 2767 | 1 | 1 | 4 | 0 | 0 | 0 |

前五列按字面位置计数。最后一列追溯同一试验的前态、申请、实际格号和后态，不能再加到前五列中。这里的零只说明这批数值记录的范围。省略物品编号的摘要、服务未返、字符串、未归档途径和其他版本均不能据此排除。

## 21 号的 2488

[分支试验](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)的 `later` 以进行 21、完成 20 和 22、1 级空包起步。第 0 步在 `event20_6` 的第 5 格取得 2488。第 1 步在 `event20_1` 原样返回，正好对应开窗 30。第 2 步在 `event20_2` 扣掉 2488，同格放入 2489 并写完成 21。开窗 32 从只完成 20 的状态开始，开窗 37 则只有完成 22 的标志。这两条不能沿用上述结果。

[消息对照](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)下标 59 与开窗 32 的五项输入及窗口头 `[0,12,235]` 一致，脚本分别是 `event20_4` 与 `event20_2`。下标 62 的输入与开窗 30 一致，未开窗，只重新写入进行 21。下标 59–62 都带着 2488 起步，连同 `later` 两处可见的后态，共计六处。

## 27、46 号

- **2533** 在 `finish27`、`finish_active` 起步时都在第 5 格。两份记录均为 30 级，扣 2533 后同格放入 2527。开窗 11 是 1 级。消息下标 32 的起始状态与开窗 11 相同，但在另一个脚本停于 `_rand`。下标 31–33 都没有申请发物。
- **2534** 在 `exchange27` 和 `exchange_both` 的第 5 格从起步留到最后。两组第二步都把 2535 放入第 6 格，后者先扣的是该格的 2536。扣物条款下标 149 列出 2534 和 2536，不能按列出的顺序推算实际扣物。
- **2766** 的七个输入来自[消息开窗](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-OPENINGS-20261226.json)的输入下标 202、203、206–208 和[无编号开窗](../../research/recovered/STONEAGE-QUEST-REQUEST-MINUS-OPENINGS-20261226.json)的输入下标 222、223。展开对照后，后两项实际在扫描下标 227、228，都只给出窗口。另两处是[扣物条款](../../research/recovered/STONEAGE-QUEST-REQUEST-DEBIT-OPERANDS-20261226.json)下标 278、279。
- **2767** 的四份预置都从第 5 格扣除，只有两份放入 2769。两份交换故障也同时扣去第 6 格的 2768。[开窗 39](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json)虽预置双件，完成位与这些试验不同。

## 物品表和商店清单

五种编号在[物品索引第 2 分片](../../research/recovered/item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json)中各有一行，`itemset.txt` 与 `itemset0710.txt` 的对应整行摘要分别相同。另将[库存表](../../research/recovered/STONEAGE-ITEM05-MIXED25-SHOP-STOCK-AND-ITEMSET-RECONCILIATION-R1.json)的 224 份参数逐一展开，含区间两端在内共 2,385 个位置，未命中这五种编号。此项只核对这张库存表，未覆盖战斗掉落、限购或其他来源。不能因为有物品定义就补出购买途径。

## 复算

在仓库根目录以工作流的 Python 环境执行，保留断言。校验全体文件的 Git 对象清单以及 43 处命中的文件名、路径和编号。两张输出矩阵按上表物品顺序。第一张为前五列，第二张只算分支试验，依次为预置、入格、扣预置、扣本组前步所得、末态持有。消息对照、无编号开窗、物品表和商店清单独立核对。

```python
from collections import Counter, defaultdict
from pathlib import Path
import json
from tools.stoneage_quest_exchange_audit import git_blob
from tools.stoneage_quest_request_probe import digest
from tools import stoneage_quest_request_material_history as history

wanted = (2488, 2533, 2534, 2766, 2767)
prefix = "STONEAGE-QUEST-REQUEST-"
columns = ("rows", "inputs", "ids", "requested", "post")
counts, files, pins, addresses = defaultdict(Counter), {}, {}, []

def numbers(node, path=()):
    if type(node) is int and node in wanted:
        yield path, node
    if type(node) in (dict, list):
        for key, child in (node.items() if type(node) is dict else enumerate(node)):
            yield from numbers(child, (*path, key))

for f in sorted(Path("research/recovered").glob(prefix + "*.json")):
    raw = f.read_bytes()
    pins[f.name] = git_blob(raw)
    doc = json.loads(raw)
    for p, item in numbers(doc):
        column = next(k for k in reversed(p) if type(k) is str)
        assert column in columns
        counts[item][column] += 1
        addresses.append((f.name, p, item))
        files[f.name] = doc
assert len(pins) == 87 and digest(pins) == "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
assert len(files) == 6 and len(addresses) == 43 and digest(addresses) == "9f3b9ca970ac52ddeb716093d455d133b327a8c9d26434a461c186f99d36a31f"
matrix = [[counts[n][k] for k in columns] for n in wanted]
assert matrix == [[1,4,0,1,6], [1,2,2,0,3], [1,1,2,0,4], [2,7,0,0,0], [1,1,4,0,0]]
print(matrix)

# Recheck all selected slots against earlier states in each numeric trial.
d = files[history.split.NAME]
ledger = defaultdict(Counter)
for tag, start, order, _, fault in d["cases"]:
    rows = d["observations"][tag]
    if not (set(start["ids"]) & set(wanted) or tag == "later"):
        continue
    assert len(rows) == len(order)
    bag = {s: (v, -1) for s, v in enumerate(start["ids"], 5)}
    for v in start["ids"]:
        ledger[v]["start"] += 1
    for step, row in enumerate(rows):
        assert row["stop"] == "return"
        removed, inserted = history._moves(bag, step, row, fault)
        for slot, v, origin in removed:
            ledger[v]["input_debit" if origin < 0 else "grant_debit"] += 1
        for slot, v in inserted:
            ledger[v]["credit"] += 1
    for v, _ in bag.values():
        ledger[v]["held"] += 1
keys = ("start", "credit", "input_debit", "grant_debit", "held")
balance = [[ledger[n][k] for k in keys] for n in wanted]
assert balance == [[0,1,0,1,0], [2,0,2,0,0], [2,0,0,0,2], [0]*5, [4,0,4,0,0]]
print(balance)

flags = files[history.flags.NAME]
cases = list(history.flags._cases(history.flags._targets(), flags["inputs"]))
saved = flags["observations"]
assert len(cases) == len(saved)
controls = []
for i, ((key, mode, state, party), r) in enumerate(zip(cases, saved, strict=True)):
    if not set(state.ids) & set(wanted):
        continue
    before = history._post(state)
    assert not r["requested"] and not r["inserted"] and r["post"][0] == before[0]
    controls.append((i, key, mode, before, r["post"]))
assert [c[0] for c in controls] == [31,32,33,59,60,61,62]
windows = {r["index"]: r for r in history.windows.report()["entries"]}
def physical(k):
    return windows[k]["before"]
later = d["observations"]["later"]
assert controls[1][3] == physical(11)
assert controls[3][3] == physical(32)
assert controls[-1][3] == later[0]["post"] == later[1]["post"] == physical(30)
assert later[0]["post"] != physical(32)
print([(i, key, mode) for i, key, mode, _, _ in controls])
assert saved[32]["stop"] == "_rand" and controls[1][1][0] != windows[11]["script"]
assert saved[59]["header"] == windows[32]["header"] and controls[3][1][0] != windows[32]["script"]
assert saved[62]["header"] is None and saved[62]["ops"] == [["take", 21]]
assert saved[62]["stop"] == "return" and controls[-1][3] == controls[-1][4]
assert all(windows[i]["field30"] is None for i in (11,12,30,32,37,39))
assert windows[30]["status"] == "unchanged"
assert all(windows[i]["status"] == "opening_only" for i in (11,12,32,37,39))
assert later[2]["post"] == [[[5,2489]], [], [20,21,22], 1,20]

from tools import stoneage_quest_request_collection_sources as source
from tools import stoneage_quest_request_minus_openings as minus
from tools.stoneage_quest_exchange_sites import _load

m = files[minus.NAME]
keys = minus._keys(minus._targets())
trials = [(i, key, mode) for i, (key, mode, start, word) in
          enumerate(minus._cases(keys, m["inputs"])) if 2766 in start.ids]
assert trials == [(227, keys[222], "standard"), (228, keys[223], "standard")]
assert [s[2] for s in m["scans"][227:229]] == [[0,12,235], [0,12,235]]

shard = source.index.SHARD
assert source.index.PINS[shard] == "b91bc8335db508998f4595144ce371979ea8c849"
table = _load(shard, source.index.PINS[shard])
for name, key in (("itemset.txt", "source_itemset_rows_sha256_provenance"),
                  ("itemset0710.txt", "source_itemset0710_rows_sha256_provenance")):
    assert table[key] == source.ITEM_TABLES[name][1]
rows = [row for row in table["rows"] if row[0] in wanted]
assert sorted(row[0] for row in rows) == list(wanted)
assert all(a == b and len(a) == 64 for _, a, b, *_ in rows)
assert source.STOCK == "27f353ce83fe8b8c5f89da633f7456c666d448b4"
shop = _load(source.stock.REPORT.name, source.STOCK)
args = shop["ordered_argument_tokens"]
catalogue = [item for rec in args.values() for _, item, _ in source.stock.occurrences(rec["tokens"])]
assert shop["source_archive_sha256"] == source.CARRIER
assert len(args) == 224 and len(catalogue) == 2385 and not set(wanted).intersection(catalogue)
print(len(rows), len(args), len(catalogue))
```

本次仅增加可复算的核查记录和接续位置。开窗表维持 93 返、12 停、1 拒、72 待核，未增补 5 个接取段和 12 个结束段的连续关系。未执行客户端、加载私人素材、改写玩家档、修改冻结模块或开启正式入口。回退只需撤回本次两处文档改动。

下一步检查 6、31 号结束段的服务停点。按试验位置查明最后可证的输入、分支和现有返回字段，区分选择拒绝、服务未返回及仅保留摘要的记录。优先查新增来源，避免重复统计相同的 16 种往返输入。
