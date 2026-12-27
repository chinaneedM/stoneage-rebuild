# 任务剧情 · 开窗 7–10 与 2414 的格位来源

接续[待核开窗后态](STONEAGE-QUEST-REQUEST-POST-MATCHES-20261227.md)。[#1446](https://github.com/chinaneedM/stoneage-rebuild/pull/1446) 合入 `eb7445bf58dec292242f58d41ebe04081e4da12f`，树 `911839040ca6253bc44dd752d2b34b8ffc3d76a0`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52102650387)通过 2,579 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52103750062)通过。

**2414 在 215 处后态的 240 个格位出现，当步确实放入 53 件。** 四个目标开窗仍缺同输入回复。两处交付的对照只差等级，另两处还差格位和完成位。另查到四组两步试验在开始时单独给了 3,000，不能把它们接到余额为 99 的旧记录上。

## 从四个开窗回查

对照范围为[待核后态](STONEAGE-QUEST-REQUEST-POST-MATCHES-20261227.md)、[已归档回复](../../tools/stoneage_quest_request_reply_gaps.py)与[物品交接](STONEAGE-QUEST-REQUEST-MATERIAL-CONTACTS-20261227.md)。下标、段号、试验号从 0 起算。表中的差异是实测输入之间的差别，未证明这些差异一定改变回复。

| 开窗下标 | 任务号 | 独立试验中与开窗一样的后态 | 同段有回复时的输入 |
| --- | ---: | --- | --- |
| 7 | 25 | 第 5 格用 2499 换入 2502，另有一次原已持有 | 4 处均为 31 级，完成 23 或 24，第 5 格 2414、第 6 格 2502 |
| 8 | 23 | 空包第 5 格放入 2414 | 2 处只有等级不同，均为 31 级 |
| 9 | 26 | 第 5 格用 2500 换入 2501，另有一次原已持有 | 4 处均为 31 级，完成 23 或 24，第 5 格 2414、第 6 格 2501 |
| 10 | 24 | 空包第 5 格放入 2414 | 2 处只有等级不同，均为 31 级 |

四个目标输入均为 1 级，没有完成位。下标 7、9 各有两处普通交付和两处故障对照。故障发生时已清掉第 6 格并写入完成位，不能用未入格推断整步撤销。四个换物或发物位置和对应开窗都分属独立试验。

## 把 2414 的每一次出现归回格位

统计 87 份任务数值回执中明确写作 `post` 的 2,032 处状态。按文件、父行地址和物理格号分辨位置。每行只在当前一步的 `inserted` 含该格，且 `requested` 与该格物品相符时计作新放入。起步已有、同组先前发放以及中途整体换包另计。各列是后态格位出现次数，包含同一格在后续接触中被反复看见的情况。

| 来源 | 起步已有 | 同组先前放入 | 中途换包 | 当步放入 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [2、6 号分支](../../research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json) | 6 | 12 | 0 | 21 | 39 |
| [23–26 号四组路线与对照](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-20261225.json) | 24 | 16 | 0 | 4 | 44 |
| [独立消费试验](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-COST-20261225.json) | 28 | 0 | 0 | 6 | 34 |
| [消息发物](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-CREDITS-20261226.json) | 6 | 0 | 0 | 4 | 10 |
| [消息标志](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json) | 9 | 0 | 0 | 0 | 9 |
| [转交试验](../../research/recovered/STONEAGE-QUEST-REQUEST-ROUTES-20261225.json) | 50 | 0 | 6 | 0 | 56 |
| [转向与重访](../../research/recovered/STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.json) | 10 | 18 | 2 | 18 | 48 |
| 合计 | 133 | 46 | 8 | 53 | 240 |

- 6 号的 `offers` 三处没有申请或插入字段，共 6 格。1 件和 3 件是单独预置。2 件沿用同一组前次放入的物品。只筛同时有申请与插入字段的记录会漏掉这 6 格。
- 转交试验中的 6 次干预均在第 2 次回复前重建背包。尽管第 5 格前后都显示 2414，仍按[实际换包](../../tools/stoneage_quest_request_probe.py)处理。另两次为 23、24 号各自的 `arrives`。
- 之前的 172 个位置中有 26 件 2414 新放入。扩展到全目录后另有 2、6 号分支 21 件和独立消费 6 件。合计 53 件，不能把原来的 26 件再加一次。

## 申请次数和实际放入件数

| 物品 | 含该物的后态行 | 后态格位 | 申请件数 | 实际入格 | 申请未入格 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2414 | 215 | 240 | 67 | 53 | 14 |
| 2499、2500 各 | 6 | 6 | 7 | 5 | 2 |
| 2501、2502 各 | 6 | 6 | 5 | 3 | 2 |
| 2503、2504 各 | 34 | 35 | 12 | 8 | 4 |
| 2506 | 4 | 4 | 4 | 4 | 0 |

八个编号共 114 处申请、119 件，其中 84 处实际放入 89 件，5 处同一步放入两件 2414。30 件申请没有入格。114 处按整行内容只有 93 种记录，其中 78 种只出现一次、9 种出现两次、6 种出现三次。摘要相同仍须保留各自试验的地址。不可据此估算实际发放率或推断单一角色累计获得 89 件。

## 余额能否接续

[独立消费](../../tools/stoneage_quest_request_garuna_cost.py)含 40 次单独试验和 4 组两步试验。四条 23–26 号路线的末态都能匹配两步试验的角色五项，但原余额 99，与独立给定的 3,000 相差 2,901。

| 任务组合 | 同五项且余额也为 99 的单独试验 | 与两步试验首行内容相同的单独试验 | 另有五项后态相同的单独试验 |
| --- | --- | --- | --- |
| 23 → 25 | 无 | 无 | 无 |
| 23 → 26 | 20 | 22、29 | 23 |
| 24 → 25 | 30 | 32、39 | 33 |
| 24 → 26 | 无 | 无 | 无 |

第 20、30 次均无扣款，未放入缺件。四组两步试验首步都扣 3,000 到零，次步均有 `deletion_flags=[0]`、`cleared=[]`，原第 5–7 格仍保留，第 8 格放入 2506。单独试验 27、37 的第 7 格已经有相同编号，再向第 8 格放一件，只计一件新入。另有 8 处扣款后未入格，分别为 4、5、14、15、24、25、34、35。未验证原客户端的钱包、存档或回滚。

## 复算与回退

在仓库根目录运行以下 Python，保留断言。按原版本核对目录及 240 个格位的归属。首行输出按编号、后态行数、格数、入格件数、未入格件数排列。每个位置沿用原回执的脚本与试验边界。

<details>
<summary>展开格位和独立资金复算</summary>

```python
from collections import Counter, defaultdict
import json
from tools import stoneage_quest_request_post_matches as audit
from tools import stoneage_quest_request_material_contacts as contacts
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_garuna_cost as cost
from tools.stoneage_quest_request_probe import digest

parts = (2414, 2499, 2500, 2501, 2502, 2503, 2504, 2506)
pins, records, visible, issued = {}, [], Counter(), Counter()
seen, bundles = Counter(), defaultdict(list)
for f in sorted((audit.ROOT / audit.REC).glob("STONEAGE-QUEST-REQUEST-*.json")):
    raw = f.read_bytes()
    pins[f.name] = audit.git_blob(raw)
    for path, r in audit._parents(json.loads(raw, object_pairs_hook=audit._unique)):
        if not r["post"]:
            continue
        bag = dict(r["post"][0])
        req, ins = r.get("requested", []), r.get("inserted", [])
        visible.update(i for i in bag.values() if i in parts)
        seen.update(set(bag.values()).intersection(parts))
        if set(req).intersection(parts):
            assert r["stop"] == "return" and set(req) <= set(parts)
            assert len(set(ins)) == len(ins) and (not ins or len(req) == len(ins))
            assert all(bag[slot] == item for slot, item in zip(ins, req))
            issued.update((item, bool(ins)) for item in req)
            bundles[digest(r)].append((f.name, path))
        if 2414 in bag.values():
            records.append((f.name, path, r))

assert len(pins) == 87 and digest(pins) == "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
print([(i, seen[i], visible[i], issued[i, True], issued[i, False]) for i in parts])
print(Counter(map(len, bundles.values())))

# Reuse the position-bound history for the previously reviewed trials.
owners = {}
for sample in contacts.report()["samples"]:
    for step in sample["contacts"]:
        for slot, role, at in step.get("held_2414", []):
            if role == "grant":
                role = "new" if at == step["step"] else "earlier"
            key = step["source"], tuple(step["position"]), slot
            assert key not in owners
            owners[key] = role

branch = audit.branch.load_report()["observations"]
checks = {c.tag: c for c in routes.transfer.checks()}
trials = list(cost.inputs())
flags = audit.flags
doc = json.loads((audit.ROOT/audit.REC/flags.NAME).read_bytes())
messages = list(flags._cases(flags._targets(), doc["inputs"]))

def previous(name, path, slot, r):
    if name == flags.NAME:
        assert messages[path[1]][2].ids[slot-5] == 2414
    elif name == routes.NAME:
        assert path[1] == "transfer" and slot == 5 and slot not in r["cleared"]
        if path[2] == "controls":
            c = checks[path[3]]
            assert c.start.ids[0] == 2414
            if c.drift:
                assert c.drift[0] <= len(r["replies"]) and c.drift[1][0] == 2414
                return "replacement"
        else:
            assert path[2] in ("main", "numbered_message") and routes.transfer.A.ids == (2414,)
    elif name == cost.NAME:
        if path[1] == "trials":
            assert trials[path[2]][3][slot-5] == 2414
        else:
            a, b = cost.base.CASES[path[2]]
            assert path[1] == "links" and slot == 5 and cost.base.states(a, b)[-1].ids[0] == 2414
    elif name == audit.branch.NAME:
        if path[1] == "cross":
            prior = branch["cross"][path[2]]["rows"][:path[-1]]
        elif path[2:] in (("held",), ("offers", "2")):
            prior = branch["6"]["route"] + ([branch["6"]["held"]] if path[2] == "offers" else [])
        elif path[2] == "offers":
            assert path[-1] in ("1", "3") and 5 <= slot < 5 + int(path[-1])
            return "input"
        else:
            actor, = [a for k, _, a, *_ in audit.branch.controls(int(path[1])) if k == path[-1]]
            assert actor.ids[slot-5] == 2414
            return "input"
        assert slot not in r.get("cleared", []) and dict(prior[-1]["post"][0])[slot] == 2414
        assert any(slot in step["inserted"] and dict(step["post"][0])[slot] == 2414 for step in prior)
        return "earlier"
    else:
        raise ValueError((name, path, slot))
    return "input"

by_file = defaultdict(Counter)
addresses = []
for name, path, r in records:
    for slot, item in r["post"][0]:
        if item != 2414:
            continue
        key = name, path, slot
        new = slot in r.get("inserted", [])
        role = owners.pop(key, None)
        if role is None:
            role = "new" if new else previous(name, path, slot, r)
        assert (role == "new") == new
        by_file[name][role] += 1
        addresses.append([*key, role])
assert not owners and len(records) == 215 and len(addresses) == 240
assert digest(addresses) == "9c39ad7e39cd97424202ccd438ec9f435640ec03a3db34f12e30831d04a2bbdc"
print(dict(by_file), sum(by_file.values(), Counter()), digest(addresses))
d = cost.load_report()
o = d["observation"]
source = cost.base.load_report()
assert source['controlled_balance'] == 99
for i,(a,b) in enumerate(cost.base.CASES):
    done = source["observations"]["routes"][f"{a}-{b}"][-1]["post"]
    buy, swap = o["links"][i]
    candidates = [j for j,(k,tag,gold,ids,flags) in enumerate(d["inputs"])
                  if done == [[list(t) for t in enumerate(ids,5)], [],flags,31,20]]
    exact = [j for j in candidates if o["trials"][j] == buy]
    post = [j for j in candidates if o["trials"][j]["post"]==buy["post"]]
    matches = [j for j in candidates if d["inputs"][j][2]==source["controlled_balance"]]
    print((a,b), matches, exact, post)
    assert buy["post"][0][:2]==done[0] and buy["post"][1:]==done[1:]
    assert swap["post"][0] == buy["post"][0]+[[8,2506]] and swap["cleared"] == []
    assert swap["deletion_flags"] == [0] and buy["prices"]==[3000] and buy["writes"]==[0]
    assert all(not o["trials"][j]["writes"] and not o["trials"][j]["inserted"] for j in matches)
print([i for i,t in enumerate(o['trials']) if t['writes'] and not t['inserted']])
for j in [27,37]:
    t = o['trials'][j]
    assert t['inserted'] == [8] and t['post'][0][-2][1] == t['post'][0][-1][1]
```

</details>

本次只增加核验说明并移动当前接续链接。复算通过，来源、试验地址和原始数值不变。撤回本次文档变更即可回退，无存档迁移。178 个开窗仍为 93 返、12 停、1 拒、72 待核，5 个接取段与 12 个结束段仍缺连续记录，正式入口和冻结模块不变。

后续优先核对剩余 45 个站点输入。它们在上述显式后态中均未命中。可在另存的站点矩阵与重访摘要里逐个检查实际格位和回复归属，尤其注意同一位置可能被两个开窗引用。只认同一试验内可核对的连续记录。
