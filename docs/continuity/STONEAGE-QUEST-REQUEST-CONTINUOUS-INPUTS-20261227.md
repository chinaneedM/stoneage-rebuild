# 任务剧情 · 哪些开窗输入能对上连续交付

接续[178 份开窗记录](STONEAGE-QUEST-REQUEST-OPENING-INPUTS-20261227.md)。[#1428](https://github.com/chinaneedM/stoneage-rebuild/pull/1428) 合入 `b15465da624021160aaa2c8b9151815bc5e4d5c6`，树 `abed76d18e7889a0e27dd72a15d82b09a968b38c`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52067426669)通过 2,321 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52068755343)通过。本次对照原有 PC 端数值回执，没有新增服务结果。

**有物品入包的 87 份输入中，75 份位于多端点任务的中途。** 有些物品还要作为下一步的材料使用。只看背包里多了一件物品，会高估任务进度。

| 开窗位置 | 输入 | 入包 | 申请但未入包 | 未申请且状态变动 | 确认后无变化 | 服务未返 | 只有拒绝 | 未匹配 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 同号接取与交付各一段 | 25 | 7 | 0 | 1 | 0 | 5 | 0 | 12 |
| 多端点中的同号结束段 | 24 | 5 | 1 | 2 | 0 | 7 | 0 | 9 |
| 多端点中的中途段 | 129 | 75 | 0 | 0 | 2 | 0 | 1 | 51 |
| 合计 | 178 | 87 | 1 | 3 | 2 | 12 | 1 | 72 |

第一行从[28 对同号记录](STONEAGE-QUEST-REQUEST-PAIR-STATUS-20261226.md)中排除另测的三个队伍输入。后两行以该段是否声明写入同号结束位划分。中途的 129 份输入覆盖 [82 段](STONEAGE-QUEST-REQUEST-INTERMEDIATE-20261227.md)。按段统计时，可以有同段另一份不同前态的入包回执，所以此处的 75 份与按段统计的 77 段不能互相替代。

## 拿连续样本的最后一次交付来比较

按编号、脚本、段、组和首窗定位，再逐项比对交付前的物品编号和物理格位、进行位、完成位、等级、字段 17 和试验另给的字段 30。只在相同输入下核对回复序列和返回后的五项记录。相同只代表这一步可比，不会把两份独立样本接在一起。

| 来源 | 接交区间 | 交付前输入相符 | 交付前输入不同 |
| --- | ---: | ---: | ---: |
| [接取与交付各一段的同序样本](../../tools/stoneage_quest_request_pair_recovery.py) | 21 | 3 | 18 |
| 同表另列的接取前预置材料样本 | 9 | 1 | 8 |
| [多端点的已连通区间](../../tools/stoneage_quest_request_multiple_status.py) | 18 | 6 | 12 |
| 合计 | 48 | 10 | 38 |

48 个区间包含 29 个编号，最终交付对应 32 个开窗下标。10 个同输入区间均找到相同回复和五项后态，分别在下标 13、16、26、27、28、34、48、49、56、177。其中 26–28 是 17 号的三种材料交付选择，13 是 40 号的预置样本。34 和 49 没有申请发物。177 另有两个未入包的故障对照。这 10 处未增加连续样本数量，也没有证明材料来源或路线可达。

### 三处相同回复和五项后态掩盖了起点差异

| 编号与开窗下标 | 交付前的区别 | 共同观测 |
| --- | --- | --- |
| 2 · 48 | 原开窗指定字段 30 为 2，另一个连续样本为 4 | 均回复 4、1。第 5 格由 2414 换成 2415，完成位有 2 |
| 4 · 17 | 连续记录有进行 4，独立对照没有 | 均回复 4、1。满包保留全部 15 件 2417，新增完成位 4，2418 未入包 |
| 32 · 61 | 连续记录有进行 32，独立对照没有 | 均回复 32、4、1。第 5 格由 2603 换成 2606，完成位有 4、32 |

五项后态只含背包、进行位、完成位、等级和字段 17。字段 30 未存入后态。2 号这两份交付行全部相同，需向上查到分支的指定输入才能分辨。4、32 号的压缩行均只差 `decline`，表示记录是否另做拒绝对照。确认路径和拒绝对照必须分开。

## 尚未匹配的 72 份输入如何接续

- 17 份已有相同交付位置的连续结束记录，交付前输入不同。下标为 7–10、14、15、24、38、41、47、51、52、55、57–60。不要因未匹配就撤销其他输入的连续结果。
- 4 份属于[未连通的结束段](STONEAGE-QUEST-REQUEST-MULTIPLE-GAPS-20261227.md)，即 11、32、53、54。27 号需要 2533 的实际取得，21 号需要同一角色获得 2488，10、11 号仍需相应先后标记下的另一组选段。
- 51 份属于中途段，其中 45 份是 [28 号双件站点](STONEAGE-QUEST-REQUEST-STATION-INPUTS-20261227.md)。余下六份优先核对相同输入。下标 31 和 37 只见开窗，36 的对照多了完成 20，12 的对照为 30 级，39、40 属于 46 号同一段的不同组，已有可比的同组物品输入带额外完成位。

## 从返回状态反查缺失的起点

在这次主线的 87 份 REQUEST 数值文件中，逐层枚举名为 `post` 的字段。2,032 处中有 14 处与上述 72 份输入的五项状态相等，涉及 9 个下标。72 份起点只对应 37 种五项状态。此查找刻意忽略脚本与额外受控字段，目的是追查可能来源。没有显式 `post` 键的矩阵或摘要不在范围内。未命中不能推导出物品无法取得。

| 待核下标 | 相等位置数 | 回到原记录后能确认的范围 |
| --- | ---: | --- |
| 7、9 | 4 | [无编号样本](../../tools/stoneage_quest_request_unnumbered.py)分别从第 5 格的 2499、2500 换到 2502、2501，均已预置进行位。另两条消息只重复写入原进行位 |
| 8、10 | 2 | [消息发物](../../tools/stoneage_quest_request_message_credits.py)给 1 级、已进行 23 或 24 的角色在第 5 格补入 2414，未见该记录继续确认交付 |
| 11 | 1 | 2533 已预置，未选段，停在随机调用。这个 `post` 不能证明 2533 的取得或服务返回 |
| 31 | 1 | 取得 2486 后原记录下一步接取 20，未走这份开窗的第 3 段 |
| 32、36 | 2 | [消息对照](../../tools/stoneage_quest_request_message_flags.py)中一条带着 2488 转到另一段开窗，一条无窗重写进行 21。两条均未新增物品 |
| 47 | 4 | 2 号接取或保留的样本，指定的字段 30 为 1 或 8，仍不能补入指定值为 2 的输入 |

[23–26 号四条连续记录](../../tools/stoneage_quest_request_garuna.py)从 31 级出发。后半程均保留第 5 格的 2414 和已完成的 23 或 24，换物用第 6 格。即使物品编号相同，也不能接到上表 1 级、第 5 格的独立输入。

接续优先核查有新证据的同角色回复或服务返回。若未出现，沿尚未核对的原有记录核验 21、27、46 号与 23–26 号的材料来源和再次交谈，保留不同角色的等级、选择、格位和历史标记。保留 5 个接取段、12 个结束段缺口。冻结模块、正式入口、玩家档及战斗门禁不变。仅文档与接续入口变更，可一并回退。

## 复算

在仓库根目录用启用断言的 Python 执行。使用上面固定版本的只读工具。单端点同时核对原始回复行和带物理格位的记录。多端点从上一条返回取交付前状态。下标从零起算。

```python
from collections import Counter
import json
from tools import stoneage_quest_request_opening_outcomes as audit
from tools import stoneage_quest_request_pair_status as pairs
from tools import stoneage_quest_request_sites as sites
from tools import stoneage_quest_request_handoff_declines as histories
from tools import stoneage_quest_request_multiple_status as multi
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post

rows = audit.report()["entries"]
single = {r["number"]: r["accept"] for r in sites.site_report()["pairs"]}
owners = {r["number"]: r for r in multi.report()["entries"]}
roles = {}
for e in rows:
    n = e["number"]
    key = [e["script"], e["ordinal"]]
    if n in single:
        a = single[n]
        assert key == [a["path"], a["ordinal"]] and e["section"] == a["section_sha256"] and e["group"] == 1
        role = "pair"
    else:
        a, = (a for a in owners[n]["accepts"] if a["key"] == key)
        assert a["section"] == e["section"]
        role = "terminal" if n in a["flags"] else "middle"
    roles[e["index"]] = role
print(Counter((roles[e["index"]], e["status"]) for e in rows))

def physical(actor, slots):
    assert [x for _, x in slots] == list(actor.ids)
    return [[list(s) for s in slots], *_post(actor)[1:]]

def observations():
    original = dict(histories._routes(pairs.pairs.recovery))
    for item in pairs.report()["entries"]:
        kind, ev = item["status"], item["evidence"]
        if kind not in ("same_sequence", "materials_preloaded"):
            continue
        e, = (e for e in rows if e["number"] == item["number"])
        windows = ev.get("windows") or [[x["profile"], 0, 1] for x in ev["profiles"]]
        for name, start, end in windows:
            steps = pairs.pairs.recovery._plan(name).steps
            prev, step = steps[end-1:end+1]
            assert (prev.after, prev.post_slots) == (step.before, step.slots)
            raw = original[name][end]
            histories._offset(step, raw)
            assert start < end and _same(e["header"], [0, *raw["headers"][0]])
            assert _same(raw["selected"][0], [e["ordinal"], e["group"]])
            yield (kind, name, e, physical(step.before, step.slots), None,
                   list(step.replies), physical(step.after, step.post_slots))
    for n, blob, name, paths, trace, start, end in multi._windows(json.loads(multi._inputs())):
        w, = (x for x in owners[n]["windows"] if x["name"] == name)
        last = trace[end]
        i, j = last["selected"][0]
        assert w["blob"] == blob and w["interval"] == [start, end] and w["accept"] == [paths[end], i]
        e, = (e for e in rows if (e["number"], e["script"], e["ordinal"], e["group"]) == (n, paths[end], i, j))
        assert roles[e["index"]] == "terminal" and e["header"] == [0, *last["headers"][0]]
        field = int(name.split("-")[1]) if n == 2 else None
        yield "multiple", name, e, trace[end-1]["post"], field, last["replies"], last["post"]

matched, collisions, intervals = [], [], []
for kind, name, e, before, field, replies, after in observations():
    idx = e["index"]
    different = [k for k, x, y in zip(audit.FIELDS, [*before, field],
                 [*e["before"], e["field30"]], strict=True) if not _same(x, y)]
    same_result = [w for w in e["witnesses"] if _same(w["replies"], replies) and _same(w.get("post"), after)]
    intervals.append((kind, e["number"], idx, not different))
    if not different:
        assert len(same_result) == 1
        matched.append(idx)
    elif same_result:
        collisions.append((idx, name, different))
print(Counter((k, ok) for k, n, i, ok in intervals))
assert len(intervals) == 48 and len({n for _, n, _, _ in intervals}) == 29
assert sorted(matched) == [13, 16, 26, 27, 28, 34, 48, 49, 56, 177]
assert sorted(collisions) == [(17, "full_relay", ["now"]), (48, "field-4", ["field30"]), (61, "relay", ["now"])]
pending = {r["index"] for r in rows if r["status"] == "opening_only"}
endpoints = {i for _, _, i, _ in intervals}
assert len(endpoints) == 32 and len(pending & endpoints) == 17
assert sorted(endpoints - pending - set(matched)) == [17, 23, 45, 50, 61]
print(sorted(pending & endpoints), sorted(pending - endpoints))

two = audit.branches.load_report()["observations"]["2"]["routes"]
four = audit.sequence.load_report()["observation"]["entrance"]
relay = audit.relay.load_report()["observation"]
assert _same(two["4"][1], two["2"][1])
for run, trial in ((four["chains"]["full_relay"][2], four["controls"]["without-flag"]),
                   (relay["main"][1], relay["controls"]["1-missing-now"])):
    assert run["decline"] is True and trial["decline"] is False
    assert _same(run, dict(trial, decline=True))

from pathlib import Path
from tools.stoneage_quest_exchange_audit import git_blob
from tools import stoneage_quest_request_message_flags as flags

def posted(obj):
    if isinstance(obj, dict) and "post" in obj:
        yield obj["post"]
    if isinstance(obj, (list, dict)):
        for value in obj.values() if isinstance(obj, dict) else obj:
            yield from posted(value)

pins, seen = {}, Counter()
for file in sorted(Path("research/recovered").glob("STONEAGE-QUEST-REQUEST-*.json")):
    raw = file.read_bytes()
    pins[file.name] = git_blob(raw)
    seen.update(audit.serialize(v) for v in posted(json.loads(raw)))
assert audit.digest(pins) == "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
assert len(pins) == 87 and sum(seen.values()) == 2032
images = {i: audit.serialize(rows[i]["before"]) for i in pending}
assert len(set(images.values())) == 37
assert {i: seen[v] for i, v in images.items() if seen[v]} == {7:2, 8:1, 9:2, 10:1, 11:1, 31:1, 32:1, 36:1, 47:4}
effects = flags.report()["entries"]
assert [effects[i]["effect"] for i in (6, 18, 32, 56, 59)] == [
    "reasserted", "reasserted", "random_stop", "reasserted", "redirect"]
```
