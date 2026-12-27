"""Bounded first-call observations for exceptional no-item MESSAGE rows.

Use the existing roster and clock boundaries. A returned selection can
have no window. An unchanged active flag can still have a setter call.
Never reply to a window or evaluate an irregular expression.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json
from pathlib import Path
from types import MappingProxyType
import re

from tools import stoneage_quest_request_message_index as index
from tools import stoneage_quest_request_minus_exceptions as clock
from tools import stoneage_quest_request_minus_roster as roster
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_roster import _ReadOnlyProbe

NAME = "STONEAGE-QUEST-REQUEST-MESSAGE-SPECIAL-20261226.json"
BLOB = "079745924ab6dbf3e54ea72412bb32388853a584"
FLAGS = frozenset((4, 15, 16, 28, 31, 41, 42, 55, 56, 57, 64))
SHARED = "sainasu/event/event15_1"
EXCEPTIONS = index.MALFORMED | {index.TIME}
LIMITS = dict(repaired=False, clock_supplied=False, native_roster=False, field67_meaning=False,
              reply=False, service_execution=False, transfer=False, reward=False, player_write=False,
              natural_route=False, completion=False)


def _targets(table, blocks):
    rows = {}
    for r in table:
        k = r["script"], r["ordinal"]
        if r["group"] != "no_item_operation" or len(r["group_sizes"]) > 10:
            continue
        if r["syntax"] == "parsed" and "PET" not in blocks[k]["condition_keywords"]:
            continue
        require(k not in rows and type(k[1]) is int and r["number"] == -1 and not r["operations"]
                and r["section"] == blocks[k]["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and r["condition"] == blocks[k]["condition_expression_decoded_cp950_UTF8_sha256"],
                "special message identity")
        rows[k] = r
    require(len(rows) == 19 and {k for k, r in rows.items() if r["syntax"] != "parsed"} == EXCEPTIONS
            and sum(len(r["group_sizes"]) for r in rows.values()) == 19, "special message scope")
    return rows


def _opening(probe, script, target, state, members):
    probe.roster = tuple({53: code, 67: other, 8: level} for code, other, level in members)
    try:
        row, bag, _ = probe.step(script, *probe.start(state), None, None, None)
    finally:
        probe.roster = ()
    # Empty-roster controls can reach a different numbered message which
    # sets an already active bit. Record the call even if the state is equal.
    require(probe.state(bag) == roster._post(state) and probe.gold == probe.fixture_gold
            and not any((probe.writes, probe.prices, probe.requested, probe.added, probe.removed,
                         probe.ended)), "unexpected first-call effect")
    selected, header, stop = _selected(row), row["header"], row["stop"]
    status = roster._status(target, selected, stop)
    if status == "selected":
        reason = "message_window" if header else "selection_without_window"
    elif members:
        reason = "earlier_accept"
    else:
        reason = "empty_roster"
    return dict(selected=selected, header=header, status=status, reason=reason, stop=stop,
                ops=probe.ops, pet_reads=len(probe.reads_pet), accept_del=row["returns"].get("AcceptDel", []),
                trace_sha256=digest([row, probe.flag_reads, probe.reads_pet]))


def _observe(root, targets, blocks):
    raw, scripts = sources(root, {p for p, _ in targets})
    for key in EXCEPTIONS:
        p, n = key
        lines = [s for s in scripts[p].split(b"|") if s.strip().startswith((b"TYPE:", b"EVENT:"))]
        kind, event = lines[2*n:2*n+2]
        require(kind == b"TYPE:MESSAGE" and event.startswith(b"EVENT:"), "exception ordinal")
        expr = event[6:].decode("ascii")
        require(index._shape(key, blocks[key], expr) == [targets[key]["syntax"], [], False],
                "irregular predicate changed")
        if key == index.TIME:
            terms, = index._terms(expr.rsplit("&TIME!=", 1)[0])
            require(terms == [["LV", ">", 0, None, None]], "clock prefix")
    functions = symbols(raw)
    observed = {}
    for p, n in index.MALFORMED:
        observed[p, n, None] = dict(status="held", reason="malformed_preserved", selected=None,
                                    header=None, stop=None)
    p, n = index.TIME
    trace = clock._observe(clock._Probe(raw, functions), scripts[p], Start())
    observed[p, n, None] = dict(status="service_stop", reason="before_clock_conversion", selected=None,
                                header=None, stop=clock.STOP, clock=trace)
    pet = {k: r for k, r in targets.items() if k not in EXCEPTIONS}
    probe = _ReadOnlyProbe(raw, functions)
    probe.allowed_flags = FLAGS
    for p, n, j, terms in roster._groups({p: scripts[p] for p, _ in pet}, pet):
        state, members = roster._vector(terms)
        current = _opening(probe, scripts[p], [n, j], state, members)
        empty = _opening(probe, scripts[p], [n, j], state, ())
        observed[p, n, j] = dict(**current, input=roster._post(state),
                                 roster=[list(m) for m in members], empty=empty)
    return [dict(script=p, ordinal=n, group=j, section=targets[p, n]["section"], **observed[p, n, j])
            for p, n, j in sorted(observed)]


@cache
def _pet_rows():
    # Several sites have identical traces with different party inputs.
    rows = _load(NAME, BLOB)["entries"]
    return MappingProxyType({(r["script"], r["ordinal"], r["group"]): serialize(r)
                             for r in rows if r["group"] is not None})


def _check_pet(path, n, j, row):
    key = path, n, j
    require(type(path) is str and type(n) is type(j) is int and key in _pet_rows()
            and _same(row, json.loads(_pet_rows()[key])), "different message owner, party or callback")
    silent = (path, n) == (SHARED, 4)
    earlier = (path, n) == (SHARED, 5)
    expected = [1, 1] if earlier else [n, j]
    header = None if silent else [0, 12, 235] if earlier else [0, 4, 231]
    reason = "earlier_accept" if earlier else "selection_without_window" if silent else "message_window"
    require(row["status"] == ("redirected" if earlier else "selected") and row["reason"] == reason
            and row["stop"] == "return" and digest([row["selected"], row["header"]]) == digest([expected, header])
            and row["accept_del"] == ([] if earlier else [1]) and not row["ops"]
            and row["pet_reads"] == 6 and len(row["roster"]) == 1 and row["roster"][0][1] == 0,
            "roster selection or side effect")
    empty = row["empty"]
    require(empty["reason"] == "empty_roster" and empty["pet_reads"] == 0
            and all(re.fullmatch("[0-9a-f]{64}", r["trace_sha256"]) for r in (row, empty)), "control trace")
    redirect = {"poru/mary04": 3, "poru/mary05": 3, "poru/mary06": 3,
                "poru/mary14": 8, "poru/mary15": 5, "poru/mary16": 5}.get(path)
    if path == "sainasu/event/genou_1":
        redirect = 2*j
    if redirect is None:
        require(empty["status"] == "no_match" and empty["selected"] == [-1, -1] and empty["header"] is None
                and empty["stop"] == "_rand" and not empty["accept_del"], "random boundary")
    else:
        require(empty["status"] == "redirected" and empty["selected"] == [redirect, 1]
                and empty["stop"] == "return" and empty["header"] == [0, 4, 231]
                and empty["accept_del"] == [1], "empty roster destination")
    flag = {"poru/mary04": 55, "poru/mary14": 55, "poru/mary05": 57, "poru/mary15": 57}.get(path)
    require(empty["ops"] == ([["take", flag]] if flag else [])
            and (not flag or flag in row["input"][1]), "unverified flag setter")


def _package(doc, targets, entries):
    expected = [(p, n, j) for (p, n), r in sorted(targets.items())
                for j in (range(1, len(r["group_sizes"])+1) if r["group_sizes"] else [None])]
    require(digest([(e["script"], e["ordinal"], e["group"]) for e in entries]) == digest(expected),
            "missing, changed or duplicate special group")
    for (p, n, j), row in zip(expected, entries, strict=True):
        require(row["section"] == targets[p, n]["section"], "wrong section")
        if j is not None:
            _check_pet(p, n, j, row)
        elif (p, n) == index.TIME:
            before = dict(input_sha256=digest(asdict(Start())), checks=list(range(n+1)), returns=[-1]*n,
                          reads=[["end", -1, 0]]*(n+1), stop=clock.STOP, headers=[], changes=[])
            require(row["status"] == "service_stop" and row["reason"] == "before_clock_conversion"
                    and row["stop"] == clock.STOP and row["selected"] is row["header"] is None
                    and digest(row["clock"]) == digest(before), "clock call not stopped")
        else:
            require((p, n) in index.MALFORMED and row["status"] == "held"
                    and row["reason"] == "malformed_preserved" and row["stop"] is None
                    and row["header"] is row["selected"] is None and "empty" not in row
                    and "clock" not in row, "irregular input was evaluated")
    selected = [r for r in entries if r["status"] == "selected"]
    controls = [r["empty"] for r in entries if r["group"] is not None]
    summary = dict(sections=len(targets), scripts=len({p for p, _ in targets}), parsed_sections=14,
                   groups=len(controls), counts=dict(Counter(e["status"] for e in entries)),
                   selected_sections=len({(e["script"], e["ordinal"]) for e in selected}),
                   selected_headers=sum(e["header"] is not None for e in selected),
                   empty_counts=dict(Counter(c["status"] for c in controls)),
                   empty_flag_rewrites=sum(len(c["ops"]) for c in controls))
    return dict(schema="stoneage.quest.request-message-special.r1", carrier_sha256=CARRIER,
                index_blob=index.BLOB, table_sha256=doc["table_sha256"], summary=summary,
                entries=entries, entries_sha256=digest(entries), limits=LIMITS.copy())


def report(root=None):
    doc, table = index.collect()
    blocks, _ = index._sources(frozen_catalogue())
    targets = _targets(table, blocks)
    receipt = _load(NAME, BLOB)
    entries = receipt["entries"] if root is None else _observe(Path(root).resolve(), targets, blocks)
    result = _package(doc, targets, entries)
    require(serialize(result) == serialize(receipt) and git_blob((serialize(result)+"\n").encode()) == BLOB,
            "special message receipt")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report(args.root)
    print(serialize(result if args.root or args.details else result["summary"]))
