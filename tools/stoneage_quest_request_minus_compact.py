"""Match ten MINUS first windows to independent compact reply records.

Compare the five recorded actor fields. Keep carried inputs, a changed
confirmation bag and failed attempts separate. An active flag can remain
set alongside its completion bit in these terminal observations.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_divergent as divergent
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_uncertain as mail
from tools import stoneage_quest_request_unpaired as writers
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_returned_effects import _inventory

SOURCES = (mail, first, branches, divergent, writers)
FIELDS = ("slots", "now", "end", "level", "field17")


def _references():
    """The location containing the preceding post belongs to the same trial."""
    for tag, path, state, fault in mail.controls():
        if tag in ("other_issue", "low_38", "no_letter"):
            yield 34, mail, path, ["controls", tag], _post(state), None, dict(fault=fault)

    path = first.PATHS[first.ORDER[1]]
    for prefix in (["route"], ["loaded", "14"], ["loaded", "15"]):
        yield 214, first, path, [*prefix, 1], None, [*prefix, 0], {}
    controls = {"other_now": 215, "other_end": 216, "both_now": 214, "arrives": 214,
                "1_factory": 214, "1_insert": 214}
    for tag, site, state, options in first.controls():
        if tag in controls:
            yield controls[tag], first, first.PATHS[site], ["controls", tag], _post(state), None, options

    for tag, site, state, field, options in branches.controls(6):
        if tag == "unnumbered":
            require(field is None, "unrelated branch field")
            yield 217, branches, branches.PATHS[site], ["6", "controls", tag], _post(state), None, options
    for tag, state, order, _, fault in divergent.cases():
        if tag == "initial":
            yield 219, divergent, divergent.PATHS[order[0]], [tag, 0], _post(state), None, dict(fault=fault)

    # The 30/6 writer follows the carried 54 contact. The isolated 54
    # request has no item 2549 and cannot supply this input.
    for key, index, previous in (((29, 1), 69, ["requests", "29"]), ((30, 6), 276, ["carried_54"]),
                                 ((54, 3), 274, None), ((69, 1), 290, ["requests", "70"])):
        tag = f"{key[0]}/{key[1]}"
        before = _post(writers.INDEPENDENT[key]) if previous is None else None
        yield index, writers, writers.WRITERS[key][0], ["writers", tag], before, previous, {}


def _confirmation(op, row, before, drift):
    selected = op["selected"]
    headers = row["headers"]
    require(row["stop"] == "return" and _same([0, *headers[0]], op["header"])
            and headers.count([1, 430]) == headers.count([12, 235]) == 1
            and _same(row["replies"], [4 if mask == 12 else mask for mask, _ in headers]),
            "changed first window or confirmation")
    phase = headers.index([1, 430])+1
    notice = headers[phase:] == [[1, 231]]
    offer = headers.index([12, 235])
    require(offer < phase-1 and _same(headers, [[32, 235]]*offer + [[12, 235]]
            + [[32, 430]]*(phase-offer-2) + [[1, 430]] + ([[1, 231]] if notice else [])), "changed page order")
    actor = before
    if drift is not None:
        require(op["index"] == 214 and drift == (phase, (2401,)), "unexpected input replacement")
        actor = [[[5, 2401]], *before[1:]]
    final = [0, 1] if drift else selected
    require(_same(row["selected"], [selected]+[None]*offer+[selected]*(phase-offer-1)
                  +[final]+([None] if notice else [])), "different opening, continuation or final selection")
    return phase, actor, notice


def _witness(op, block, row, before, options):
    drift, fault = options.get("drift"), options.get("fault")
    phase, actor, notice = _confirmation(op, row, before, drift)
    status = "reselected" if drift else "notice" if notice else fault or "complete"
    refs = block["item_numeric_refs"]
    effects = _inventory(actor, row)
    flags = block["end_set_flags"]
    if drift or notice:
        require(not fault and not flags and (not notice or len(actor[0]) == 15), "wrong interrupted control")
        requested = []
    else:
        requested = refs.get("GetItem", [])
    require(_same(row["requested"], requested) and len(row["inserted"]) == len(requested)-int(bool(fault))
            and _same([v for _, v in effects["removed"]], refs.get("DelItem", [])), "different item effect")
    actions = [["remove"] for _ in row["cleared"]]
    if requested:
        actions.append(["create"])
        if fault != "factory":
            actions.append(["insert"])
    actions.extend(["finish", flag] for flag in flags)
    _, now, end, level, field = actor
    require(_same(row["changes"], [[phase, actions]] if actions else [])
            and _same(row["post"][1:], [now, sorted(end+flags), level, field])
            and _same(sorted(set(now) & set(row["post"][2])), flags), "changed flag or confirmation phase")
    differences = [k for k, v, w in zip(FIELDS, before, op["before"], strict=True) if not _same(v, w)]
    return dict(before=before, differences=differences, same_input=not differences, status=status,
                confirmation_phase=phase, confirmation_before=actor, same_selection=drift is None,
                overlap=flags, **effects, **row)


def _join(parent, catalogue, reports):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS addresses")
    targets = {r["index"]: r for r in parent["entries"] if r["category"] == "other"}
    rows, seen = {}, set()
    for index, source, script, path, before, previous, options in _references():
        op = targets[index]
        block = catalogue[op["catalogue_index"]]
        require(op["script"] == script == block["script_path"] and op["ordinal"] == block["script_block_ordinal"]
                and op["section"] == block[positions.SECTION] and block["event_number"] == -1
                and block["raw_type"] == "ACCEPT" and not op["keyword"] and not op["display"]
                and _same(op["selected"], [op["ordinal"], op["group"]]), "foreign MINUS section")
        doc = reports[source.NAME]
        position = ["observations", *path]
        address = source.NAME, tuple(position)
        require(address not in seen, "repeated compact reply")
        seen.add(address)
        predecessor = None
        if previous is not None:
            pos = ["observations", *previous]
            prior = _at(doc, pos)
            require(prior["stop"] == "return" and before is None, "wrong predecessor")
            before = prior["post"]
            predecessor = dict(position=pos, trace=digest(prior))
        elif source is writers:
            require(_same(before, doc["independent_inputs"][path[-1]]), "different isolated writer input")
        raw = _at(doc, position)
        witness = _witness(op, block, raw, before, options)
        entry = rows.setdefault(index, dict(**op, witnesses=[]))
        entry["witnesses"].append(dict(**witness, source=source.NAME, blob=source.BLOB, position=position,
                                       trace=digest(raw), predecessor=predecessor))
    require(len(rows) == 10 and len(seen) == 18, "missing compact comparisons")
    return [rows[i] for i in sorted(rows)]


def _summary(entries):
    rows = [w for op in entries for w in op["witnesses"]]
    exact = [r for r in rows if r["same_input"] and r["status"] == "complete"]
    return dict(groups=len(entries), observations=len(rows), same_input=sum(r["same_input"] for r in rows),
                statuses=dict(Counter(r["status"] for r in rows)), same_input_complete=len(exact),
                same_input_inserted=sum(len(r["added"]) for r in exact),
                same_input_cleared=sum(len(r["removed"]) for r in exact),
                different_only=[op["index"] for op in entries if all(not r["same_input"] for r in op["witnesses"])],
                carried=sum(bool(r["predecessor"]) for r in rows), overlap=sorted(n for r in rows for n in r["overlap"]))


@cache
def _public():
    parent = positions.report()
    reports = {s.NAME: s.load_report() for s in SOURCES}
    entries = _join(parent, frozen_catalogue()["source_event_blocks"], reports)
    return serialize(dict(schema="stoneage.quest.request-minus-compact.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], replies={s.NAME: s.BLOB for s in SOURCES}),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(shared_trial=False, per_phase_reads=False, return_codes=False,
                                      field30_recorded=False, overlap_reloaded=False, native_inventory=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
