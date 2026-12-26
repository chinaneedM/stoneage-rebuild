"""Verify preloaded, same-actor request/hand-in observations for 13, 39 and 40.

Materials are supplied before the sole reset in each trial. No source of
those materials, warp, alternative service result or live route is inferred.
"""
import argparse
from functools import cache
from itertools import permutations
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_request_collections as collection
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_sink as sink
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_quartet_handoffs import _step
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-SUPPLIED-HANDOFFS-20261226.json"
BLOB = "1cccaba78d7d58170c734d7ef747b159e6d17671"
SCRIPTS = {13: (collection, collection.CollectionProbe, (13, 13)),
           39: (ruri, ruri.RuriProbe, (2, 1)), 40: (sink, sink.SinkProbe, (7, 2))}
FAULTS = ("complete", "factory", "insert")


def _cases():
    for i, items in enumerate(permutations((2428, 2429, 2430))):
        yield f"supplied-13-{i}", 13, Start(items, level=16)
    yield "supplied-39", 39, Start((2698,), end=(4,))
    yield "supplied-40", 40, Start((2706,), end=(4,))


def _receipt(rows):
    return dict(schema="stoneage.quest.request-supplied-handoffs.r1", carrier_sha256=CARRIER,
                prior=[collection.BLOB, ruri.BLOB, sink.BLOB], balance=99, trials=rows,
                limits=dict(materials_earned=False, warp_return=False, native_inventory=False,
                            movement=False, native_rollback=False, player_write=False))


def _measure(root):
    paths = {mod.PATHS[site] for mod, _, order in SCRIPTS.values() for site in order}
    raw, scripts = sources(Path(root), paths)
    names = symbols(raw)
    rows = {}
    for name, event, before in _cases():
        mod, probe_type, order = SCRIPTS[event]
        trials = {}
        for mode in FAULTS:
            probe = probe_type(raw, names)
            bag, work = probe.start(before)
            contacts = []
            for index, site in enumerate(order):
                state = probe.state(bag)
                fault = mode if index and mode != "complete" else None
                trace, bag, work = talk(probe, scripts[mod.PATHS[site]], bag, work,
                                        decline=True, fault=fault)
                row = compact(trace)
                require(row["stop"] == "return" and row["post"] == probe.state(bag)
                        and trace["cancel"]["state"] == state and probe.gold == 99,
                        "unclosed handoff or changed decline")
                contacts.append(dict(site=site, before=state, result=row))
            trials[mode] = contacts
        rows[name] = trials
    return _receipt(rows)


def _expected(n, start, mode):
    # Event 13 checks materials in a fixed template order, not slot order.
    token = {13: 2431, 39: 2699, 40: None}[n]
    ready = Start(start.ids + ((token,) if token else ()), (n,), start.end, start.level)
    reward = {13: 2450, 39: 2701, 40: 2707}[n]
    done = Start((reward,) if mode == "complete" else (), (), start.end + (n,),
                 start.level, 20 if n == 13 else 21)
    pages = {13: 0, 39: 3, 40: 2}[n]
    choice = [1 if n == 39 else 2, 1]
    ask = dict(selected=[choice, choice] + [None]*(pages+1),
               headers=[[12, 234]] + [[32, 238]]*pages + [[1, 238 if pages else 231]],
               replies=[4] + [32]*pages + [1], decline=True, stop="return",
               changes=[[1, ([["create"], ["insert"]] if token else []) + [["take", n]]]],
               cleared=[], requested=[token] if token else [], inserted=[len(start.ids)+5] if token else [],
               post=_post(ready))
    pages = 2 if n == 39 else 0
    ordered = collection.ITEMS[13][1:] + (2431,) if n == 13 else ready.ids
    slots = [ready.ids.index(item) + 5 for item in ordered]
    ops = [["remove"]]*len(slots) + [["create"]]
    if mode != "factory":
        ops.append(["insert"])
    ops += [["clear", n], ["finish", n]]
    if n != 13:
        ops.append(["field17", 21])
    hand = dict(selected=[[0, 1]]*(pages+3), headers=[[12, 235]] + [[32, 430]]*pages + [[1, 430]],
                replies=[4] + [32]*pages + [1], decline=True, stop="return", changes=[[pages+2, ops]],
                cleared=slots, requested=[reward], inserted=[5] if mode == "complete" else [],
                post=_post(done))
    return ready, ask, hand


def _bind(trials):
    require(type(trials) is dict and set(trials) == {name for name, _, _ in _cases()}, "input coverage")
    plans, failures = {}, []
    for name, event, start in _cases():
        attempts = trials[name]
        require(type(attempts) is dict and set(attempts) == set(FAULTS), "missing attempt")
        for mode in FAULTS:
            first, last = SCRIPTS[event][2]
            ready, ask, hand = _expected(event, start, mode)
            pair = attempts[mode]
            require(_same(pair, [dict(site=first, before=_post(start), result=ask),
                                 dict(site=last, before=_post(ready), result=hand)]),
                    "changed handoff, material order, callback or reward")
            a = _step(first, start, tuple(enumerate(start.ids, 5)), pair[0]["result"], ask)
            b = _step(last, a.after, a.post_slots, pair[1]["result"], hand)
            require(a.after == ready and event in b.after.end and not b.after.now, "missing flag change")
            if mode == "complete":
                plans[name] = a, b
            else:
                require(a == plans[name][0] and not b.post_slots, "different failure input or credit")
                failures.append((name, 1, mode, 1, b))
    return MappingProxyType(plans), tuple(failures)


def _verify(doc):
    require(_same(doc, _receipt(doc["trials"])) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "supplied handoff receipt")
    return _bind(doc["trials"])


@cache
def _verified():
    return _verify(_load(NAME, BLOB))


def names():
    return tuple(_verified()[0])


def route(name):
    require(type(name) is str and name in names(), "unsupplied handoff")
    return _verified()[0][name]


def failed():
    return _verified()[1]


def summary():
    plans, faults = _verified()
    return dict(schema="stoneage.quest.request-supplied-handoffs-review.r1", source=BLOB,
                profiles=len(plans), attempts=len(plans)+len(faults), failed_grants=len(faults),
                pages=sum(len(step.headers) for steps in plans.values() for step in steps),
                observed_clears={name: list(route[1].cleared) for name, route in plans.items()},
                limits=_receipt({})["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        data = _measure(args.root)
        _verify(data)
        print(serialize(data))
    else:
        print(serialize(summary()))
