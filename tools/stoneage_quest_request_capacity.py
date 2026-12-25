"""Separate item construction from the 15-slot handoff in fixed event four.

The table and constructor consume two pinned rows, with fixed random returns.
The independent quest window uses unit slots and a first-free insertion stub.
Successful registration never stands in for receipt by the player.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_factory_probe import FIELDS, ROLLS, ItemProbe
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, table_audit
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_request_probe import Check, Start, sources, talk

BATCHES = ((4, (2417,)), (4, (2418,)), (24, (2417,) * 8 + (2418,)), (25, (2418, 2417)))
UNIT = {2417: [2417, 1, 0], 2418: [2418, 1, 0]}


def _cases():
    # Keep event four active, and vary only ordinary physical inventory.
    for n in range(16):
        yield Check(f"issue-{n}", entrance.SECOND, Start((2479,) * n, (4,)))
    for n in range(16):
        for occupied in sorted({n, 15}):
            ids = (2417,) * n + (2479,) * (occupied - n)
            yield Check(f"finish-{n}-{occupied}", entrance.FIRST, Start(ids, (4,)),
                        option=4 if n == 15 else 8)


def _constructor(size, ids):
    rows = [[n, UNIT[n], [[UNIT[n], UNIT[n]] for _ in ROLLS]] for n in ids]
    return dict(size=size, rows=rows, slots=list(range(2, 2 + 2 * len(ids))))


def _measure(raw, functions, table):
    data = []
    for size, ids in BATCHES:
        # Read each physical source row only once even when the factory is called repeatedly.
        subset = {n: table[n] for n in sorted(set(ids))}
        actor = ItemProbe(raw, functions, subset)
        rows = actor.measure(list(ids), array_size=size)
        data.append(dict(size=size, rows=rows, slots=actor.registration_slots))
    return data


def _table(raw):
    records = table_audit(raw, set(UNIT))["items"]
    lines = raw.splitlines()
    require([(r["id"], r["line"], r["sha256"]) for r in records] == list(entrance.ITEMS)
            and all(r["campile"] is None and r["upinums"] is None and not r["initfunc_present"]
                    for r in records), "unexpected item record")
    subset = {r["id"]: lines[r["line"] - 1] for r in records}
    require(all(sha256(subset[n]).hexdigest() == pin for n, _, pin in entrance.ITEMS), "row identity")
    return subset


def _reference():
    report = sequence.load_report()
    sequence.verify(report)
    data = report["observation"]["entrance"]
    a, b = (data["chains"][name][:3] for name in ("full_relay", "full_interlock"))
    require(a == b, "fixed prefix divergence")
    return a


def _validate(data, traces):
    require(FIELDS == (0, 8, 9) and ROLLS == (0, 32767)
            and digest(data) == digest([_constructor(size, ids) for size, ids in BATCHES]),
            "constructor readback or distinct registration")
    cases = list(_cases())
    expected = {c.tag: entrance._expected(c) for c in cases}
    require(len(cases) == len(expected) == len(traces) == 47 and digest(traces) == digest(expected),
            "unexpected issue or handoff window")
    _, issued, final = _reference()
    require(issued == dict(traces["issue-0"], decline=True)
            and final == dict(traces["finish-15-15"], decline=True), "fixed sequence linkage")
    require(issued["post"][0] == final["post"][0] == [[i, 2417] for i in range(5, 20)]
            and issued["post"][1:3] == [[4], []] and final["post"][1:3] == [[], [4]]
            and final["requested"] == [2418] and not final["inserted"] and not final["cleared"],
            "missing reward discrepancy")
    accepted = [n for n in range(16) if traces[f"issue-{n}"]["inserted"]]
    selected = [k for k, t in traces.items() if k.startswith("finish-") and t["requested"]]
    require(accepted == [0] and selected == ["finish-15-15"], "unexpected capacity boundary")
    return dict(schema="stoneage.quest.request-capacity.r1", sequence_blob=sequence.BLOB,
                itemset_sha256=EXPECTED["data/itemset.txt"][1], items=[list(r) for r in entrance.ITEMS],
                fields=list(FIELDS), unit_values=list(UNIT.values()), random_inputs=list(ROLLS),
                batch_sizes=[b["size"] for b in data], registration_counts=[len(b["slots"]) for b in data],
                constructor_sha256=digest(data), cases_sha256=digest([asdict(c) for c in cases]),
                windows_sha256=digest(traces), issue_cases=16, finish_cases=31,
                issued_with_occupied=accepted, handoff_selected=selected, old_units_retained=15,
                claimed_completion=True, reward_received=False,
                limits=dict(integrated_constructor=False, actual_inventory=False, stacking_proved=False,
                            complete_table_loaded=False, player_write=False, successful_delivery=False))


def source_scope():
    return _validate([_constructor(size, ids) for size, ids in BATCHES],
                     {c.tag: entrance._expected(c) for c in _cases()})


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, entrance.FIXED)
    functions = symbols(raw)
    data = _measure(raw, functions, _table(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])))
    actor = entrance.EntranceProbe(raw, functions)
    traces = {}
    for c in _cases():
        trace, bag, _ = talk(actor, scripts[c.path], *actor.start(c.start), option=c.option)
        require(all(n in (2417, 2479) and field == 1 for n, field in bag.values()), "unit-slot assumption")
        traces[c.tag] = entrance._detail(trace)
    return _validate(data, traces)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
