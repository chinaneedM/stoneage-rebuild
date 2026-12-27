# 任务剧情 · 四处缺同段回复的开窗，物品与标志何时同时存在

接续[待核开窗后态反查](STONEAGE-QUEST-REQUEST-POST-MATCHES-20261227.md)。范围为[前次缺口表](STONEAGE-QUEST-REQUEST-REPLY-GAPS-20261227.md)中同脚本有记录、同选段缺回复的 4 处。下标从 0 起算。结论限于这些回执和固定摘要能验证的接触前后状态，不能推断未记录的中间状态或其他路线是否可达。

## 先排除同号数字

87 份归档中，按整数值遍历数组和对象值，排除键名与字符串。在 7 份文件共遇到 100 处。下表每个数字都是出现次数，同一物品留在包中可被多次观察。

| 编号 | 输入 | 扣物条款 | 申请 | 后态中的物品 | 地图字段 | 合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2419 | 2 | 2 | 14 | 26 | 6 | 50 |
| 2420 | 2 | 2 | 12 | 16 | 1 | 33 |
| 2486 | 1 | 2 | 1 | 1 | 0 | 5 |
| 2488 | 4 | 1 | 1 | 6 | 0 | 12 |

[通道试验](../../research/recovered/STONEAGE-QUEST-REQUEST-CORRIDOR-20261225.json)有六个 `placements` 与一个 `last_warp` 同号。[扣物条款](../../research/recovered/STONEAGE-QUEST-REQUEST-DEBIT-OPERANDS-20261226.json)第 364–367 行列出 2419、2420 各两次，数量均未写明。申请也不能直接当成入格。[四站试验](../../research/recovered/STONEAGE-QUEST-REQUEST-QUARTET-20261226.json)中，12 处申请 2419，10 处实际插入。10 处申请 2420，8 处实际插入。两次在第一件失败，两次在第二件失败后只留下第一件。

## 同首窗为何没有同段回复

[开窗表](../../research/recovered/STONEAGE-QUEST-REQUEST-ACCEPT-OPENINGS-20261226.json)下标 52、54 的选段和扫描序列相同，53、55 的也相同。四处首窗均为 `[0,12,235]`。脚本和输入仍须逐一核对。

| 目标 | 目标段需要同时存在 | 同脚本位置 | 有回复 | 同首窗 | 同首窗实际选择 |
| --- | --- | ---: | ---: | ---: | --- |
| 53，10 号第 1 段 | 持 2419，已完成 12 | 24 | 22 | 8 | 均为第 0 段第 1 组 |
| 54，11 号第 0 段 | 持 2420，进行 11，已完成 10 | 20 | 18 | 8 | 均为第 1 段第 1 组 |

两边各有 1 处无回复返回、1 处停于 `_rand`。各 8 处同首窗都回复 `[4,1]`，6 处插入替换物品，创建和插入各一处故障。故障对照也已清掉旧物并写入完成位。[另一组路线](../../research/recovered/STONEAGE-QUEST-REQUEST-ROUTES-20261225.json)的 `priority-12`、`priority-12-reissue` 都得到两件物品，但缺完成 10、12。`priority-done-12` 虽已完成 12，包内只有 2736。全部 2,032 个显式后态都未满足表中任一组合。

## 逐格复查 696 种重试历史

[空位试验](../../tools/stoneage_quest_request_quartet_capacity.py)按既有 `TRACE` 校验格位投影。696 组里，14 组从第 9 站开始，17 组只到第 12 站，其余 665 组走 12 → 11 → 10 → 9。逐步记录 2,691 次接触，连同每组起点共 3,387 个状态位置，按角色五项和实际格位去重为 2,737 种。它们是摘要约束下的复算，不增加原始样本数。

- 发放后 2419 在较小格，2420 在较大格。覆盖第 5–19 格中全部 105 种两格组合。
- 先到 11 号，2420 在原格换成 1052，进行 11 消失，完成 11 出现。此时还没有完成 10。
- 再到 10 号，2419 在原格换成 2421，完成 10、12 出现。此时已没有 2419。所有起点和后态仍无表中任一组合。
- 两站各有 665 个输入位置，但按格位和角色状态各只有 560 种。初始占用 14 的 106 种重试，与占用 15 再空出第 19 格的对应试验逐步相同，其中 105 对经过两站。
- `(13, ())`、`(14, (18,))`、`(15, (18, 19))` 三组终态相同。第一组只复查第 9 站，后两组各走四站。仅凭终态会丢失这项差别。

## 另两处的交接

下标 31 在[分支试验](../../research/recovered/STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json)的 `initial[0]` 后具备相同五项。[存读档检查](../../tools/stoneage_quest_request_section_saves.py)复用同一行，下一步在另一脚本清除第 5 格的 2486。扣物表第 271 行和第 273 行分别对应未证的目标段和实际经过的段。

下标 37 需要持 2488、进行 21、完成位只有 22 才与开窗输入完全相同。`later[0:2]` 的后态都多了完成 20。[消息标志](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-FLAGS-20261226.json)第 59 处完成位只有 20，与下标 32 相同。第 60、61 处没有进行 21。第 62 处持有 2488、进行 21、完成 20 和 22，与下标 30 相同。这四处属于独立消息试验，均无下标 37 的回复记录。

