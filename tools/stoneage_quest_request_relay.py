"""Six isolated multi-page exchanges, with two possible delivery placements.

Only the exact completed-4 fixture and the witnessed inventory sequence are
eligible. The carrier does not always require a matching active task.
"""
from dataclasses import asdict
import json
import re

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_chain import BLOB as PREVIOUS
from tools.stoneage_quest_request_probe import Check, RequestProbe, Start, compact, sources, talk
from tools.stoneage_quest_request_sites import site_report

NAME = "STONEAGE-QUEST-REQUEST-RELAY-20261225.json"
BLOB = "3e9c86cfb56fca025d28ad8bcd70e201f3df1589"
FROM, TO = "seimu/event/event01_1", "seimu/event/event01_2"
NUMBERS = (32, 33, 34)
REWARDS = (2606, 2605, 2604)
LIMITS = dict(event4_reached=False, player_write=False, travel_verified=False,
              live_sites=False, native_flags=False, repeatable_reward=False)


class RelayProbe(RequestProbe):
    allowed_flags = frozenset((4, 32, 33, 34, 105, 172, 173))


def inputs():
    for i, number in enumerate(NUMBERS):
        end = (4,) + NUMBERS[:i]
        paid = REWARDS[:i]
        yield Start(paid, end=end)
        yield Start(paid + (2603,), (number,), end)


def controls():
    states = list(inputs())
    for j, state in enumerate(states):
        for fault in ("factory", "insert"):
            yield Check(f"{j}-{fault}", TO if j % 2 else FROM, state, fault=fault)
        if j % 2:
            yield Check(f"{j}-missing-now", TO, Start(state.ids, end=state.end))
            yield Check(f"{j}-duplicated", TO, Start(state.ids + (2603,), state.now, state.end))
            yield Check(f"{j}-removed", TO, state, drift=(3, state.ids[:-1]))
            yield Check(f"{j}-refuse-stop", FROM, state, option=8)
    yield Check("no-prerequisite", FROM, Start())
    yield Check("unearned", TO, Start((2603,)))
    yield Check("full", FROM, Start((2479,) * 15, end=(4,)))
    yield Check("fills", FROM, states[0], drift=(2, (2479,) * 15))
    yield Check("last-slot", FROM, Start((2479,) * 14, end=(4,)))
    yield Check("later-branch", FROM, Start(REWARDS, end=(4,) + NUMBERS), option=8)
    yield Check("finished", TO, Start(REWARDS, end=(4,) + NUMBERS))


def _package(main, variants):
    return dict(main=list(map(compact, main)), controls={k: compact(v) for k, v in variants.items()},
                inputs_sha256=digest([asdict(c) for c in controls()]), trace_sha256=digest([main, variants]))


def private_check(root):
    raw, scripts = sources(root, (FROM, TO))
    probe = RelayProbe(raw, symbols(raw))
    bag, work = probe.start(Start(end=(4,)))
    main, variants = [], {}
    for path in (FROM, TO) * 3:
        trace, bag, work = talk(probe, scripts[path], bag, work, decline=True)
        main.append(trace)
    for case in controls():
        trace, _, _ = talk(probe, scripts[case.path], *probe.start(case.start),
                           option=case.option, fault=case.fault, drift=case.drift)
        variants[case.tag] = trace
    return _package(main, variants)


