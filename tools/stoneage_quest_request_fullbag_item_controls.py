"""Compare five archived event-4 debit returns and the two indexed at opening 17.

The chain input comes from its own predecessor. Independent controls have
their own starting flags and failure settings, even for identical row hashes.
Only the numeric quantity portion of the full-bag receipt is used.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_debit_operands as debits
from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_finish_calls as finish
from tools import stoneage_quest_request_fullbag as fullbag
from tools import stoneage_quest_request_quantity as quantity
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


PREFIX = ["observation", "entrance"]
SLOTS = [[i, 2417] for i in range(5, 20)]
CHAINS = ("full_relay", "full_interlock")
CONTROLS = ("without-flag", "end-factory", "end-insert")
INDEXED = {"full_relay": 50, "without-flag": 52}


def _cases(data):
    """Locate every saved debit return in the entrance receipt."""
    trials = list(entrance.controls())
    require(digest([asdict(c) for c in trials]) == data["inputs_sha256"], "different control inputs")
    controls = {c.tag: c for c in trials}
    positions = {("chains", k, i) for k, rows in data["chains"].items() for i, r in enumerate(rows)
                 if any("EventDelItem" in a[4] for a in r.get("attempts", []))}
    positions.update(("controls", k) for k, r in data["controls"].items()
                     if any("EventDelItem" in a[4] for a in r["attempts"]))
    require(positions == {("chains", k, 2) for k in CHAINS} | {("controls", k) for k in CONTROLS},
            "changed debit return coverage")
    for name in CHAINS:
        path = [*PREFIX, "chains", name]
        prior, raw = data["chains"][name][1:3]
        require(entrance.BLOCKED[name][2] == entrance.FIRST and prior["stop"] == "return"
                and _same(prior["inserted"], list(range(5, 20))) and _same(prior["requested"], [2417]*15),
                "different chain issue")
        previous = dict(position=[*path, 1], trace=digest(prior))
        yield name, [*path, 2], raw, prior["post"], previous, None
    for name in CONTROLS:
        trial = controls[name]
        require(trial.path == entrance.FIRST and trial.drift is None and trial.option == 4,
                "different control owner")
        yield name, [*PREFIX, "controls", name], data["controls"][name], _post(trial.start), None, trial.fault


def _observe(name, position, raw, before, previous, fault):
    active = [] if name == "without-flag" else [4]
    require(_same(before, [SLOTS, active, [], 1, 20]) and (previous is not None) == (name in CHAINS)
            and fault == {"end-factory": "factory", "end-insert": "insert"}.get(name),
            "wrong input flags or failure control")
    finish._pages([0, 1], raw)
    require(_same(raw["replies"], [4, 1]) and raw["decline"] is (name in CHAINS)
            and _same(raw["requested"], [2418]) and _same(raw["inserted"], [])
            and _same(raw["cleared"], []) and _same(raw["post"], [SLOTS, [], [4], 1, 20]),
            "different inventory or completion")
    # The retired handle refers to the attempted new item. All original
    # slots are still occupied. Factory failure never reached insertion.
    inserted_call = fault != "factory"
    retired = [2001] if inserted_call else []
    ops = [["create"]] + ([["insert"]] if inserted_call else []) + [["clear", 4], ["finish", 4]]
    returns = dict(ExChangeManEventCheck=[1, 1], ItemFullCheck=[1], EventFile=[1],
                   EventDelItem=[1], EventAddItem=[0], AcceptDel=[1])
    require(_same(raw["changes"], [[2, ops]]) and _same(raw["attempts"], [[2, [0], 0, retired, returns]]),
            "changed debit, insert or retirement")
    phase, flags, cleared_before_add, retired_new, calls = raw["attempts"][0]
    return dict(case=name, source=sequence.NAME, position=position, trace=digest(raw), previous=previous,
                before=before, fault=fault, post=raw["post"], changes=raw["changes"], phase=phase,
                requested=raw["requested"], inserted=raw["inserted"], cleared=raw["cleared"],
                deletion_flags=flags, cleared_before_add=cleared_before_add, retired_new=retired_new,
                insert_attempted=inserted_call, returns=calls)


def _bind(rows, entries, section):
    """Join by receipt address, never by trace or final state."""
    require(len(entries) == 136, "changed finish scope")
    by_position = {serialize(r["position"]): r for r in rows}
    seen = set()
    for i, ref in enumerate(entries):
        if ref["index"] != 17 and (ref["script"], ref["ordinal"]) != (entrance.FIRST, 0):
            continue
        row = by_position.get(serialize(ref["position"]))
        require(row is not None and INDEXED.get(row["case"]) == i and ref["source"] == sequence.NAME
                and ref["blob"] == sequence.BLOB and ref["trace"] == row["trace"]
                and _same([ref[k] for k in finish.OWNER], [17, 4, entrance.FIRST, 0, 1, section])
                and ref["encoding"] == "direct" and ref["control"] == "normal" and row["fault"] is None,
                "different endpoint owner or address")
        witness = row["case"] == "without-flag"
        interval = None if witness else dict(kind="multiple", name="full_relay")
        require(ref["opening_witness"] is witness and _same(ref["interval"], interval)
                and ref["clear_inactive"] is witness and _same(ref["now_removed"], row["before"][1])
                and _same(ref["end_added"], [4]) and _same(ref["finish_calls"], [[2, 3, 4]])
                and all(_same(ref[k], row[k]) for k in ("before", "post", "changes", "requested", "inserted", "cleared")),
                "different endpoint input or effect")
        seen.add(row["case"])
    require(seen == INDEXED.keys(), "missing opening or interval")
    return [dict(r, finish_position=INDEXED.get(r["case"])) for r in rows]


def _quantity(data, source, experiments):
    require(_same(data["source"]["terms"], [[2417, 15]]) and data["source"]["path"] == entrance.FIRST
            and _same(data["source"]["ordinal"], 0) and data["sequence_blob"] == sequence.BLOB
            and data["source"]["section_sha256"] == source["section"]
            and _same(source["terms"], data["source"]["terms"]) and source["role"] == "ACCEPT"
            and _same(source["number"], 4), "different quantity declaration")
    short, full = data["windows"]
    fourteen = experiments["controls"]["fourteen"]
    require(_same([short["held"], short["ordinal"], short["deletion"]], [14, 1, None])
            and _same(fourteen["selected"], [[1, 1], [1, 1], None]) and _same(fourteen["attempts"], [])
            and _same(fourteen["post"], [SLOTS[:-1], [4], [], 1, 20])
            and _same([full["held"], full["ordinal"], full["deletion"]], [15, 0, data["direct"][2]]),
            "quantity window mismatch")
    require(_same(data, quantity.source_scope()), "different independent quantity controls")
    return dict(short_position=[*PREFIX, "controls", "fourteen"], short_trace=digest(fourteen),
                windows=data["windows"], direct=data["direct"], trace=data["trace_sha256"])


@cache
def _public():
    doc, prior = sequence.load_report(), finish.report()
    data = doc["observation"]["entrance"]
    source = debits.by_section()[entrance.FIRST, 0]
    controls = _quantity(fullbag.load_report()["quantity"], source, data)
    rows = _bind([_observe(*args) for args in _cases(data)], prior["entries"], source["section"])
    groups = {}
    for row in rows:
        groups.setdefault(row["trace"], []).append(row["case"])
    pairs = [cases for cases in groups.values() if len(cases) > 1]
    require(pairs == [list(CHAINS), ["without-flag", "end-insert"]], "different equal-trace groups")
    summary = dict(positions=len(rows), indexed=len(INDEXED), additional=len(rows)-len(INDEXED),
                   traces=len(groups), active=sum(bool(r["before"][1]) for r in rows),
                   faults=dict(Counter(r["fault"] for r in rows if r["fault"])),
                   insert_attempts=sum(r["insert_attempted"] for r in rows),
                   retired_new=sum(len(r["retired_new"]) for r in rows),
                   cleared=sum(len(r["cleared"]) for r in rows), inserted=sum(len(r["inserted"]) for r in rows),
                   quantity_controls=len(controls["direct"]))
    sources = dict(sequence=sequence.BLOB, fullbag=fullbag.BLOB, debit=debits.BLOB,
                   finish_sha256=prior["sha256"], control_inputs=data["inputs_sha256"])
    result = dict(schema="stoneage.quest.request-fullbag-item-controls.r1", sources=sources,
                  declaration=source, comparison_opening=17, entries=rows, equal_traces=pairs,
                  quantity=controls, summary=summary, limits=dict(direct_is_window=False,
                  other_sections=False, flag_one_observed_in_window=False, player_write=False, gameplay=False))
    result["sha256"] = digest(result)
    return serialize(result)


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else
                    {k: result[k] for k in ("summary", "equal_traces", "sha256")}))
