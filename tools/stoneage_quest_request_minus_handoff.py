"""Compare five MINUS selections with public HANDOFF observations.

Only the full baseline retains the group and complete opening header.
The ordinary order variants retain a scan ordinal and masks. Neither
format supplies a complete actor. Break variants and the later GARUNA
contacts are separate observations, never answers to a MINUS opening.
"""
import argparse
from collections import Counter
from functools import cache
import json
from types import SimpleNamespace

from tools import stoneage_quest_exchange_handoff as handoff
from tools import stoneage_quest_request_garuna_cost as cost
from tools import stoneage_quest_request_garuna_cost_links as links
from tools import stoneage_quest_request_minus_positions as positions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

BLOB = "8e1ea74dabee2c2a4936be31d72ca1e8d75f5d4e"
FIELDS = ["slots", "now", "end", "level", "field17"]


def _owner(op, source, window, block):
    key = [op["script"], op["ordinal"], op["section"]]
    require(all(_same([r["path"], r["ordinal"], r["section_sha256"]], key) for r in (source, window))
            and _same([block["script_path"], block["script_block_ordinal"], block[positions.SECTION]], key)
            and block["source_file_sha"] == source["script_sha256"]
            and op["category"] == "prior_exchange" and op["status"] == "selected" and not op["keyword"]
            and op["selected_type"] == block["raw_type"] == "ACCEPT"
            and op["selected_number"] == block["event_number"] == -1
            and _same(op["selected"], [op["ordinal"], 1]) and _same(op["selected"], op["physical_selected"])
            and _same(op["group"], 1), "different HANDOFF owner, section or opening")
    required = source["predicate_order"]
    refs = block["item_numeric_refs"]
    require(_same([item for _, item in op["before"][0]], required)
            and _same(source["required"], [[n, 1] for n in sorted(required)])
            and _same(refs["predicate_ITEM"], sorted(required))
            and _same(source["debit"], [[n, 1] for n in refs["DelItem"]])
            and _same(source["credit"], [refs["GetItem"][0], 1]) and len(refs["GetItem"]) == 1,
            "different ordered opening items or section operands")


def _effects(row, source, supplied, altered):
    bag = dict(supplied)
    removed, added = [], []
    if row["requested"]:
        require(_same(row["requested"], [source["credit"][0]])
                and _same(row["deletion_flags"], [int(altered)]) and _same(row["outer"], 1)
                and len(row["inserted"]) <= 1 and _same(row["grant"], len(row["inserted"])),
                "wrong callback or grant return")
        for n in row["cleared"]:
            require(n in bag, "absent or repeated clearing")
            removed.append([n, bag.pop(n)])
        require(_same([[item, 1] for _, item in removed], source["debit"] if altered else []),
                "clearing outside modified Break control")
        for n in row["inserted"]:
            require(n not in bag and 5 <= n <= 19, "insert into occupied or invalid slot")
            bag[n] = row["requested"][0]
            added.append([n, bag[n]])
    else:
        require(not altered and not any(row[k] for k in ("cleared", "inserted", "deletion_flags"))
                and row["grant"] is row["outer"] is None, "unrequested effect")
    require(_same(row["post"], [[n, bag[n]] for n in sorted(bag)]), "unexplained slot changes")
    return removed, added


def _witness(op, source, i, j, vector, raw):
    tag, ids, change, failure = vector
    altered = j is None
    row = handoff._fields(raw)
    pos = ["windows", i] + (["break_control"] if altered else ["original", j])
    initial = handoff.slots(handoff.inventory(ids))
    supplied = handoff.slots(change[1]) if change else initial
    masks, scans = row["masks"], row["scans"]
    starts = _same(scans[0], op["ordinal"])
    normal = [32, 12, 1] if op["header"][1] == 32 else [12, 1]
    require(row["tag"] == tag and (tag == "control") == altered
            and len(scans) == 1 + len(masks) and row["declined"] is starts
            and _same(masks, normal if starts else ([] if scans[0] == -1 else [4]))
            and row["stop"] == ("return" if masks else "_rand"), "wrong trial or scan path")
    final = starts and _same(scans[-1], op["ordinal"])
    require(final == bool(row["requested"]) and (not starts or final or change is not None)
            and (not change or change[0] in [4 if m == 12 else m for m in masks])
            and (not failure or _same(row["grant"], 0)), "wrong selection, changed fixture or fault")
    removed, added = _effects(row, source, supplied, altered)
    return dict(source=handoff.NAME, blob=BLOB, position=pos, trace=digest(raw), input_slots=initial,
                same_slots=_same(initial, op["before"][0]), change_at=change[0] if change else None,
                supplied_slots=supplied, fault=failure, modified_break=altered, starts_at_target=starts,
                ends_at_target=final, removed=removed, added=added, **row)