def _expected(c, decline=False):
    s = c.start
    inventory = dict(enumerate(c.drift[1] if c.drift else s.ids, 5))
    delivery = c.path == TO
    now, end = list(s.now), list(s.end)
    index = sum(n in end for n in NUMBERS)
    cleared, requested, inserted, changes = [], [], [], []
    if 4 not in end or (delivery and index == 3):
        heads, replies, selected = [[4, 231]], [4], [[5, 1], None]
    elif index == 3:
        # Only decline the subsequent, unnumbered branch.
        heads, replies, selected = [[32, 234], [12, 234]], [32, 8], [[4, 2], None, None]
    elif not delivery and now:
        n = [2 - index, 1]
        heads, replies, selected = [[12, 232], [1, 231]], [8, 1], [n, n, None]
    else:
        event = NUMBERS[index]
        ops = []
        if delivery:
            n = [3 - index, 1]
            heads, replies = [[32, 235], [12, 235], [1, 430]], [32, 4, 1]
            cleared = [i for i, v in inventory.items() if v == 2603]
            selected = [n, None, n, n if cleared else [5, 1]]
            for slot in cleared:
                del inventory[slot]
                ops.append(["remove"])
        else:
            n = [2 - index, 1]
            selected, heads, replies = [n, None, n], [[32, 234], [12, 234]], [32, 4]
            if len(inventory) == 15:
                heads.append([1, 231])
                selected.append(None)
                replies.append(1)
            elif not c.fault:
                heads.extend([[32, 238], [1, 238]])
                replies.extend([32, 1])
                selected.extend([None, None])
        if cleared or (not delivery and len(inventory) < 15):
            item = REWARDS[index] if delivery else 2603
            requested.append(item)
            ops.append(["create"])
            if c.fault != "factory":
                ops.append(["insert"])
            if not c.fault:
                slot = next(i for i in range(5, 20) if i not in inventory)
                inventory[slot] = item
                inserted.append(slot)
            if delivery:
                ops.extend([["clear", event], ["finish", event]])
                now.clear()
                end.append(event)
            elif not c.fault:
                ops.append(["take", event])
                now.append(event)
            changes.append([3 if delivery else 2, ops])
    return dict(selected=selected, headers=heads, replies=replies, changes=changes, decline=decline,
                cleared=cleared, requested=requested, inserted=inserted, stop="return",
                post=[[[i, inventory[i]] for i in sorted(inventory)], now, end, 1, 20])


def _bindings():
    report = site_report()
    sites = [s for s in report["sites"] if s["path"] in (FROM, TO)]
    keys = [(s["key"][1], s["floor"], s["x"], s["y"]) for s in sites]
    require(sorted(keys) == [(0, 41, 34, 25), (1, 42, 34, 25), (2, 6000, 73, 54)]
            and all(s["qualification"] == "fixed_reference" for s in sites), "relay locations")
    pairs = [p for p in report["pairs"] if p["number"] in NUMBERS]
    for i, p in enumerate(sorted(pairs, key=lambda r: r["number"])):
        for role, path, ordinal in (("request", FROM, 2 - i), ("accept", TO, 3 - i)):
            row = p[role]
            require(row["path"] == path and row["ordinal"] == ordinal and row["closed"]
                    and sorted(row["keys"]) == sorted(s["key"] for s in sites if s["path"] == path),
                    "relay section identity")
    require(len(pairs) == 3, "missing relay pair")
    return digest(dict(sites=sites, pairs=pairs))


def _check(data):
    require(data["inputs_sha256"] == digest([asdict(c) for c in controls()]) and
            re.fullmatch("[0-9a-f]{64}", data["trace_sha256"]), "relay inputs")
    expected = {c.tag: _expected(c) for c in controls()}
    require(digest(data["controls"]) == digest(expected), "relay control mismatch")
    steps = []
    current = Start(end=(4,))
    for j, (s, row) in enumerate(zip(inputs(), data["main"], strict=True)):
        path = (FROM, TO)[j % 2]
        require(current == s and digest(row) == digest(_expected(Check("main", path, s), True)),
                "relay step mismatch")
        items, now, end, level, field = row["post"]
        require([i for i, _ in items] == list(range(5, len(items) + 5)), "noncontiguous slots")
        current = Start(tuple(v for _, v in items), tuple(now), tuple(end), level, field)
        steps.append(dict(path=path, event=NUMBERS[j // 2], ordinal=2 - (j // 2) + (j % 2),
                          before=s.ids, after=current.ids, now=s.now, end=s.end,
                          post_now=current.now, post_end=current.end))
    require(current == Start(REWARDS, end=(4,) + NUMBERS), "wrong terminal relay state")
    return tuple(steps)


def collect(data):
    steps = _check(data)
    return dict(schema="stoneage.quest.request-relay.r1", previous_blob=PREVIOUS, sites_sha256=_bindings(),
                steps_sha256=digest(steps), observation=data, limits=LIMITS,
                summary=dict(steps=len(steps), controls=len(data["controls"]), declines=6,
                             no_active_grants=3, failed_but_completed=6, delivery_references=2))


def load_report():
    return _load(NAME, BLOB)


def serialize(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def verify(data):
    require(digest(data) == digest(collect(data["observation"])), "relay source or scope")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "unverified relay trace")
    return _check(data["observation"])


def replay_steps():
    return verify(load_report())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root")
    args = parser.parse_args()
    if args.root:
        print(serialize(collect(private_check(args.root))))
    else:
        print(json.dumps(dict(summary=load_report()["summary"], steps=replay_steps()), indent=1))