## 在仓库根目录复算

以下检查限定本次 87 份归档的文件名及版本。目录变化后需重新核对统计。日常检索可直接用[后态查询](../../tools/stoneage_quest_request_post_matches.py)，新来源独立列出。

```python
import json
from collections import Counter
from itertools import combinations
from tools.stoneage_quest_exchange_audit import ROOT, REC, git_blob
from tools.stoneage_quest_request_probe import digest
from tools import stoneage_quest_request_quartet_capacity as cap
from tools import stoneage_quest_request_reply_sources as src
from tools import stoneage_quest_request_opening_outcomes as out
from tools import stoneage_quest_request_section_saves as saves
from tools import stoneage_quest_request_message_flags as flags

wanted = (2419, 2420, 2486, 2488)

def matches(slots, now, end, *_):
    items = dict(slots).values()
    return 2419 in items and 12 in end or 2420 in items and 11 in now and 10 in end

hits, pins, posts = Counter(), {}, []
def visit(x, field=""):
    if isinstance(x, dict):
        for k, v in x.items():
            if k == "post":
                posts.append(v)
            visit(v, k)
    elif isinstance(x, list):
        for v in x:
            visit(v, field)
    elif type(x) is int and x in wanted:
        hits[name, field, x] += 1

for p in sorted((ROOT/REC).glob("STONEAGE-QUEST-REQUEST-*.json")):
    raw = p.read_bytes()
    pins[p.name] = git_blob(raw)
    name = p.name.removeprefix("STONEAGE-QUEST-REQUEST-").rsplit("-", 1)[0]
    visit(json.loads(raw))
assert len(pins) == 87 and digest(pins) == "84169f04279be2240a3b3d029a6bd34e0d64219beeed5c632218ceb64574a0d3"
print(sorted(hits.items()))
assert len(posts) == 2032 and sum(hits.values()) == 100
counts = Counter(v for s in posts if s for _, v in s[0] if v in wanted)
assert [counts[i] for i in wanted] == [26, 16, 1, 6]
assert not any(matches(*s) for s in posts if s)

table = {r["index"]: r for r in out.report()["entries"]}
for i, n in [(30, 3), (31, 1), (32, 1), (37, 0), (53, 0), (54, 0)]:
    assert posts.count(table[i]["before"]) == n
d = saves.split.load_report()["observations"]
row, goal = saves._plans()["initial"][1][0]
assert json.loads(row) == d["initial"][0] and goal == saves.Start((2486,))
assert d["initial"][0]["post"] == table[31]["before"] and d["initial"][1]["cleared"] == [5]
f = json.loads((ROOT/REC/flags.NAME).read_bytes())
cases = list(flags._cases(flags._targets(), f["inputs"]))
for i, ix in [(59, 32), (62, 30)]:
    (path, _), _, actor, _ = cases[i]
    assert path != table[ix]["script"]
    assert flags._post(actor) == f["observations"][i]["post"] == table[ix]["before"]

q = cap.q
samples = list(src.observations())
for n, count, active, section in [(10, 24, 22, 0), (11, 20, 18, 1)]:
    rows = [r for path, _, _, _, _, r, _ in samples if path == q.PATHS[n]]
    same = [r for r in rows if r["headers"][:1] == [[12, 235]]]
    assert (len(rows), sum(bool(r["replies"]) for r in rows), len(same)) == (count, active, 8)
    assert all(r["selected"][0] == [section, 1] and r["replies"] == [4, 1] for r in same)
    assert sum(bool(r["inserted"]) for r in same) == 6

plans = cap.plans()
paths = Counter(tuple(s.site for s in steps) for steps in plans.values())
assert paths == {(12, 11, 10, 9): 665, (12,): 17, (9,): 14}
states, pairs = [], set()
for (used, holes), steps in plans.items():
    if used == 14:
        assert steps == plans[15, (*holes, 19)]
    states.append((steps[0].before, steps[0].slots))
    states.extend((s.after, s.post_slots) for s in steps)
    if len(steps) == 4:
        give, b, a, _ = steps
        i, j = (slot for slot, item in give.grants)
        assert give.grants == ((i, 2419), (j, 2420))
        assert b.cleared == (j,) and b.grants == ((j, 1052),)
        assert a.cleared == (i,) and a.grants == ((i, 2421),)
        pairs.add((i, j))
assert pairs == set(combinations(range(5, 20), 2))
assert len(states) == 3387 and len(set(states)) == 2737
assert not any(matches(slots, state.now, state.end) for state, slots in states)
for site in (11, 10):
    inputs = [(s.before, s.slots) for row in plans.values() for s in row if s.site == site]
    assert len(inputs) == 665 and len(set(inputs)) == 560
last = [plans[k][-1] for k in [(13, ()), (14, (18,)), (15, (18, 19))]]
assert len({(s.after, s.post_slots) for s in last}) == 1
print("OK")
```
