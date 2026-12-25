"""Two controlled levels and two orders of isolated task callbacks.

The level is supplied. No placement, movement, gate, combat or player save
is exercised. Only the level slot may differ from the earlier compact rows.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_request_entrance as entry
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_request_probe import Start, compact, sources, talk

LEVELS = (69, 70)
ORDERS = {"interlock_first": 41, "relay_first": 32}
# Full traces include every phase, the independent decline branch and flag reads.
TRACE = {
    (69, 41): "6a02429121aeae8e37dd41bfd306867528a58a96c866dbffdbdd6f206a389c78",
    (69, 32): "73850e7fab4b169a4380a6b57c00fa1ee0c8d8ab6b8fe008aaa10b9b1b105771",
    (70, 41): "f0adc2bd120da690539fbfd32f41e1b3ea48fd5a48432f3330c19f8e67ab4e54",
    (70, 32): "ff2324e53a0391f423a3394bf47c0006741006654095353ee34e81f0ff77ab18",
}


def _reference():
    report = sequence.load_report()
    plans = sequence.verify(report)
    chains = report["observation"]["entrance"]["chains"]
    for name, first in ORDERS.items():
        plan = plans[name]
        require(len(plan) == len(chains[name]) == 11 and plan[1]["event"] == first
                and tuple(step["path"] for step in plan) == entry.ORDERS[name]
                and all(step["level"] == 30 for step in plan), "level baseline")
    return {name: chains[name] for name in ORDERS}


def _at_level(row, level):
    bag, now, end, old, field = row["post"]
    require(type(old) is int and old == 30, "unexpected baseline level")
    return dict(row, post=[bag, now, end, level, field])


def _record(name, level, original, rows, trace_sha256):
    expected = [_at_level(row, level) for row in original]
    for index, (actual, target) in enumerate(zip(rows, expected, strict=True)):
        require(digest(actual) == digest(target), f"level {level}, order {ORDERS[name]}, step {index + 1}")
    return dict(level=level, first_after_4=ORDERS[name], steps=len(rows),
                windows=sum(len(row["headers"]) for row in rows),
                declines=sum(row["decline"] for row in rows), final=rows[-1]["post"],
                compact_sha256=digest(rows), trace_sha256=trace_sha256)


def private_check(root):
    root = Path(root).resolve()
    baseline = _reference()
    raw, scripts = sources(root, (p for order in entry.ORDERS.values() for p in order))
    entry._originals(root)
    functions = symbols(raw)
    runs = []
    for level in LEVELS:
        for name, original in baseline.items():
            probe = entry.EntranceProbe(raw, functions)
            bag, work = probe.start(Start(level=level))
            previous = [[], [], [], level, 20]
            traces, rows = [], []
            for path in entry.ORDERS[name]:
                require(digest(probe.state(bag)) == digest(previous), "carried level state")
                trace, bag, work = talk(probe, scripts[path], bag, work, decline=True)
                traces.append(trace)
                rows.append(compact(trace))
                previous = rows[-1]["post"]
            runs.append(_record(name, level, original, rows, digest(traces)))
    return dict(previous_blob=sequence.BLOB, runs=runs)


def _projection():
    baseline = _reference()
    runs = [_record(name, level, original, [_at_level(row, level) for row in original],
                    TRACE[level, ORDERS[name]])
            for level in LEVELS for name, original in baseline.items()]
    return dict(previous_blob=sequence.BLOB, runs=runs)


def verify_private(data):
    require(digest(data) == digest(_projection()), "level observation mismatch")
    runs = data["runs"]
    return dict(levels=list(LEVELS), orders=len(ORDERS), runs=len(runs), baseline=30,
                steps=sum(r["steps"] for r in runs), windows=sum(r["windows"] for r in runs),
                declines=sum(r["declines"] for r in runs), other_differences=0,
                final_end=runs[0]["final"][2], final_field17=runs[0]["final"][4])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    data = private_check(args.root) if args.root else _projection()
    summary = verify_private(data)
    print(json.dumps(data if args.root else summary, sort_keys=True, separators=(",", ":")))
