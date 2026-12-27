# 任务剧情 · 47 处发放不全的记录能否接上补领

接续[接取与结束断点](STONEAGE-QUEST-REQUEST-ENDPOINT-CHECKS-20261227.md)。[#1439](https://github.com/chinaneedM/stoneage-rebuild/pull/1439) 合入 `5504d4fd351178d0d8fc02b7ff911454e65ab6b4`，树 `cb41d8484075615dbcfaa6ad2b615bb8a93e6752`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52092323048)通过 2,509 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52093732954)通过。

## 结论

[46 处发放故障和 1 处容量不足](STONEAGE-QUEST-REQUEST-REPLY-VARIANTS-20261227.md)留下 17 种五项后态。**所查 47 处都没有在原试验中记录下一次交谈。** 只能说这些试验没有验证补领。无法据此判断角色以后能否补领。

- 14 处位于预置物品试验的第二次接触，每组到此为止。4 处位于各自只有一次接触的独立分支。2 处 42 号故障分别只有一次接触。其余 27 处来自单独给定初态的对照，字典排列没有时间顺序。
- 以文件和原始位置排除这 47 处本身，再对 87 个固定数值文件里的 2,032 个显式 `post` 搜索。另有 4 处后态相同，分属下表的 3 个下标。搜索不包含只保留摘要、没有显式后态的条目。
- 反过来查找同状态的输入，在 425 个回复来源位置中匹配 3 处。95 个材料历史步骤中匹配 2 处，均与前述位置重合。另核对 85 份材料比较、178 份开窗和 117 对重访的两次输入，均未命中。这些范围彼此重叠，不能累加为独立试验数。

| 原开窗下标与任务号 | 后态相同的其他位置 | 另有相同输入的接触 | 证据边界 |
| --- | --- | --- | --- |
| 39 · 46 号 | `from39[0]` | `from39[1]`、`via_aux[0]` | 故障先扣 2767 和 2768，未给 2769。另一条路线刚接 46，随后选第 1 段第 2 组得到 2769。故障原位选第 1 组。另给进行 46 的试验先取得 2768。三条历史分开 |
| 47 · 2 号 | `delivery_2_factory`、`delivery_2_insert` | 未找到 | 字段 30 为 1 的故障原有 2415，申请 2414。另两处字段为 2，原有 2414，申请 2415。脚本和交换方向都不同，失败后均为空包且完成 2 |
| 58 · 42 号 | `missing-2735` | 同左 | [独立缺件试验](../../tools/stoneage_quest_request_interlock_damage.py)从空包、完成 4、41、42、字段 17 为 22 开始，选第 2 段第 1 组，答 4 后返回，无发物或其他写入。不能把它追加到创建或插入故障之后 |

下标 15 的 18 号试验包括首件失败、次件失败和单空格三种后态。三个状态均未在上述其他输入中命中。41 号的两个补领链有完整前序，故障发生在这批 47 处之外。两条链最终都能正常交到 42 号，不能用来代替 42 号自己的发放故障。

## 复算

在仓库根目录使用与任务工作流相同的 Python 环境，保留断言。代码按格号和物品、进行位、完成位、等级、字段 17 逐值比较，只把结果用作查找线索。字段 30 未保存在这五项后态中。实际归属还需比较同一试验的组、脚本、顺序和位置。

```python
from collections import Counter, defaultdict
from pathlib import Path
import json
from tools import stoneage_quest_request_reply_variants as audit
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_delivery_revisits as revisits
from tools.stoneage_quest_exchange_audit import git_blob

src = audit.sources
key = audit.serialize
origins, states, loc = {}, defaultdict(list), {}
for row in audit.report()["entries"]:
    for c in row["positions"]:
        if c["category"] != "fault" and c.get("ordinary_status") != "one_free_slot":
            continue
        ref = audit._key(c)
        assert ref not in origins
        origins[ref] = c
        states[key(c["post"])].append(row["index"])
assert len(origins) == 47 and len(states) == 17

# Keep both file identity and the full path of every explicit post.
def posts(value, position=()):
    if isinstance(value, dict) and "post" in value:
        yield position, value
    if isinstance(value, (dict, list)):
        for k, child in (value.items() if isinstance(value, dict) else enumerate(value)):
            yield from posts(child, (*position, k))

pins, found, post_count = {}, set(), 0
for f in sorted(Path("research/recovered").glob("STONEAGE-QUEST-REQUEST-*.json")):
    raw = f.read_bytes()
    pins[f.name] = git_blob(raw)
    content = json.loads(raw)
    for p, item in posts(content):
        post_count += 1
        state = key(item["post"])
        ref = f.name, p
        if ref in origins:
            assert pins[f.name] == origins[ref]["blob"]
            assert audit.digest(item) == origins[ref]["trace"]
            found.add(ref)
            if f.name == src.supplied.NAME:
                assert p[0] == "trials" and p[3:] == (1, "result")
                assert len(content["trials"][p[1]][p[2]]) == 2
        elif state in states:
            loc[ref] = set(states[state])
assert len(pins) == 87 and post_count == 2032 and found == set(origins)
assert audit.digest(pins) == "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
extra = {(src.divergent.NAME, ("observations", "from39", 0)): {39},
         (src.routes.NAME, ("observation", "interlock", "controls", "missing-2735")): {58}}
for kind in ("factory", "insert"):
    extra[src.branches.NAME, ("observations", "2", "controls", "delivery_2_" + kind)] = {47}
assert loc == extra

def matches(samples, count):
    inspected = 0
    seen = set()
    for name, pos, before in samples:
        inspected += 1
        if key(before) in states:
            seen.add((name, tuple(pos)))
    assert inspected == count
    return seen

contacts = matches(((m.NAME, p, b) for _, m, p, b, *_ in src.observations()), 425)
routes = history.report()
other = matches(((h["source"], s["position"], s["before"])
                 for h in routes["histories"] for s in h["steps"]), 95)
split = {(src.divergent.NAME, ("observations", "from39", 1)),
         (src.divergent.NAME, ("observations", "via_aux", 0))}
idle = (src.routes.NAME, ("observation", "interlock", "controls", "missing-2735"))
assert other == split and contacts == split | {idle}
assert not matches(((c["source"], c["position"], c["before"]) for c in routes["comparisons"]), 85)
assert not matches((("open", [e["index"]], e["before"])
                    for e in audit.gaps.outcomes.report()["entries"]), 178)
pairs = revisits.report()["entries"]
assert all(p["first"]["stop"] == "return" for p in pairs)
assert not matches(((p["key"], [i], inp) for p in pairs
                    for i, inp in enumerate((p["before"], p["first"]["post"]))), 234)

# A list boundary can identify a last contact. An adjacent dictionary
# member cannot prove continuity. Interlock control groups are explicit.
groups = {c.tag: [t.tag for t in group]
          for group in src.routes.interlock.checks() for c in group}
assert all(groups[tag] == [tag] for tag in ("42-factory", "42-insert", "missing-2735"))
div = src.divergent.load_report()["observations"]
assert all(len(div[k]) == 1 for k in ("swap_factory", "swap_insert", "end_factory", "end_insert"))
endpoints = Counter(name for name, _ in origins)
assert [endpoints[m.NAME] for m in (src.supplied, src.divergent, src.routes)] == [14, 4, 2]
remaining = [p for name, p in origins if name not in (src.supplied.NAME, src.divergent.NAME, src.routes.NAME)]
assert len(remaining) == 27 and all("controls" in p for p in remaining)
assert audit._same(div["from39"][0]["post"], div["swap_factory"][0]["post"])
assert div["from39"][1]["selected"][0] == [1, 2] and div["swap_factory"][0]["selected"][0] == [1, 1]
calls = src.routes.load_report()["observation"]["interlock"]["controls"]
assert calls["missing-2735"]["changes"] == [] and calls["missing-2735"]["requested"] == []
assert all(audit._same(calls["missing-2735"]["post"], calls["42-"+k]["post"])
           for k in ("factory", "insert"))
print(len(states), len(loc), len(contacts | other))
```

复算输出 `17 4 3`，依次为不同五项后态数、其他同后态位置数、去重后的同输入位置数。本文只记录复核结论和方法。没有新增玩法、服务返回或存档写入，未改原始回执。回退可撤回本页和接续指针。

## 接续

原表仍为 178 份开窗，93 返、12 停、1 拒、72 待核。5 个接取段和 12 个结束段仍缺同一角色的连续证据。下一步优先核对已有物品来源与交付回执的前后关系，先查 23–26 号的 2414、2499、2500、2501、2502 和 46 号的 2767–2769。分别标明初态预置、原格沿用、实际插入与独立重访。已有相同后态的分支只作对照。保持玩家档、正式入口、冻结模块和战斗门禁不变。
