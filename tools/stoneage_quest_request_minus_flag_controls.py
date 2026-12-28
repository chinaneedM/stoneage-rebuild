"""Locate the three flag-71 MINUS openings in stored reply records.

Use only the eleven persisted mask witnesses. The other packed masks and
the split-control digest cannot supply per-address replies. Debit trials
have selections and operations but lack the numeric response sequence.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_debit_exceptions as debit
from tools import stoneage_quest_request_flag_71 as flag
from tools import stoneage_quest_request_flag_masks as masks
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_returned_effects import _inventory


FIELDS = ("slots", "now", "end", "level", "field17")


def _address(op, source, position, raw, before):
    diff = [k for k,a,b in zip(FIELDS, op["before"], before, strict=True) if not _same(a,b)]
    return dict(source=source.NAME, blob=source.BLOB, position=position, trace=digest(raw),
                before=before, differences=diff, same_input=not diff)


def _compact(op, block, before, row, fault=None):
    choice = op["selected"]
    require(_same(row["selected"][0], choice) and _same([0, *row["headers"][0]], op["header"])
            and row["stop"] == "return", "different first selection or header")
    effects = _inventory(before, row)
    if _same(row["replies"], [8]):
        require(_same(row, flag._idle(1, before, True)) and fault is None, "changed independent refusal")
        status, phase, flags = "declined", None, []
    else:
        pages = len(row["headers"])-2
        phase = pages+2
        require(pages >= 0 and _same(row["headers"], [[32,235]]*pages+[[12,235],[1,430]])
                and _same(row["replies"], [32]*pages+[4,1])
                and _same(row["selected"], [choice]+[None]*pages+[choice,choice]),
                "wrong confirmation sequence")
        refs = block["item_numeric_refs"]
        requested = refs.get("GetItem", [])
        cleared = [s for item in refs.get("DelItem", []) for s,n in before[0] if n == item]
        require(_same(row["cleared"], cleared) and _same(row["requested"], requested)
                and len(row["inserted"]) == len(requested)-int(bool(fault)), "different material observation")
        ops = [["remove"] for _ in cleared]
        if requested:
            ops.append(["create"])
            if fault != "factory":
                ops.append(["insert"])
        flags = op["finish_operands"]
        ops.extend(["finish", n] for n in flags)
        require(_same(row["changes"], [[phase,ops]] if ops else [])
                and _same(row["post"][1:], [before[1], before[2]+flags, *before[3:]]),
                "different confirmation effects")
        status = fault or "complete"
    return dict(status=status, confirmation_phase=phase, finish_calls=flags, same_selection=True,
                fault=fault, **effects, **row)


def _debits(op, data):
    # The explicit inputs and trial rows occupy the same absolute index.
    cases = iter(debit._cases(flag.A))
    for i, (inp, trial) in enumerate(zip(data["inputs"], data["trials"], strict=True)):
        path, tag, raw = trial
        require(_same(inp[:2], [path, tag]), "misaligned debit receipt")
        if path != flag.A:
            continue
        case = next(cases, None)
        require(case is not None, "extra debit trial")
        label, state, fault = case
        before = _post(state)
        require(_same(inp, [path, label, before, fault]) and _same(raw["selected"], [op["selected"]]*3),
                "wrong debit case or owner")
        result = debit._check(path, state, fault, raw)
        ref = _address(op, debit, ["trials", i, 2], raw, before)
        yield dict(**ref, input_position=["inputs",i], input_trace=digest(inp), tag=tag, fault=fault,
                   status=result, replies=None, headers=None, overlap=sorted(set(raw["post"][1]) & set(raw["post"][2])),
                   **_inventory(before, raw), **{k:raw[k] for k in
                       ("selected","ops","cleared","requested","inserted","stop","post")})
    require(next(cases, None) is None, "missing debit control")


def _join(parent, matrix, history, exceptions):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS positions")
    catalogue = frozen_catalogue()["source_event_blocks"]
    require(matrix["script"] == flag.A == debit.KING and matrix["prior"] == flag.BLOB
            and debit.BLOB in history["sources"] and _same(matrix["bit_items"], list(masks.ITEMS))
            and _same(history["order"], list(flag.ORDER)) and _same(history["before"], _post(flag.SEED))
            and flag._check_owners(history["flag_positions"]) == history["owner_sections"], "different flag source")
    flag._contrast(history["independent"])
    targets = {}
    for op in parent["entries"]:
        if op["script"] != flag.A:
            continue
        k = op["ordinal"]
        block = catalogue[op["catalogue_index"]]
        require(k not in targets and op["category"] == "other" and op["status"] == "selected"
                and op["keyword"] is False and not op["display"] and op["case"] == "standard"
                and _same(op["selected"], [k,1]) and _same(op["physical_selected"], op["selected"])
                and _same([block["script_path"], block["script_block_ordinal"], block["event_number"],
                           block["raw_type"]], [flag.A,k,-1,"ACCEPT"])
                and block[positions.SECTION] == op["section"] == matrix["sections"][k], "different flag group")
        flags = [n for index, _, verb, n in history["flag_positions"]
                 if index == op["catalogue_index"] and verb == "finish"]
        targets[k] = dict(**op, finish_operands=flags, witnesses=[], controls=[], redirects=[], debit_trials=[])
    require(set(targets) == {1,3,5}, "missing flag group")

    def add(k, src, pos, before, row, fault=None, **detail):
        op = targets[k]
        ref = _address(op, src, pos, row, before)
        witness = _compact(op, catalogue[op["catalogue_index"]], before, row, fault)
        op["witnesses" if ref["same_input"] else "controls"].append(dict(**ref, **detail, **witness))

    require(len(matrix["witnesses"]) == 11 and matrix["summary"]["inputs"] == len(masks.MASKS),
            "different stored mask scope")
    for i, sample in enumerate(matrix["witnesses"]):
        before, mask, raw = sample["before"], sample["mask"], sample["trace"]
        require(_same(before, _post(masks._start(mask))), "different packed slots")
        k = raw["selected"][0][0]
        if k not in targets:
            require(k in (2,4), "unexpected mask choice")
            continue
        require(_same(before, targets[k]["before"]) and raw["decline"] is False, "different mask input")
        add(k, masks, ["witnesses",i,"trace"], before, raw, mask=mask, input_position=["witnesses",i,"before"])
    require(all(len(op["witnesses"]) == 1 for op in targets.values()), "missing or repeated stored mask")

    for i, (before, raw) in enumerate(history["independent"]):
        if 123 not in before[2]:
            add(1, flag, ["independent",i,1], before, raw, input_position=["independent",i,0])
        else:
            ref = _address(targets[1], flag, ["independent",i,1], raw, before)
            targets[1]["redirects"].append(dict(**ref, input_position=["independent",i,0],
                                                same_selection=False, **raw))
    for tag in ("normal","factory","insert"):
        rows = history["routes"][tag]["rows"]
        pos = ["routes",tag,"rows"]
        require(rows[0]["decline"] is rows[2]["decline"] is True
                and _same(rows[1], flag._idle(1, rows[0]["post"])), "broken carried bag")
        add(3, flag, [*pos,0], history["before"], rows[0], input_position=["before"])
        add(1, flag, [*pos,2], rows[1]["post"], rows[2], None if tag == "normal" else tag,
            input_position=[*pos,1,"post"], previous_trace=digest(rows[1]))
    targets[1]["debit_trials"] = list(_debits(targets[1], exceptions))
    normal, = [r for r in targets[1]["debit_trials"] if r["same_input"] and not r["fault"]]
    stored = targets[1]["witnesses"][0]
    require(all(_same(normal[k], stored[k]) for k in ("selected","cleared","requested","inserted","post","stop"))
            and _same(normal["ops"], stored["changes"][0][1]), "different normal debit observation")
    return list(targets.values())


def _summary(entries):
    same = [w for op in entries for w in op["witnesses"]]
    other = [w for op in entries for w in op["controls"]]
    trials = [w for op in entries for w in op["debit_trials"]]
    return dict(groups=len(entries), witnesses=len(same), statuses=dict(Counter(w["status"] for w in same)),
                cleared_slots=sum(len(w["removed"]) for w in same), inserted_slots=sum(len(w["added"]) for w in same),
                controls=len(other), differences=dict(Counter(k for w in other for k in w["differences"])),
                redirects=sum(len(op["redirects"]) for op in entries),
                debit_trials=len(trials), same_input_debits=sum(w["same_input"] for w in trials),
                debit_conflicts=sum(bool(w["overlap"]) for w in trials))


@cache
def _public():
    parent = positions.report()
    matrix = _load(masks.NAME, masks.BLOB)
    entries = _join(parent, matrix, _load(flag.NAME, flag.BLOB), _load(debit.NAME, debit.BLOB))
    return serialize(dict(schema="stoneage.quest.request-minus-flag-controls.r1",
                          sources=dict(positions=parent["sha256"], masks=masks.BLOB, flag=flag.BLOB, debit=debit.BLOB),
                          entries=entries, summary=_summary(entries), sha256=digest(entries),
                          limits=dict(expanded_masks=False, inferred_replies=False, reachable_start=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    doc = report()
    print(serialize(doc if parser.parse_args().details else {k:doc[k] for k in ("summary","sha256")}))
