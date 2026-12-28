"""Match MINUS initial choices to the seven digest-bound WINDOWS batches.

The receipts store ordered array digests, not raw per-call traces. A bag
index counts selector-only controls too. An effect index counts only the
original dialogues. Neither is a JSON path inside the batch.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_exchange_outcomes as outcomes
from tools import stoneage_quest_exchange_sites as sites
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


UNKNOWN = ["now", "end", "level", "field17", "keyword", "gold"]


def _sections(parent, matrix, old, windows):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS positions")
    blocks, _, kinds = sites._sections(frozen_catalogue(), old, windows)
    require(matrix["sources"] == {p.name:h for p,h in outcomes.SHA256.items()}, "different site batches")
    owners = {}
    for i, row in enumerate(matrix["rows"]):
        if not row["windows"]:
            continue
        key = row["path"], row["ordinal"]
        require(type(key[1]) is int and key in kinds and key not in owners
                and row["section_sha256"] == blocks[key][positions.SECTION], "unverified section")
        owners[key] = (i, row)
    require(owners.keys() == kinds.keys() and len(owners) == 22, "incomplete site scope")
    level = old["protocol"]["level"]
    targets = {}
    for op in parent["entries"]:
        key = op["script"], op["ordinal"]
        if key not in owners or op["category"] != "prior_exchange":
            continue
        i, row = owners[key]
        group = (*key, op["group"])
        kind = kinds[key]
        protocol = "acknowledge" if kind == "ack_only" else "confirm"
        require(group not in targets and row["section_sha256"] == op["section"]
                and op["status"] == "selected" and op["case"] == "standard"
                and _same(op["selected"], list(group[1:])) and _same(op["physical_selected"], op["selected"])
                and _same(op["header"], windows["windows"][protocol][0]), "different initial choice")
        site = dict(source=SITE_RECEIPT, blob=SITE_BLOB, position=["matrix","rows",i],
                    trace=digest(row), decision=row["decision"])
        # Level is explicit only in the earlier direct-call protocol. The
        # linked WINDOWS digest does not carry a full actor or keyword.
        targets[group] = dict(**op, site=site, fixture_gold=positions.openings.OpeningProbe.fixture_gold,
                              unknown=UNKNOWN, boundary_level=level,
                              boundary_level_matches=_same(level, op["before"][3]), witnesses=[])
    require(len(targets) == 31 and {k[:2] for k in targets} == owners.keys(), "missing MINUS group")
    return owners, kinds, targets


def _effects(slots, outcome):
    cleared, requests, inserted = map(list, (outcome.cleared, outcome.requested, outcome.inserted))
    pairs = dict(slots)
    removed, added = [], []
    for slot in cleared:
        require(type(slot) is int and slot in pairs, "missing or duplicate removal")
        removed.append([slot, pairs.pop(slot)])
    for j, slot in enumerate(inserted):
        require(type(slot) is int and 5 <= slot <= 19 and slot not in pairs and j < len(requests),
                "invalid insertion")
        pairs[slot] = requests[j]
        added.append([slot, requests[j]])
    if outcome.kind == "accepted":
        require(_same(outcome.outer, 1) and requests and len(requests)-len(added) in (0,1)
                and _same(outcome.grant, int(len(requests) == len(added))), "different grant result")
        result = "complete" if outcome.grant else ("partial" if added else "failed")
    else:
        require(outcome.kind in ("ack_only","no_accept") and outcome.outer is outcome.grant is None
                and not any((removed, requests, added)), "unsupported effects without acceptance")
        result = "no_call"
    return dict(kind=outcome.kind, outer=outcome.outer, grant=outcome.grant, cleared=cleared,
                requested=requests, inserted=inserted, removed=removed, added=added, result=result)


def _join(parent):
    matrix = sites._load(SITE_RECEIPT, SITE_BLOB)["matrix"]
    old, windows = sites._load(sites.BOUNDARIES), sites._load(sites.WINDOWS)
    owners, kinds, targets = _sections(parent, matrix, old, windows)
    # load_outcomes verifies all seven original_effects_sha256 arrays, using
    # the original bag order and excluding direct and delimiter controls.
    observations = dict(outcomes.load_outcomes())
    sections = defaultdict(list)
    for i, batch in enumerate(windows["observations"]):
        q, n = batch["group"], batch["script_index"]
        path = outcomes.PATHS[q][n]
        ref = dict(source=sites.WINDOWS, blob=sites.PINS[sites.WINDOWS], position=["observations",i],
                   trace=digest(batch), original_effects_sha256=batch["original_effects_sha256"])
        effect_index = excluded = 0
        for bag_index, ids in enumerate(outcomes._bags(q, n)):
            outcome = observations.pop((path, ids), None)
            if outcome is None:
                excluded += 1
                continue
            group = (path, outcome.ordinal, outcome.branch)
            require(group in targets and kinds[group[:2]] == outcome.kind, "unbound window choice")
            op = targets[group]
            slots = [[s, v] for s,v in enumerate(ids, 5)]
            require(_same(op["selected"], [outcome.ordinal, outcome.branch]), "different initial branch")
            witness = dict(**ref, bag_index=bag_index, effect_index=effect_index,
                           projection_trace=digest([bag_index, asdict(outcome)]),
                           selection=[outcome.ordinal, outcome.branch], input=dict(slots=slots),
                           differences=[] if _same(slots, op["before"][0]) else ["slots"],
                           **_effects(slots, outcome))
            op["witnesses"].append(witness)
            sections[group[:2]].append(witness)
            effect_index += 1
        require(_same([effect_index, excluded], [batch["counts"]["dialogues"], batch["counts"]["selector_only"]]),
                "different batch coverage")
    require(not observations, "unlocated original windows")
    for key, (_, row) in owners.items():
        group = sections[key]
        require(_same([len(group), sum(w["grant"] == 0 for w in group),
                       sum(w["result"] == "partial" for w in group)],
                      [row["windows"], row["grant_zero"], row["partial"]]), "different site window totals")
    for op in targets.values():
        matched = [w for w in op["witnesses"] if not w["differences"]]
        require(len(matched) == 1, "missing or ambiguous same-slot projection")
        op["baseline"] = {k:matched[0][k] for k in ("position", "bag_index", "effect_index")}
    return list(targets.values()), windows["base_counts"]["selector_only"]


def _counts(rows):
    return dict(observations=len(rows), kinds=dict(Counter(w["kind"] for w in rows)),
                results=dict(Counter(w["result"] for w in rows)),
                cleared_slots=sum(len(w["cleared"]) for w in rows),
                requested=sum(len(w["requested"]) for w in rows), inserted_slots=sum(len(w["inserted"]) for w in rows))


@cache
def _public():
    parent = positions.report()
    entries, excluded = _join(parent)
    rows = [w for op in entries for w in op["witnesses"]]
    summary = dict(scripts=len({r["script"] for r in entries}), sections=len({r["catalogue_index"] for r in entries}),
                   groups=len(entries), selector_only=excluded,
                   same_slots=_counts([w for w in rows if not w["differences"]]),
                   different_slots=_counts([w for w in rows if w["differences"]]), **_counts(rows))
    return serialize(dict(schema="stoneage.quest.request-minus-site-checks.r1", entries=entries, summary=summary,
                          sources=dict(positions=parent["sha256"], site_checks=SITE_BLOB,
                                       boundaries=sites.PINS[sites.BOUNDARIES], windows=sites.PINS[sites.WINDOWS]),
                          sha256=digest(entries), limits=dict(complete_actor=False, same_trial=False,
                          raw_window_rows=False, returned_actor=False, physical_route=False,
                          native_inventory=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    doc = report()
    print(serialize(doc if parser.parse_args().details else {k:doc[k] for k in ("summary","sha256")}))