def _scan(phase, ordinal, count):
    checks = list(range(ordinal + 1)) * count
    selected = ([-1] * ordinal + [1]) * count
    require(_same(phase["checks"], checks)
            and _same(phase["returns"]["ExChangeManEventCheck"], selected), "changed scan prefix or group")
    return [checks[-1], selected[-1]]


def _baseline(op, i, full, compact, base):
    phases = full["phases"]
    first, decision, last = phases[0], phases[-2], phases[-1]
    reopen = full["reopen"]
    selected = _scan(first, op["ordinal"], 2)
    require(_same(selected, op["selected"]) and _same(first["header"], op["header"])
            and _same(handoff._row("baseline", full), compact)
            and _same(_scan(decision, op["ordinal"], 1), selected)
            and _same(_scan(last, op["ordinal"], 2), selected)
            and base["tag"] == "baseline" and base["added"] and not base["removed"],
            "changed full or compact baseline")
    require(full["decline"] and reopen["stop"] == "return"
            and not any(p[k] for p in phases[:-1]+[full["decline"], reopen]
                        for k in ("cleared", "requested", "inserted", "retired")),
            "unexpected early, decline or reopen effect")
    again = _scan(reopen, handoff._scan(reopen), 2)
    require(_same(reopen["header"], op["header"] if again == selected else [0, 4, 231]),
            "different follow-up opening")
    return dict(source=handoff.NAME, blob=BLOB, position=["windows", i, "baseline"], trace=digest(full),
                compact=base["position"], input_slots=base["input_slots"], same_slots=base["same_slots"],
                header=first["header"], selected=selected, replies=[p["response"] for p in phases[1:]],
                reopen_selected=again, reopen_header=reopen["header"])


def _ordinary(rows, slots):
    matches = [w for w in rows if (w["tag"] == "baseline" or w["tag"].startswith("order-"))
               and _same(w["input_slots"], slots)]
    require(len(matches) == 1 and matches[0]["ends_at_target"] and matches[0]["added"]
            and not matches[0]["modified_break"], "missing or ambiguous ordinary comparison")
    return matches[0]


def _section(op, i, s, window, block):
    _owner(op, s, window, block)
    case = SimpleNamespace(required=s["required"], report=s["report"], credit=s["credit"])
    vectors = {v[0]: v for v in handoff.vectors(case)}
    control = _witness(op, s, i, None, vectors.pop("control"), window["break_control"])
    original = window["original"]
    rows = [_witness(op, s, i, j, vectors[tag], raw)
            for j, (tag, raw) in enumerate(zip(sorted(vectors), original, strict=True))]
    base, = [w for w in rows if w["tag"] == "baseline"]
    require(_same(control["input_slots"], base["input_slots"]) and control["removed"] and control["added"],
            "modified control is not paired to baseline")
    detail = _baseline(op, i, window["baseline"], original[base["position"][-1]], base)
    match = _ordinary(rows, op["before"][0])
    return dict(**op, unknown=FIELDS[1:], source_position=["sources", "sections", i], source_trace=digest(s),
                sites=[site["block_sha256"] for site in s["sites"]], declared_debit=s["debit"],
                zeroed_queries=window["zeroed_flag_queries"], witnesses=rows, baseline=detail,
                slot_match=match["position"], break_control=control, cost_links=[])


