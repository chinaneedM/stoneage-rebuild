"""Compare individual MINUS openings with archived REMAINING observations.

The latter retains slot, level, keyword and balance inputs. Its compact
rows contain no complete flag sets or field 17. Changed selections retain
their own effects, even if only the condition group changed.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

UNKNOWN = ["now", "end", "field17"]


def _slots(ids):
    return [[s, item] for s, item in enumerate(ids, 5)]


def _effects(before, row):
    """Reconcile the observed physical slots against the bag at confirmation."""
    slots = dict(before)
    removed, added = [], []
    for n in row["cleared"]:
        require(n in slots, "missing or repeated cleared slot")
        removed.append([n, slots.pop(n)])
    require(len(row["inserted"]) <= len(row["requested"]), "extra insertion")
    for j, n in enumerate(row["inserted"]):
        require(n not in slots and 5 <= n <= 19, "occupied or invalid inserted slot")
        slots[n] = row["requested"][j]
        added.append([n, slots[n]])
    require(_same([[s, slots[s]] for s in sorted(slots)], row["post"]), "unexplained post slots")
    if row["grant"] is None:
        require(not removed and not row["requested"] and row["outer"] in (None, 0), "unobserved grant")
        result = "no_call" if row["outer"] is None else "blocked"
    else:
        require(row["outer"] == row["check"] == 1 and row["requested"]
                and _same(row["grant"], int(len(added) == len(row["requested"]))), "grant return or extent")
        result = "complete" if row["grant"] else ("partial" if added else "failed")
    return dict(removed=removed, added=added, result=result)


def _witness(op, vector, windows, i, j):
    window = windows[i]
    require(window["path"] == op["script"], "wrong script for opening")
    raw = window["rows"][j]
    row = remaining._fields(raw)
    selected = [op["ordinal"], op["group"]]
    choices = row["selection"]
    # _compact validates the numeric header sequence before retaining masks.
    require(row["tag"] == vector.tag and row["declined"] is True and row["stop"] == "return"
            and _same(row["masks"], [12, 1] + ([1] if row["outer"] == 0 else []))
            and _same(choices[:2], [selected, selected]) and _same(choices[3:], [None] if row["outer"] == 0 else [])
            and _same(op["header"], [0, 12, 235]), "wrong opening or confirmation")
    # The three SINK word numbers refer to distinct original sections.
    keyword = op["ordinal"] if op["keyword"] else 0
    require(op["keyword"] is (op["script"] == remaining.SINK)
            and _same(keyword, vector.keyword), "different opening keyword")
    actor = dict(slots=_slots(vector.ids), level=vector.level, keyword=vector.keyword, gold=vector.gold)
    target = dict(slots=op["before"][0], level=op["before"][3], keyword=keyword, gold=op["fixture_gold"])
    differences = [k for k, v in actor.items() if not _same(v, target[k])]
    require(_same(op["display"], row["prices"][:1]) == ("level" not in differences), "different initial display")
    stable = _same(choices[2], selected)
    changed = vector.changed is not None
    require(stable or changed, "unexplained reselection")
    confirmation = _slots(vector.changed) if changed else actor["slots"]
    trial = "changed" if changed else ("late_word" if vector.late_word else vector.failure or "ordinary")
    effects = _effects(confirmation, row)
    post_slots = row.pop("post")
    return dict(source=remaining.NAME, blob=remaining.BLOB, position=["windows", i, "rows", j], trace=digest(raw),
                input_trace=digest(asdict(vector)), input=actor, differences=differences, trial=trial,
                late_word=vector.late_word, confirmation_slots=confirmation, same_selection=stable,
                post_slots=post_slots, **effects, **row)


def _join(parent, data):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "changed MINUS addresses")
    remaining.verify(data)
    sections = {(s["path"], s["ordinal"]): s for s in data["sections"]}
    dr = {k for k, s in sections.items() if s["decision"] == "unresolved_dr"}
    targets = {}
    for op in parent["entries"]:
        key = op["script"], op["ordinal"]
        if key not in sections:
            continue
        section = sections[key]
        group = (*key, op["group"])
        require(key not in dr and group not in targets and op["category"] == "prior_exchange"
                and op["section"] == section["section_sha256"] and op["status"] == "selected"
                and _same(op["selected"], list(group[1:])) and _same(op["selected"], op["physical_selected"]),
                "foreign section or MINUS group")
        targets[group] = dict(**op, fixture_gold=positions.openings.OpeningProbe.fixture_gold,
                              unknown=UNKNOWN, witnesses=[])
    require(len(targets) == len(sections) == 24 and len(dr) == 5
            and {k[:2] for k in targets} == sections.keys()-dr, "remaining section coverage")

    excluded = Counter()
    for i, window in enumerate(data["windows"]):
        path = window["path"]
        vectors = list(remaining.vectors(path))
        require(digest([asdict(v) for v in vectors]) == window["inputs_sha256"], "different vector order")
        for j, (v, raw) in enumerate(zip(vectors, window["rows"], strict=True)):
            selected = remaining._fields(raw)["selection"][0]
            key = path, *selected
            if key[:2] in dr or key[:2] not in sections:
                excluded["unresolved_dr" if key[:2] in dr else "outside_sections"] += 1
                continue
            require(key in targets, "unbound opening group")
            op = targets[key]
            op["witnesses"].append(_witness(op, v, data["windows"], i, j))

    counts = Counter()
    for key, op in targets.items():
        rows = op["witnesses"]
        counts[key[:2]] += len(rows)
        # One unchanged, non-fault input per group with the same slots, level
        # and opening keyword. The four paid tickets have a different balance.
        baseline = [r for r in rows if r["trial"] == "ordinary" and r["differences"] in ([], ["gold"])]
        require(len(baseline) == 1 and baseline[0]["same_selection"], "ambiguous comparison")
        op["baseline"] = baseline[0]["position"]
        op["baseline_differences"] = baseline[0]["differences"]
    require(all(counts[k] == sections[k]["initial"] for k in sections.keys()-dr)
            and excluded["unresolved_dr"] == sum(sections[k]["initial"] for k in dr)
            and sum(counts.values()) + sum(excluded.values()) == data["summary"]["inputs"],
            "incomplete observation coverage")
    return list(targets.values()), dict(excluded)


def _summary(entries, excluded):
    rows = [w for op in entries for w in op["witnesses"]]
    stable = [w for w in rows if w["same_selection"]]
    changed = [w for w in rows if not w["same_selection"]]
    known = [w for w in rows if not w["differences"] and w["trial"] == "ordinary"]
    return dict(scripts=len({r["script"] for r in entries}), sections=len({r["catalogue_index"] for r in entries}),
                groups=len(entries), observations=len(rows), excluded=excluded,
                trials=dict(Counter(r["trial"] for r in rows)),
                known_inputs=sum(not r["differences"] for r in rows), ordinary_known=len(known),
                ordinary_clears=sum(bool(r["removed"]) for r in known),
                ordinary_insertions=sum(len(r["added"]) for r in known),
                different_balance=sum(r["baseline_differences"] == ["gold"] for r in entries),
                same_selection=len(stable), results=dict(Counter(r["result"] for r in stable)),
                cleared_slots=sum(len(r["removed"]) for r in stable),
                inserted_slots=sum(len(r["added"]) for r in stable),
                changed_selection=len(changed), no_selection=sum(r["selection"][2] == [-1, -1] for r in changed),
                changed_with_insertion=sum(bool(r["added"]) for r in changed),
                changed_cleared_slots=sum(len(r["removed"]) for r in changed),
                changed_inserted_slots=sum(len(r["added"]) for r in changed))


@cache
def _public():
    parent = positions.report()
    data = remaining.load_report()
    entries, excluded = _join(parent, data)
    return serialize(dict(schema="stoneage.quest.request-minus-remaining.r1",
                          sources=dict(positions=parent["sha256"], remaining=remaining.BLOB,
                                       sources_sha256=data["sources_sha256"]),
                          entries=entries, summary=_summary(entries, excluded), sha256=digest(entries),
                          limits=dict(complete_actor=False, same_trial=False, native_inventory=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
