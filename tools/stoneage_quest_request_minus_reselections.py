"""Attribute changed selections without moving a grant to the opening group.

HANDOFF retains ordinals only. REMAINING also records the selected group.
A changed test inventory is distinct from a removal by the callback.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_minus_handoff as handoff
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_remaining as remaining
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _selection(row, trial, kind):
    if kind == "handoff":
        require(not trial["modified_break"] and trial["starts_at_target"] and not trial["ends_at_target"]
                and _same(trial["scans"][0], row["ordinal"]) and trial["change_at"] is not None
                and not trial["added"] and not trial["removed"], "not an original changed HANDOFF")
        return trial["scans"][-1], None, trial["supplied_slots"]
    require(kind == "remaining" and not trial["same_selection"] and trial["trial"] == "changed"
            and _same(trial["selection"][:2], [row["selected"]]*2), "not a changed REMAINING trial")
    i, g = trial["selection"][2]
    require(type(g) is int and not _same([i, g], row["selected"])
            and (g == -1 if i == -1 else g > 0), "wrong changed group")
    return i, g, trial["confirmation_slots"]


def _locate(row, trial, kind, blocks, offers):
    p = row["script"]
    i, g, supplied = _selection(row, trial, kind)
    require(type(i) is int and i >= -1 and _same(row["selected"], row["physical_selected"])
            and p != positions.openings.roster.GAP[0], "unreviewed ordinal mapping")
    role, target, owner = "none", None, None
    if i >= 0:
        require((p,i) in blocks, "unknown final selection")
        b = blocks[p,i]
        role = b["raw_type"]
        require(role in ("MESSAGE","ACCEPT"), "unknown final type")
        owner = dict(ordinal=i, group=g, section=b[positions.SECTION], number=b["event_number"])
        if role == "ACCEPT":
            require(kind == "remaining" and (p,i,g) in offers, "unbound changed offer")
            r = offers[p,i,g]
            require(r["section"] == owner["section"] and owner["number"] == -1
                    and _same(r["selected"], [i,g]) and r["keyword"] is False
                    and _same([r["before"][0], r["before"][3]], [supplied,trial["input"]["level"]])
                    and _same(trial["input"]["keyword"], 0) and _same(trial["late_word"], 0)
                    and _same(trial["input"]["gold"], row["fixture_gold"]) and not trial["writes"],
                    "different changed offer input")
            target = dict(**{k:r[k] for k in ("index","input_index","source","blob","position","trace","category")},
                          unknown=row["unknown"])
    require(bool(trial["added"]) == (role == "ACCEPT")
            and (role == "ACCEPT" or not trial["removed"]), "wrong changed effect")
    return dict(index=row["index"], script=p, initial=row["selected"], first_section=row["section"],
                archive=kind, **{k:trial[k] for k in ("source","blob","position","trace","removed","added","stop")},
                supplied=supplied, final_type=role, final=owner, comparable_opening=target)


def _rows(base, archives, catalogue):
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in catalogue}
    refs = {r["index"]:r for r in base}
    offers = {(r["script"],r["ordinal"],r["group"]):r for r in base if r["status"] == "selected"}
    seen, result = set(), []
    for kind, entries in archives.items():
        for r in entries:
            require(type(r["index"]) is int and r["index"] in refs
                    and all(_same(r[k],v) for k,v in refs[r["index"]].items()), "wrong original opening")
            for w in r["witnesses"]:
                if kind == "remaining" and w["same_selection"]:
                    continue
                if kind == "handoff" and (not w["starts_at_target"] or w["ends_at_target"]):
                    continue
                key = w["source"], serialize(w["position"])
                require(key not in seen, "repeated changed selection")
                seen.add(key)
                result.append(_locate(r,w,kind,blocks,offers))
    require(len(result) == 43, "changed reselection count")
    return sorted(result, key=lambda r: (r["index"], r["position"]))


@cache
def _public():
    parent = positions.report()
    files = dict(handoff=handoff.report(), remaining=remaining.report())
    rows = _rows(parent["entries"], {k:v["entries"] for k,v in files.items()},
                 frozen_catalogue()["source_event_blocks"])
    summary = dict(trials=len(rows), groups=len({r["index"] for r in rows}),
                   outcomes={k:dict(Counter(r["final_type"] for r in rows if r["archive"] == k)) for k in files},
                   comparisons=[[r["index"], r["comparable_opening"]["index"]] for r in rows
                                if r["comparable_opening"]],
                   removed=sum(len(r["removed"]) for r in rows), added=sum(len(r["added"]) for r in rows))
    return serialize(dict(schema="stoneage.quest.request-minus-reselections.r1", entries=rows,
                          sources=dict(positions=parent["sha256"], **{k:v["sha256"] for k,v in files.items()}),
                          summary=summary, sha256=digest(rows), limits=dict(same_actor=False, independent_reply=False,
                          gameplay=False, player_write=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else {k:data[k] for k in ("summary","sha256")}))
