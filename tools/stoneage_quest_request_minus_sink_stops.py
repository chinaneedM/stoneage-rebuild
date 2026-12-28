"""Locate four unnumbered SINK offers against twenty interrupted trials.

The archive retains two selections and the calls preceding the NPC service.
It has no final selection, service return, or post state. Repeated input
and result values on different scripts remain separate observations.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_debit_exceptions as exceptions
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FIELDS = ("slots", "now", "end", "level", "field17")


def _owner(op, b, line, q18):
    path, ordinal, number, section, form, operand_hash = line
    scripts = [(i, r) for i, r in enumerate(q18["original_script_rows"]) if r["path"] == path]
    sites = [(i, r) for i, r in enumerate(q18["active_changeevent_npc_rows"]) if r["script"] == path]
    require(len(scripts) == len(sites) == 1 and scripts[0][1]["original_sha256"] == b["source_file_sha"]
            and path == op["script"] == b["script_path"] and section == op["section"] == b[positions.SECTION]
            and _same([ordinal, op["ordinal"], b["script_block_ordinal"], op["group"]], [3, 3, 3, 1])
            and b["raw_type"] == op["selected_type"] == "ACCEPT" and b["event_number"] == -1
            and op["category"] == "other" and op["status"] == "selected" and not op["keyword"]
            and _same(op["selected"], [3, 1]) and _same(op["physical_selected"], op["selected"])
            and _same(op["header"], [0, 12, 235]), "foreign script, section, group or opening")
    refs = b["item_numeric_refs"]
    require(form == "empty_last_field" and b["source_type_line"] < number
            and _same(b["has_noninteger_operation_arguments"], ["DelItem"])
            and _same(refs["DelItem"], list(exceptions.NUMERIC[path])) and _same(refs["GetItem"], [2708])
            and _same(op["before"][0], [[5, refs["predicate_ITEM"][0]]])
            and b["source_operations"].get("NpcWarp") == 1, "different debit or service source")
    return dict(script_position=["original_script_rows", scripts[0][0]], script_sha256=b["source_file_sha"],
                site_position=["active_changeevent_npc_rows", sites[0][0]], site_trace=digest(sites[0][1]),
                line=number, form=form, operand_sha256=operand_hash)


def _effects(before, fault, row, refs):
    """Compare removal order and physical callbacks only up to the stop."""
    slots = before[0]
    removed = [[slot, n] for item in refs["DelItem"] for slot, n in slots if n == item]
    expected = [["remove"] for _ in removed] + [["create"]]
    if fault != "factory":
        expected.append(["insert"])
    require(len(removed) == len(slots) == len(dict(slots))
            and _same(row["cleared"], [n for n, _ in removed])
            and _same(row["requested"], refs["GetItem"]) and _same(row["ops"], expected)
            and _same(row["inserted"], [] if fault else [5]), "unverified pre-stop callbacks")
    added = [[n, row["requested"][0]] for n in row["inserted"]]
    return dict(removed=removed, added=added, reused_slots=[n for n, _ in added if n in row["cleared"]])


def _witness(op, refs, i, vector, input_row, trial):
    tag, state, fault = vector
    path, key, row = trial
    before = input_row[2]
    require(_same(input_row, [op["script"], tag, _post(state), fault])
            and _same([path, key], [op["script"], tag]), "different script, tag, fault or input")
    require(set(row) == {"selected", "stop", "ops", "requested", "inserted", "cleared"}
            and row["stop"] == exceptions.SERVICE and _same(row["selected"], [op["selected"]] * 2),
            "different selection or unsupported continuation")
    differences = [k for k, x, y in zip(FIELDS, before, op["before"], strict=True) if not _same(x, y)]
    require(differences == (["slots"] if tag in ("reverse", "duplicate") else []), "wrong input comparison")
    return dict(source=exceptions.NAME, blob=exceptions.BLOB, index=i, position=["trials", i],
                trace=digest(trial), result_trace=digest(row), input_position=["inputs", i],
                input_trace=digest(input_row), tag=tag, before=before, fault=fault,
                same_input=not differences, differences=differences, **_effects(before, fault, row, refs), **row)


def _join(parent, catalogue, data, q18):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS opening ledger")
    targets = [r for r in parent["entries"] if r["script"] in exceptions.SINK
               and _same(r["selected"], [3, 1])]
    require([r["script"] for r in targets] == list(exceptions.SINK)
            and _same([r["index"] for r in targets], [94, 104, 115, 126]), "missing or repeated opening")
    selected = {}
    for j, line in enumerate(data["lines"]):
        if line[0] in exceptions.SINK:
            require(line[0] not in selected, "repeated exception line")
            selected[line[0]] = (j, line)
    entries = []
    seen = set()
    for op in targets:
        path = op["script"]
        b = catalogue[op["catalogue_index"]]
        j, line = selected[path]
        owner = _owner(op, b, line, q18)
        rows = [(i, inp, trial) for i, (inp, trial) in enumerate(zip(data["inputs"], data["trials"], strict=True))
                if inp[0] == path or trial[0] == path]
        witnesses = []
        for (i, inp, trial), vector in zip(rows, exceptions._cases(path), strict=True):
            require(i not in seen, "reused physical trial")
            seen.add(i)
            witnesses.append(_witness(op, b["item_numeric_refs"], i, vector, inp, trial))
        entries.append(dict(**op, owner=owner, line_position=["lines", j], line_trace=digest(line),
                            witnesses=witnesses))
    require(seen == set(range(20)) and len(data["trials"]) == 34
            and all(r[0] == exceptions.KING for r in data["trials"][20:])
            and git_blob((serialize(data)+"\n").encode()) == exceptions.BLOB, "changed exception positions or data")
    return entries


def _summary(entries):
    rows = [w for op in entries for w in op["witnesses"]]
    same = [w for w in rows if w["same_input"]]
    return dict(groups=len(entries), observations=len(rows), result_traces=len({w["result_trace"] for w in rows}),
                tags=dict(Counter(w["tag"] for w in rows)), stops=dict(Counter(w["stop"] for w in rows)),
                same_input=len(same), same_input_normal=sum(w["fault"] is None for w in same),
                different_input=len(rows)-len(same), cleared=sum(len(w["removed"]) for w in rows),
                inserted=sum(len(w["added"]) for w in rows), reused=sum(len(w["reused_slots"]) for w in rows),
                same_input_cleared=sum(len(w["removed"]) for w in same),
                same_input_inserted=sum(len(w["added"]) for w in same),
                insert_calls=sum(["insert"] in w["ops"] for w in rows),
                posts=sum("post" in w for w in rows))


@cache
def _public():
    parent = positions.report()
    entries = _join(parent, frozen_catalogue()["source_event_blocks"], exceptions.collect(), _report("18"))
    return serialize(dict(schema="stoneage.quest.request-minus-sink-stops.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], exceptions=exceptions.BLOB, q18=REPORTS["18"]),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(shared_trial=False, trial_headers_recorded=False, final_selection=False,
                                      return_assumed=False, post_service_state=False, empty_field_interpreted=False,
                                      live_presence=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
