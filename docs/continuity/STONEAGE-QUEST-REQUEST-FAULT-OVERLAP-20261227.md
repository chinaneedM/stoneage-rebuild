# 交付故障按来源去重

接续[重访时的物品与来源核对](STONEAGE-QUEST-REQUEST-REVISIT-ORIGINS-20261227.md)。[#1424](https://github.com/chinaneedM/stoneage-rebuild/pull/1424) 合入 `cfe17157dcf83f61cd58e5f5330a6aecde264015`，树 `f76f5416450496e860cfd393286d57f6e4a0f191`。[任务回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52059721889)通过 2,275 项，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52061124875)通过。

**两份故障报告合计有 116 条不同来源记录，112 条有返回，4 条停在服务调用。** 有返回的记录中，62 条在发放不足时仍新增结束标记。其中包含异号及同时写入两个编号的情况。本文的计数单位为受控试验记录，不能折算为任务数、原版故障率或实际玩家损失。

## 哪些记录重复了

用[原六组发物故障](../../tools/stoneage_quest_request_delivery_faults.py)的来源及原记录位置与[临时档交接](../../tools/stoneage_quest_request_handoff_recovery.py)对照。后者用同一输入比对故障后的草稿和正常目标，再从原档复验一次正常写入。复验不会产生新的原始故障记录。

| 范围 | 不同记录 | 返回 | 新增结束标记的记录 |
| --- | ---: | ---: | ---: |
| 只在早期 46 条中 | 12 | 8 | 4 |
| 两份均引用 | 34 | 34 | 14 |
| 只在交接 104 条中 | 70 | 70 | 44 |
| 合计 | 116 | 112 | 62 |

两份共同引用的部分由[起步与前段](../../tools/stoneage_quest_request_early_handoffs.py) 10 条、[18 与 19](../../tools/stoneage_quest_request_jaruga_handoffs.py) 12 条、[两组往返](../../tools/stoneage_quest_request_garuna_handoffs.py) 12 条组成。每条再比对故障种类、故障位置、完整初态与后态、前后物理格位、清格和实际插入。其余来源分开。合计 14 份固定 JSON 内有 112 条，另 4 条由[71 号分段回执](../../tools/stoneage_quest_request_flag_split.py)的整组摘要核验。

### 两种不能按结果去重的情况

- 40 号的 [sink](../../research/recovered/STONEAGE-QUEST-REQUEST-SINK-20261226.json) 和 [supplied-40](../../research/recovered/STONEAGE-QUEST-REQUEST-SUPPLIED-HANDOFFS-20261226.json) 在两类故障下的角色及格位都吻合。前者单独给交付输入，后者沿用刚接取的角色。原行的 `decline` 参数不同，不能归成同一条，也不能把这个参数直接解读为玩家拒绝。
- 71 号的预置输入与分段试验的后半程，压缩掉空格后都持相同五件。前者依次清格 9、10、11、12、5，后者依次清格 6、7、8、9、5。两类故障共见 4 次同时写入 122、123，并保留进行 71。没有同号完成 71 的证据。

## 只检查结束标记会漏掉什么

在 104 条可以直接比对正常目标的故障中，每条的起始状态和清格顺序都与正常目标相同。**故障后 104 条的结束标记、等级、字段 17 全部与正常目标相同，实际背包全部不同。** 加查进行标记后，仍有 74 条不能分辨，另 30 条的进行标记不同。对照中 96 条应收一件却未收到，4 条应收两件却一件也未收到，另 4 条只收到第一件。

| 116 条去重记录的结果 | 条数 |
| --- | ---: |
| 有返回，新增结束标记且清过格 | 54 |
| 有返回，新增结束标记，未清格 | 8 |
| 有返回，清格但没有新增结束标记 | 6 |
| 有返回，第二件失败，留下首件 2419，没有新增结束标记 | 2 |
| 有返回，前后五项及格位均未变化 | 42 |
| 未返回，无法判定最终状态 | 4 |

62 条合计写入 68 枚新结束标记，去重后为 23 个数值。两次双写 10 和 12，另四次双写 122 和 123。有返回的记录清了 132 格。没有返回的是两次请求 2706 的服务停点及两次 45 号交付停点。后两次在调用前各清 5 格，不能把这 10 格视为已经持久扣除。未开放任何故障草稿的保存。

## 13 和 45 号的格位轮换另计

[格位轮换](STONEAGE-QUEST-REQUEST-COLLECTION-RETRY-20261226.md)另有 225 种排布，每种分别核对正常、创建失败和插入失败。675 次中含正常输入，不能和上表直接相加。保留排布、起始位置和试验种类。

- 13 号的 120 种排布共 360 次有返回，只有 150 种不同的五项后态。正常 120 次均入包，240 次故障均有结束标记却没有奖励。[临时档](../../tools/stoneage_quest_request_collection_retry_lab.py)的 240 次成功重试各复用对应正常结果，每种正常输入使用两次。
- 45 号的 105 种排布共 315 次，全部缺服务返回。105 次在服务前见到插入，不能补出返回后的背包。315 份服务前记录只出现 238 种内容，161 种各出现一次，77 种各出现两次。
- 相同记录的 77 组里，44 组分别由满包和原有空位产生。另 33 组分别多持一件 2760 或 2761。以起点偏移 0 为例，第 10 格的物品不同，清格顺序却同为 5、9、10、13、17、6。仅保留清格号会丢失原物品身份。

## 复算

在仓库根目录用 Python 3.12 执行。只读既有数值记录。两个来源共用时先按原位置映射，再核验输入及结果。服务没有后态时保留空值。

```python
from collections import Counter, defaultdict
from tools import stoneage_quest_request_collection_retry as retry
from tools import stoneage_quest_request_delivery_faults as faults
from tools import stoneage_quest_request_handoff_recovery as handoffs
from tools.stoneage_quest_request_relay import serialize

prior = {v.key: v for v in faults.cases()}
current = handoffs._faults()
shared, results = set(), []
equal_except_bag = 0
status = Counter()
insertions = Counter()
for (name, i, fault, target), obs in current.items():
    good = handoffs._plan(name).steps[i]
    assert (obs.before, obs.slots, obs.cleared) == (good.before, good.slots, good.cleared)
    assert obs.post_slots != good.post_slots
    assert obs.grants == good.grants[:target-1] and len(obs.grants) < len(good.grants)
    normal, failed = good.after, obs.after
    assert (normal.end, normal.level, normal.field17) == (failed.end, failed.level, failed.field17)
    equal_except_bag += normal.now == failed.now
    endings = set(failed.end)-set(obs.before.end)
    unchanged = failed == obs.before and obs.post_slots == obs.slots
    status[bool(endings), bool(obs.cleared), unchanged] += 1
    insertions[len(obs.grants), len(good.grants)] += 1
    results.append((fault, endings, obs.cleared))
    if name == "early-1":
        key = f"first/{i}_{fault}"
    elif name == "early-3-5":
        key = f"chain/{i}-{fault}"
    elif name == "jaruga-18-19":
        key = f"jaruga/{i}_{fault}_{target}"
    elif name in ("garuna-23-25", "garuna-24-26"):
        key = f"garuna/{name.split('-')[-1]}/{i-2}_{fault}"
    else:
        continue
    old = prior[key]
    assert key not in shared and (old.fault, old.target) == (fault, target)
    assert (old.before, old.slots, old.post, old.post_slots, old.cleared, old.credits) == (
        obs.before, obs.slots, failed, obs.post_slots, obs.cleared, obs.grants)
    shared.add(key)

assert (len(prior), len(current), len(shared), equal_except_bag) == (46, 104, 34, 74)
assert insertions == {(0, 1): 96, (0, 2): 4, (1, 2): 4}
assert sum(bool(prior[k].finished) for k in shared) == 14
for key in prior.keys() - shared:
    v = prior[key]
    assert key.startswith(("sink/", "collections/"))
    if v.post is not None:
        unchanged = v.before == v.post and v.post_slots == v.slots
        status[bool(v.finished), bool(v.cleared), unchanged] += 1
    results.append((v.fault, v.finished, v.cleared))
assert status == {(True, True, False): 54, (True, False, False): 8, (False, True, False): 6,
                  (False, False, False): 2, (False, False, True): 42}
assert Counter(f for f, _, _ in results) == {"factory": 58, "insert": 58}
assert sum(end is None for _, end, _ in results) == 4
assert Counter(bool(debit) for _, end, debit in results if end) == {True: 54, False: 8}
assert sum(len(end) for _, end, _ in results if end) == 68
assert len(set().union(*(end for _, end, _ in results if end))) == 23
assert sum(len(cleared) for _, end, cleared in results if end is not None) == 132
assert sum(len(cleared) for _, end, cleared in results if end is None) == 10
print("Shared / distinct / returned", len(shared), len(results), sum(r[1] is not None for r in results))

thirteen, forty_five = [], defaultdict(list)
for (n, layout, shift), (_, slots, rows) in retry.plans().items():
    for fault, row in zip(retry.FAULTS, rows, strict=True):
        if n == 13:
            assert row["stop"] == "return" and 13 in row["post"][2]
            assert bool(row["inserted"]) == (fault is None)
            thirteen.append(serialize(row["post"]))
        else:
            assert n == 45 and row["stop"] == retry.events.SERVICE and "post" not in row
            assert bool(row["inserted"]) == (fault is None)
            forty_five[serialize(row)].append((layout, shift, fault))
assert (len(thirteen), len(set(thirteen))) == (360, 150)
assert Counter(map(len, forty_five.values())) == {1: 161, 2: 77}
pairs = [rows for rows in forty_five.values() if len(rows) == 2]
assert all(a[1:] == b[1:] for a, b in pairs)
assert Counter(tuple(sorted((a[0], b[0]))) for a, b in pairs) == {
    ("full", "open"): 44, ("double-2760", "double-2761"): 33}
print("Attempts / distinct outcomes or prefixes", len(thirteen), len(set(thirteen)),
      sum(map(len, forty_five.values())), len(forty_five))
```

## 接续

同一角色取得物品或服务返回的新记录优先。6、31 号缺发宠返回，21 号在随机服务前停下，27 号缺 2533 的首次取得，28 号第 21 站第 2 段只见拒绝。45 号仍须取得传送的真实返回及之后的完整状态。没有新的返回记录时，接续比对尚未核过的接取撤销、重新接取和补发分支，按原位置和实际格位区分留物、清物与未回调。已有完整对照无需重复跑以增加数量。正式入口和战斗锁、冻结模块及原存档均保持不变。本次只更新核验文档和接续位置，可单独回退。