def _cost_link(op, i, pair, raw):
    second = pair["second"]
    before = second["before"]
    differences = [k for k, x, y in zip(FIELDS, before, op["before"], strict=True) if not _same(x, y)]
    require(_same(i, pair["index"]) and second["source"] == cost.NAME and second["blob"] == cost.BLOB
            and _same(second["position"], ["observation", "links", i, 1]) and second["trace"] == digest(raw)
            and _same(before, pair["first"]["post"]) and _same(second["post"], raw["post"])
            and all(_same(second[k], op[k]) for k in ("script", "ordinal", "group", "section", "selected"))
            and second["create_block"] in op["sites"] and [second["role"], second["number"]] == ["ACCEPT", -1]
            and _same([0, *second["headers"][0]], op["header"]) and _same(raw["selected"][0], op["selected"]),
            "different cost contact or section")
    require(differences == ["slots", "end", "level"]
            and sorted(n for _, n in before[0]) == sorted(n for _, n in op["before"][0]),
            "different item multiset or actor comparison")
    other = _ordinary(op["witnesses"], before[0])
    require(_same(other["post"], second["post"][0])
            and _same(other["masks"], [m for m, _ in second["headers"]])
            and all(_same(second[k], other[k]) for k in ("stop", "cleared", "deletion_flags", "added",
                                                          "requested", "inserted")), "different slot outcome")
    return dict(index=i, route=pair["route"], differences=differences, slot_match=other["position"], **second)


def _join(parent, data, pairs, raw):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"]
            and digest(pairs["entries"]) == pairs["sha256"] == links.report()["sha256"], "changed parent records")
    require(_same(data["columns"], handoff.COLUMNS)
            and git_blob((json.dumps(data, sort_keys=True, indent=1)+"\n").encode()) == BLOB,
            "changed handoff archive")
    blocks = frozen_catalogue()["source_event_blocks"]
    prior = [r for r in parent["entries"] if r["category"] == "prior_exchange"]
    targets = {(r["script"], r["ordinal"], r["group"]): r for r in prior}
    result = {}
    for i, (s, w) in enumerate(zip(data["sources"]["sections"], data["windows"], strict=True)):
        key = s["path"], s["ordinal"], 1
        require(key in targets and key not in result, "unknown or duplicate opening")
        op = targets[key]
        result[key] = _section(op, i, s, w, blocks[op["catalogue_index"]])
    require(len(result) == 5 and len(targets) == len(prior) == 60, "changed opening scope")
    for i, (pair, contact) in enumerate(zip(pairs["entries"], raw["observation"]["links"], strict=True)):
        r = pair["second"]
        op = result[r["script"], r["ordinal"], r["group"]]
        op["cost_links"].append(_cost_link(op, i, pair, contact[1]))
    require(sorted(len(op["cost_links"]) for op in result.values()) == [0, 0, 0, 2, 2], "wrong cost coverage")
    return sorted(result.values(), key=lambda op: op["index"])


def _summary(entries):
    rows = [w for op in entries for w in op["witnesses"]]
    controls = [op["break_control"] for op in entries]
    contacts = [w for op in entries for w in op["cost_links"]]
    return dict(groups=len(entries), sites=sum(len(op["sites"]) for op in entries),
                baseline_same_slots=sum(op["baseline"]["same_slots"] for op in entries),
                order_same_slots=sum(op["baseline"]["compact"] != op["slot_match"] for op in entries),
                different_reopen=sum(op["selected"] != op["baseline"]["reopen_selected"] for op in entries),
                original=len(rows), original_traces=len({w["trace"] for w in rows}),
                starts_at_target=sum(w["starts_at_target"] for w in rows),
                changed_ordinal=sum(w["starts_at_target"] and not w["ends_at_target"] for w in rows),
                stops=dict(Counter(w["stop"] for w in rows)), declines=sum(w["declined"] for w in rows),
                changed_fixtures=sum(w["change_at"] is not None for w in rows),
                requests=sum(bool(w["requested"]) for w in rows), inserted=sum(len(w["added"]) for w in rows),
                failed_grant_with_outer_one=sum(w["grant"] == 0 and w["outer"] == 1 for w in rows),
                cleared=sum(len(w["removed"]) for w in rows), break_controls=len(controls),
                break_cleared=sum(len(w["removed"]) for w in controls),
                break_inserted=sum(len(w["added"]) for w in controls), cost_links=len(contacts),
                cost_same_actor=sum(not w["differences"] for w in contacts),
                cost_inserted=sum(len(w["added"]) for w in contacts))


@cache
def _public():
    parent, pairs = positions.report(), links.report()
    entries = _join(parent, handoff.load_report(), pairs, cost.load_report())
    return serialize(dict(schema="stoneage.quest.request-minus-handoff.r1", entries=entries,
                          summary=_summary(entries), sha256=digest(entries),
                          sources=dict(positions=parent["sha256"], handoff=BLOB, cost_links=pairs["sha256"]),
                          limits=dict(complete_actor=False, compact_group=False, same_trial=False,
                                      native_inventory=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    result = report()
    parser.add_argument("--details", action="store_true")
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
