"""Bind ordinary MINUS openings to the separate, interrupted service trials.

The two receipts use the same declared starting vector. Button 8 branches
off the offer. A recorded slot callback gives no returned player state.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_service_decisions as decisions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _openings(rows, doc):
    source = positions.openings
    keys = source._keys(source._targets())
    offsets = {k:i for i,k in enumerate(keys)}
    wanted = iter(rows)
    cases = source._cases(keys, doc["inputs"])
    for index, ((key, tag, state, word), scan) in enumerate(zip(cases, doc["scans"], strict=True)):
        if tag != "standard":
            continue
        row = next(wanted, None)
        require(row is not None and _same(row["index"], index), "different opening order")
        if row["category"] != "service_decisions":
            continue
        n = offsets[key]
        require(_same(list(decisions._key(row)), list(key)) and word is row["keyword"] is False
                and row["case"] == tag and row["status"] == "selected"
                and _same(row["before"], _post(state)) and _same(row["input_index"], n)
                and _same(row["input_position"], ["inputs", n]) and _same(row["position"], ["scans", index])
                and row["input_trace"] == digest(doc["inputs"][n]) and row["trace"] == digest(scan)
                and row["source"] == source.NAME and row["blob"] == source.BLOB, "different opening address or input")
        checks, group, header, display = scan
        selected = list(key[1:])
        require(_same([row["selected"], row["physical_selected"], [checks[-1],group]], [selected]*3)
                and _same(row["selected_catalogue_index"], row["catalogue_index"])
                and row["selected_section"] == row["section"] and row["selected_type"] == "ACCEPT"
                and _same(row["selected_number"], -1)
                and _same(row["header"], header) and _same(row["display"], display) and not display,
                "different opening group or header")
        yield row, scan
    require(next(wanted, None) is None, "extra opening")


def _path(scans, scan, stop):
    checks, group, header, _ = scan
    values = [-1]*(len(checks)-1)+[group]
    check = "ExChangeManEventCheck"
    require(_same(scans[0], [None, checks*2, {check:values*2}, header, "return", [], [], []]),
            "different repeated selection")
    fork = 1
    if _same(header, [0,32,235]):
        require(_same(scans[1], [32, [], {}, decisions.OFFER, "return", [], [], []]), "missing offer page")
        fork = 2
    require(_same(scans[fork-1][3], decisions.OFFER)
            and _same(scans[fork], [8, [], {}, None, "return", [], [], []]), "different refusal")
    pages = scans[fork+1:-1]
    require(pages, "no confirmation")
    for i, page in enumerate(pages):
        expected = decisions.FINAL if i == len(pages)-1 else [0,32,430]
        require(_same(page, [4 if i == 0 else 32, checks, {check:values}, expected, "return", [], [], []]),
                "different confirmation page")
    last = scans[-1]
    require(_same(last[:2], [1, checks*2]) and _same(last[2][check], values*2)
            and _same(last[2]["EventFile"], [group]) and _same(last[2]["ItemFullCheck"], [1])
            and "AcceptDel" not in last[2] and _same(last[3:5], [None, stop]), "unverified final group or stop")
    return fork


def _bind(opening, scan, trial_index, trial, row, block):
    decisions.check_observation(row, position=trial_index)
    require(row["source"] == "ordinary" and row["status"] == "service_stop" and not row["roster"]
            and "post" not in row and all(_same(opening[k], row[k])
                for k in ("script", "ordinal", "group", "section", "before", "header"))
            and _same(trial, [row["scans"], row["reads_sha256"]]), "different service trial or starting vector")
    require(_same([block["script_path"], block["script_block_ordinal"], block[decisions.SECTION],
                   block["raw_type"], block["event_number"]],
                  [row["script"], row["ordinal"], row["section"], "ACCEPT", -1])
            and row["service"] in block["source_operations"]
            and row["stop"] == {"GetRandItem":decisions.RANDOM, "GetPet":decisions.PET}.get(row["service"]),
            "unrelated service section")
    scans, reads = trial
    fork = _path(scans, scan, row["stop"])
    final = scans[-1]
    ops, cleared, retired = final[5:]
    declared = block["item_numeric_refs"].get("DelItem", [])
    entered = "EventDelItem" in final[2]
    if entered:
        require(declared and _same(final[2]["EventDelItem"], [1]), "different debit result")
    debit = ("slot_cleared" if cleared else "returned_without_clear") if entered else "not_entered"
    expected = [[["remove"]], [5], [1005]] if debit == "slot_cleared" else [[], [], []]
    slots = [pair for pair in opening["before"][0] if pair[0] in cleared]
    require(debit == row["debit"] and _same(final[5:], expected) and len(slots) == len(cleared)
            and all(item in declared for _,item in slots), "different slot observations")
    pos = ["trials", trial_index]
    path = [i for i in range(len(scans)) if i != fork]
    return dict(**opening, decision=dict(source=decisions.NAME, blob=decisions.BLOB, position=pos,
                trace=digest(trial), reads_sha256=reads), service=row["service"], stop=row["stop"],
                decline=dict(position=[*pos,0,fork], from_scan=fork-1, reply=8, stop=scans[fork][4]),
                scan_indices=path, headers=[scans[i][3] for i in path[:-1]], replies=[scans[i][0] for i in path[1:]],
                final_selection=[final[1][-1], final[2]["ExChangeManEventCheck"][-1]],
                final_checks=final[2], debit=debit, declared_debit=declared,
                ops=ops, cleared=cleared, retired=retired, slot_items=slots,
                service_return_observed=False, post_observed=False)


def _join(openings, doc, rows):
    catalogue = frozen_catalogue()["source_event_blocks"]
    references = {}
    for i, (trial, row) in enumerate(zip(doc["trials"], rows, strict=True)):
        if row["source"] == "ordinary":
            key = decisions._key(row)
            require(key not in references, "repeated ordinary group")
            references[key] = (i, trial, row)
    result = []
    for opening, scan in openings:
        key = decisions._key(opening)
        index = opening["catalogue_index"]
        require(key in references and type(index) is int and 0 <= index < len(catalogue),
                "missing or repeated ordinary opening")
        result.append(_bind(opening, scan, *references.pop(key), catalogue[index]))
    require(not references and len(result) == 35, "different ordinary service scope")
    return result


def _summary(rows):
    return dict(groups=len(rows), sections=len({r["catalogue_index"] for r in rows}),
                scripts=len({r["script"] for r in rows}), distinct_trial_payloads=len({r["decision"]["trace"] for r in rows}),
                decision_scans=sum(len(r["scan_indices"])+1 for r in rows), declines=len(rows),
                before_offer=[r["index"] for r in rows if r["replies"][0] == 32],
                after_offer=[r["index"] for r in rows if 32 in r["replies"][1:]],
                stops=dict(Counter(r["stop"] for r in rows)), debits=dict(Counter(r["debit"] for r in rows)),
                declared_not_entered=[r["index"] for r in rows if r["declared_debit"] and r["debit"] == "not_entered"],
                service_returns=0, returned_states=0)


@cache
def _public():
    parent = positions.report()
    openings = _openings(parent["entries"], positions.openings.collect())
    doc, rows = decisions.collect()
    entries = _join(openings, doc, rows)
    return serialize(dict(schema="stoneage.quest.request-minus-services.r1",
                          sources=dict(positions=parent["sha256"], openings=positions.openings.BLOB,
                                       decisions=decisions.BLOB, entries_sha256=doc["entries_sha256"]),
                          entries=entries, summary=_summary(entries), sha256=digest(entries),
                          limits=dict(service_execution=False, award=False, completion=False, rollback=False,
                                      player_write=False, gameplay_enabled=False)))


def report(*, index=None):
    data = json.loads(_public())
    if index is not None:
        matches = [r for r in data["entries"] if type(index) is int and r["index"] == index]
        require(len(matches) == 1, "expected an ordinary service scan index")
        return matches[0]
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int)
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as exc:
        parser.error(str(exc))
    print(serialize(result if args.index is not None else {k:result[k] for k in ("summary","sha256")}))
