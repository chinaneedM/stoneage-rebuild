"""Two independent supplied 71 inventories, including failed creation and insertion."""
import argparse
from functools import cache
from pathlib import Path

from tools import stoneage_quest_request_flag_71 as flag
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

FIRST = "first-four-71"
SECOND = "second-five-71"
ITEMS = {FIRST: flag.SEED.ids[:4], SECOND: (19645, *flag.SEED.ids[4:])}
SITES = {FIRST: (809, 813, 808), SECOND: (807, 812, 806)}
ORDER = (flag.A, flag.B, flag.A)
TAGS = ("normal", "factory", "insert")
TRACE = "b69640d1f1a92c550e8c4a975089129149eef20f76be18e356faeab003b3ada6"


def _start(name):
    return Start(ITEMS[name], flag.SEED.now, flag.SEED.end)


def _measure(root):
    raw, scripts = sources(Path(root), ORDER)
    probe = flag.service.pets._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((4, 69, 70, 71, 72, 122, 123))
    probe.roster = ()
    rows = {}
    for name in ITEMS:
        rows[name] = {}
        for tag in TAGS:
            bag, work = probe.start(_start(name))
            trial = []
            for i, key in enumerate(ORDER):
                fault = tag if not i and tag != "normal" else None
                t, bag, work = talk(probe, scripts[key], bag, work, option=4 if not i else 8,
                                    decline=not i, fault=fault)
                trial.append(compact(t))
            rows[name][tag] = trial
    return rows


def _expected(name, tag):
    first, success = name == FIRST, tag == "normal"
    cleared = [5, 6, 7, 8] if first else [6, 7, 8, 9, 5]
    grant = 19645 if first else 1292
    marks = [] if first else [122, 123]
    after = [[[5, grant]] if success else [], [71], [4, 69, 70, *marks], 1, 20]
    ops = [["remove"]] * len(cleared) + [["create"]]
    if tag != "factory":
        ops.append(["insert"])
    ops.extend(["finish", n] for n in marks)
    prior = [[32, 235]] * 2 if first else []
    owner = [3 if first else 1, 1]
    exchange = dict(selected=[owner, *([None]*len(prior)), owner, owner],
                    headers=[*prior, [12, 235], [1, 430]], replies=[*([32]*len(prior)), 4, 1],
                    decline=True, stop="return", changes=[[len(prior)+2, ops]],
                    cleared=cleared, requested=[grant], inserted=[5] if success else [], post=after)
    other = flag._idle((1 if first else 0) if success else 2, after)
    if first and not success:
        # The original observation can revisit an empty actor. It is never a saved continuation.
        again = dict(selected=[[5, 1]] + [None]*7, headers=[[32, 235]]*6+[[12, 235]],
                     replies=[32]*6+[8], decline=False, stop="return", changes=[],
                     cleared=[], requested=[], inserted=[], post=after)
    else:
        again = flag._idle(2 if first else 0, after)
    return [exchange, other, again]


def _verify(rows):
    expected = {n: {t: _expected(n, t) for t in TAGS} for n in ITEMS}
    require(serialize(rows) == serialize(expected) and digest(rows) == TRACE, "changed split observation")
    blocks = frozen_catalogue()["source_event_blocks"]
    for name, sites in SITES.items():
        for site, key, row in zip(sites, ORDER, rows[name]["normal"], strict=True):
            block = blocks[site]
            require((block["script_path"], block["script_block_ordinal"]) == (key, row["selected"][0][0]),
                    "wrong contact owner")
    return rows


def report(root=None):
    rows = _measure(root) if root is not None else {n: {t: _expected(n, t) for t in TAGS} for n in ITEMS}
    return dict(schema="stoneage.quest.request-flag-split.r1", carrier=CARRIER, observed_sha256=TRACE,
                before={k: flag._post(_start(k)) for k in ITEMS}, rows=_verify(rows),
                limits=dict(activation=False, earned_materials=False, travel=False,
                            continuous_between_supplies=False, service_result=False, player_write=False))


@cache
def _steps():
    data = report()
    plans, faults = [], []
    for name, sites in SITES.items():
        before = data["before"][name]
        steps = []
        for site, row in zip(sites, data["rows"][name]["normal"], strict=True):
            steps.append(flag._step(site, before, row))
            before = row["post"]
        plans.append(tuple(steps))
        for tag in TAGS[1:]:
            fault = flag._step(sites[0], data["before"][name], data["rows"][name][tag][0])
            faults.append((name, 0, tag, 1, fault))
    return tuple(plans), tuple(faults)


def names():
    return tuple(ITEMS)


def route(name):
    require(type(name) is str and name in ITEMS, "unknown supplied checkpoint")
    return _steps()[0][names().index(name)]


def failed():
    return _steps()[1]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    data = report(args.root)
    print(serialize(data if args.details else {k: v for k, v in data.items() if k != "rows"}))
