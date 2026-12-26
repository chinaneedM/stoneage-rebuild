"""Task 13: compare immediate replacement, interrupted receipt and fresh talk.

Only the seven previously observed incomplete material subsets qualify.
Reopening a dialogue is a separate callback. No item acquisition, disposal,
movement, actor persistence or client action is inferred.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from functools import cache
from types import MappingProxyType
from pathlib import Path

from tools import stoneage_quest_request_collection_retry as retry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize

events = retry.events
MASKS = tuple(range(0, 14, 2))
ISSUED = 2431
PATH = events.PATHS[13]


def seeds():
    for mask in MASKS:
        ids = events.subset(13, mask).ids
        for hole in (None, *range(5, 20), 0):
            if hole is None:
                slots = tuple(enumerate(ids, 5))
            else:
                # 0 means full. For a single vacancy rotate the materials
                # outside the chosen hole, leaving every physical slot intact.
                bag = {k: retry.FILLER for k in range(5, 20) if k != hole}
                for offset, item in enumerate(ids, 1):
                    bag[5 + ((hole or 5)-5+4*offset) % 15] = item
                slots = tuple(bag.items())
            state = Start(tuple(v for _, v in slots), (13,), (), events.LEVELS[13])
            yield (mask, hole), state, slots


class _OpeningProbe(events.CollectionProbe):
    """Limit the existing factory and insert doubles to one opening only."""
    opening_fault = None

    def reset(self, script, bag, failure=None):
        require(failure is None and self.opening_fault in retry.FAULTS, "unexpected failure phase")
        super().reset(script, bag, self.opening_fault)


def _open(probe, script, bag, work, fault=None):
    probe.opening_fault = fault
    try:
        phase, bag, work = probe.step(script, bag, work, None, None, None)
    finally:
        probe.opening_fault = None
    require(phase["stop"] == "return" and not phase["prices"] and not phase["writes"]
            and not phase["cleared"] and probe.gold == 99, "unknown opening effect")
    info = dict(selected=_selected(phase), header=phase["header"], calls=probe.ops,
                requested=phase["requested"], inserted=phase["inserted"], state=probe.state(bag))
    return info, bag, work


def _observe(probe, script, seed, fault):
    key, initial, slots = seed
    _, work = probe.start(initial)
    bag = {k: (v, 1) for k, v in slots}
    first, bag, work = _open(probe, script, bag, work, fault)
    require(first["header"] in ([0, 4, 231], [0, 1, 231]) and first["state"][1:] == [[13], [], 16, 20],
            "different replacement prompt")
    button = first["header"][1]
    ack, after, next_work = probe.stage(script, dict(bag), deepcopy(work), first["header"], button)
    require(ack["header"] is None and ack["state"] == first["state"] and _selected(ack) is None
            and not ack["ops"] and after == bag, "receipt mutated the actor")
    # The two siblings start from the same numeric actor. One retains the
    # original work fields. The other carries the acknowledged window.
    acknowledged, _, _ = _open(probe, script, after, next_work)
    current = Start(tuple(v for _, v in first["state"][0]), initial.now, initial.end, initial.level)
    probe.start(current)
    interrupted, _, _ = _open(probe, script, bag, work)
    return [*key, fault, list(map(list, slots)), first, button, acknowledged, interrupted]


def _batch(job):
    raw, script, chunk = job
    probe = _OpeningProbe(raw, symbols(raw))
    return [_observe(probe, script, seed, fault) for seed in chunk
            for fault in ((None,) if seed[0][1] == 0 else retry.FAULTS)]


def _measure(root):
    root = Path(root).resolve()
    events._scope(root)
    raw, scripts = sources(root, (PATH,))
    starts = list(seeds())
    jobs = [(raw, scripts[PATH], starts[i:i+5]) for i in range(0, len(starts), 5)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        return [row for batch in pool.map(_batch, jobs) for row in batch]


TRACE = "bf5db56b4daa285e09cf0d8fc532ed691137c612ccdfaddb277fa5442d0c40a7"


def _project(slots, fault):
    bag = dict(slots)
    selected, header = [1, 1], [0, 4, 231]
    calls, requested, inserted = [], [], []
    if ISSUED in bag.values():
        selected, header = [2, 1], [0, 12, 232]
    elif len(bag) == 15:
        header = [0, 1, 231]
    else:
        requested.append(ISSUED)
        calls.append(["create"])
        if fault != "factory":
            calls.append(["insert"])
        if fault is None:
            k = next(p for p in range(5, 20) if p not in bag)
            bag[k] = ISSUED
            inserted.append(k)
        calls.append(["take", 13])
    return dict(selected=selected, header=header, calls=calls, requested=requested, inserted=inserted,
                state=[list(map(list, sorted(bag.items()))), [13], [], 16, 20])


def _expand():
    rows = []
    for (mask, hole), _, slots in seeds():
        for fault in ((None,) if hole == 0 else retry.FAULTS):
            first = _project(slots, fault)
            revisit = _project(first["state"][0], None)
            rows.append([mask, hole, fault, list(map(list, slots)), first,
                         first["header"][1], revisit, deepcopy(revisit)])
    return rows


def _bind(rows):
    retry._scope()
    require(digest(rows) == TRACE and serialize(rows) == serialize(_expand()), "different replacement trace")
    starts = {key: (state, slots) for key, state, slots in seeds()}
    prior = events.load_report()["observations"]["13"]["matrix"]
    bound = {}
    for mask, hole, fault, raw, first, button, ack, lost in rows:
        initial, slots = starts[mask, hole]
        key = mask, hole, fault
        require(key not in bound and raw == list(map(list, slots)) and ack == lost
                and first["header"] == [0, button, 231] and ISSUED not in initial.ids,
                "wrong replacement history")
        if hole is None and fault is None:
            baseline = prior[str(mask)]
            require(baseline["post"] == first["state"] and baseline["changes"] == [[0, first["calls"]]]
                    and baseline["inserted"] == first["inserted"] and baseline["replies"] == [button],
                    "not the original incomplete subset")
        bound[key] = initial, slots, first, ack
    return MappingProxyType(bound)


@cache
def plans():
    return _bind(_expand())


def report(root=None, *, details=False):
    rows = _measure(root) if root is not None else _expand()
    verified = _bind(rows)
    counts = Counter()
    for (_, hole, fault), (_, _, first, revisit) in verified.items():
        if hole == 0:
            require(first == revisit and not first["requested"], "full bag changed")
            counts["full"] += 1
        elif fault is not None:
            require(not first["inserted"] and revisit["inserted"], "missing recovery")
            counts[fault] += 1
        else:
            require(first["inserted"] and revisit["header"] == [0, 12, 232] and not revisit["requested"],
                    "second replacement")
            counts["given"] += 1
    require(counts == dict(full=7, factory=112, insert=112, given=112), "replacement coverage")
    data = dict(schema="stoneage.quest.collection-replacement.r1", source=events.BLOB,
                observations_sha256=TRACE, cases=len(rows), counts=dict(counts),
                limits=dict(first_free_test_double=True, natural_loss=False, materials_earned=False,
                            persisted_by_carrier=False, relocation=False, player_write=False))
    if details:
        data["entries"] = rows
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    print(serialize(report(args.root, details=args.details)))
