"""Reconcile MINUS offers with public ticket sessions and level controls.

A second archive repeats the earlier compact observations. Count those
once. A display alone is neither a charge nor a zero price. The ticket
fixtures omit both flag sets and field 17. No actor or service is run.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_ticket as ticket
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_ticket_groups as groups
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

UNKNOWN = ["now", "end", "field17"]


def _opening(op, block, archive):
    scan = archive["scans"][op["index"]]
    inp = archive["inputs"][op["input_index"]]
    require(op["script"] == block["script_path"] and op["ordinal"] == block["script_block_ordinal"]
            and op["section"] == block[positions.SECTION] and block["raw_type"] == "ACCEPT"
            and block["event_number"] == -1 and op["status"] == "selected" and not op["keyword"]
            and _same(op["selected"], [op["ordinal"], 1]) and _same(op["selected"], op["physical_selected"])
            and _same(op["header"], [0, 12, 235]) and digest(scan) == op["trace"]
            and digest(inp) == op["input_trace"] and _same(inp, [[], [], [], op["before"][3]])
            and _same(scan, [list(range(op["ordinal"]+1)), 1, op["header"], op["display"]]),
            "different source, input or original opening")
    quiz = positions.openings.DISPLAY.get((op["script"], op["ordinal"]))
    expected = [quiz] if quiz is not None else ([33] if op["ordinal"] == 2 else [])
    require(_same(op["display"], expected),
            "wrong initial display")
    return dict(**op, fixture_gold=positions.openings.OpeningProbe.fixture_gold,
                display_position=[*op["position"], 3], display_trace=digest(scan[3]),
                item_refs=block["item_numeric_refs"]["GetItem"], witnesses=[], repeated=[],
                other_starts=[], condition_checks=[])


def _slots(ids):
    return [[slot, item] for slot, item in enumerate(ids, 5)]


def _effects(row, effects, supplied, balance):
    """Check the recorded input immediately before confirmation, including replacements."""
    bag = dict(supplied)
    removed, added = [], []
    for n in row["cleared"]:
        require(n in bag, "missing or repeated ticket removal")
        removed.append([n, bag.pop(n)])
    require(len(row["inserted"]) <= len(row["requested"]) <= 1, "wrong insertion count")
    for n in row["inserted"]:
        require(n not in bag and 5 <= n <= 19, "invalid inserted slot")
        bag[n] = row["requested"][0]
        added.append([n, bag[n]])
    require(_same(row["post"], [[n, bag[n]] for n in sorted(bag)]), "unexplained bag change")
    charged = balance-row["gold"]
    wrote = bool(row["writes"])
    require(wrote == (charged > 0) and charged >= 0
            and _same(row["writes"], [row["gold"]] if wrote else [])
            and (not wrote or row["prices"][-1] == charged)
            and _same(effects, ["clear"]*len(removed) + ["balance"]*int(wrote)
                      + ["make"]*len(row["requested"]) + ["put"]*int("put" in effects)),
            "wrong observed charge, balance or call order")
    if row["requested"]:
        require(_same([row["grant"], row["outer"]], [len(added), 1]), "wrong grant return")
    else:
        require(row["grant"] is None and not effects, "unexpected item effect")
    return dict(removed=removed, added=added, charged=charged)


def _session(op, i, j, plan, raw, prior, blocks):
    compact, effects, reopen, repeat = raw
    row = remaining._fields(compact)
    case = plan.case
    path = op["script"]
    choices = row["selection"]
    first = choices[0]
    final = choices[2] if len(choices) >= 3 else None
    matched = _same(first, op["selected"])
    require(path == prior["path"] and case.tag == row["tag"] and (repeat is not None) == plan.repeat
            and (not matched or row["masks"][:2] == [12, 1] and row["stop"] == "return")
            and (not row["requested"] or _same(row["requested"], op["item_refs"]))
            and (("put" in effects) == (bool(row["requested"]) and case.failure != "factory")),
            "different ticket input or result")
    old = None
    if j < len(prior["rows"]):
        require(_same(prior["rows"][j], compact), "prior observation mismatch")
        old = dict(source=remaining.NAME, blob=remaining.BLOB, position=["windows", i, "rows", j],
                   trace=digest(compact), input_trace=digest(asdict(case)))
    initial = dict(slots=_slots(case.ids), level=case.level, gold=case.gold, keyword=case.keyword)
    target = dict(slots=op["before"][0], level=op["before"][3], gold=op["fixture_gold"], keyword=0)
    differences = [k for k in initial if not _same(initial[k], target[k])]
    if matched:
        require(_same(row["prices"][:1], op["display"]) == ("level" not in differences),
                "mismatched first quote")
    ids = case.changed if case.changed is not None else (case.ids if plan.ids is None else plan.ids)
    supplied = _slots(ids)
    balance = case.gold if plan.gold is None else plan.gold
    level = case.level if plan.level is None else plan.level
    delta = _effects(row, effects, supplied, balance)
    start_section = blocks[path, first[0]][positions.SECTION] if first[0] >= 0 else None
    final_section = blocks[path, final[0]][positions.SECTION] if final else None
    require(matched == (start_section == op["section"] and first[1] == op["group"]),
            "wrong first section")
    return dict(source=ticket.NAME, blob=ticket.BLOB, position=["windows", i, "rows", j],
                trace=digest(raw), compact_trace=digest(compact), prior=old, input_trace=digest(asdict(plan)),
                script=path, initial=initial, differences=differences, unknown=UNKNOWN,
                start_section=start_section, final_section=final_section, starts_at_target=matched,
                ends_at_target=_same(final, op["selected"]), change_at=plan.when or (2 if case.changed else None),
                supplied_slots=supplied, supplied_level=level, supplied_gold=balance, fault=case.failure,
                effects=effects, reopen=reopen, repeat_control=repeat, **delta, **row)


def _controls(targets, blocks, data, checks, earlier):
    # Reconcile the pinned condition observations without invoking earlier replays.
    source = [r for r in earlier["entries"] if r["status"] == "prior_dr"]
    windows = {w["path"]: (i, w["conditions"]) for i, w in enumerate(data["windows"]) if w["conditions"]}
    result, rows = groups._join(source, {k: v[1] for k, v in windows.items()}, checks["observations"])
    require(serialize(result) == serialize(checks)
            and git_blob((serialize(checks)+"\n").encode()) == groups.BLOB, "changed level controls")
    for k, entry in enumerate(rows):
        path = entry["script"]
        op = targets[path]
        i, original = windows[path]
        require(entry["ordinal"] == 0 and entry["section"] == blocks[path, 0][positions.SECTION]
                and _same(op["selected"], [2, 1]), "wrong level source or ticket offer")
        for j, sample in enumerate(entry["samples"]):
            n = k*len(groups.LEVELS)+j
            raw = checks["observations"][n]
            level = sample["level"]
            label = "original-"+str(level)
            prior = None
            if label in original:
                require(_same(original[label], raw), "original condition mismatch")
                prior = dict(source=ticket.NAME, blob=ticket.BLOB, position=["windows", i, "conditions", label],
                             trace=digest(original[label]))
            matched = _same(raw[2], op["selected"])
            require(matched == (level in (11, 12)) and _same(sample["selected"], raw[2])
                    and _same(sample["prices"], raw[3]), "wrong selected condition")
            op["condition_checks"].append(dict(source=groups.NAME, blob=groups.BLOB, position=["observations", n],
                trace=digest(raw), prior=prior, script=path, tested_section=entry["section"],
                selected_section=blocks[path, raw[2][0]][positions.SECTION], starts_at_target=matched,
                slots=_slots(checks["actor"]["items"]), gold=checks["actor"]["gold"], **sample))


def _join(parent, catalogue, archive, data, previous, checks, earlier):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"]
            and data["previous_blob"] == remaining.BLOB and data["carrier_sha256"] == archive["carrier"]
            and git_blob((ticket.serialize(data)+"\n").encode()) == ticket.BLOB, "changed opening or ticket receipt")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue}
    entries = [_opening(op, catalogue[op["catalogue_index"]], archive) for op in parent["entries"]
               if op["script"].startswith("chatroom/ticket") or (op["script"], op["ordinal"]) in positions.openings.DISPLAY]
    require([op["index"] for op in entries] == [*range(10), 334, 335, 336], "wrong display comparison scope")
    targets = {op["script"]: op for op in entries if op["index"] < 10}
    seen = set()
    for i, window in enumerate(data["windows"]):
        path = window["path"]
        require(path in targets and path not in seen, "duplicate ticket script")
        seen.add(path)
        op = targets[path]
        plans = list(ticket.plans(path))
        prior = previous["windows"][i]
        require(path == prior["path"] and digest([asdict(p) for p in plans]) == window["inputs_sha256"]
                and digest([asdict(p.case) for p in plans[:len(prior["rows"])]]) == prior["inputs_sha256"],
                "wrong session vector order or earlier script")
        for j, (plan, raw) in enumerate(zip(plans, window["rows"], strict=True)):
            witness = _session(op, i, j, plan, raw, prior, blocks)
            bucket = "other_starts" if not witness["starts_at_target"] else (
                     "repeated" if witness["prior"] else "witnesses")
            op[bucket].append(witness)
    require(set(targets)-seen == {"chatroom/ticket130"}, "unexpected ticket coverage")
    _controls(targets, blocks, data, checks, earlier)
    for op in entries:
        op["reply_comparison"] = ("additional" if op["witnesses"] else
                                  "prior_only" if op["repeated"] else "no_record_in_scope")
    return entries


def _summary(entries):
    new = [w for op in entries for w in op["witnesses"]]
    repeated = [w for op in entries for w in op["repeated"]]
    other = [w for op in entries for w in op["other_starts"]]
    levels = [w for op in entries for w in op["condition_checks"]]
    all_rows = new + repeated + other
    return dict(groups=len(entries), sessions=len(all_rows), prior_sessions=sum(bool(w["prior"]) for w in all_rows),
                matched=len(new)+len(repeated), repeated=len(repeated), additional=len(new),
                other_starts=len(other), other_to_target=sum(w["ends_at_target"] for w in other),
                additional_ends_at_target=sum(w["ends_at_target"] for w in new),
                additional_charged=sum(bool(w["writes"]) for w in new),
                additional_inserted=sum(len(w["added"]) for w in new),
                additional_price_change=sum(len(w["prices"]) == 2 and w["prices"][0] != w["prices"][1] for w in new),
                additional_matching_known=sum(not w["differences"] for w in new),
                repeated_matching_known=sum(not w["differences"] for w in repeated),
                repeated_gold_only=sum(w["differences"] == ["gold"] for w in repeated),
                level_checks=len(levels), repeated_level_checks=sum(bool(w["prior"]) for w in levels),
                level_target=sum(w["starts_at_target"] for w in levels),
                no_reply_in_scope=[op["index"] for op in entries if op["reply_comparison"] == "no_record_in_scope"],
                displays=dict(Counter(str(op["display"][0]) for op in entries if op["display"])))


@cache
def _public():
    parent = positions.report()
    entries = _join(parent, frozen_catalogue()["source_event_blocks"],
                    _load(positions.openings.NAME, positions.openings.BLOB), ticket.load_report(),
                    remaining.load_report(), _load(groups.NAME, groups.BLOB),
                    _load(groups.earlier.NAME, groups.earlier.BLOB))
    return serialize(dict(schema="stoneage.quest.request-minus-ticket-checks.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], ticket=ticket.BLOB, remaining=remaining.BLOB,
                                       groups=groups.BLOB, earlier=groups.earlier.BLOB),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(complete_actor=False, same_trial=False, display_proves_payment=False,
                                      dr_interpreted=False, live_purse=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
