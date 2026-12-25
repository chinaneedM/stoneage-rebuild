"""Public verification of a finite set of original PC window observations.

The projections and their ordered inputs are pinned. The consistency checks
describe these inputs only. None is a game rule or a player-facing grant.
"""
import argparse
from collections import Counter
from dataclasses import asdict
from functools import cache
from hashlib import sha256
import json

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_handoff import load_report as prior_report
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT
from tools.stoneage_quest_exchange_outcomes import Outcome
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_reconcile import CONFLICT, REPLAY, Sample, sample_index
from tools.stoneage_quest_exchange_remaining_items import verify as verify_items
from tools.stoneage_quest_exchange_remaining_probe import (
    BOY, MARY, MULTI, SINK, SWAPS, ticket, vectors,
)
from tools.stoneage_quest_exchange_remaining_sources import source_report
from tools.stoneage_quest_exchange_sites import _load, audit_sites

NAME = "STONEAGE-QUEST-EXCHANGE-REMAINING-20261225.json"
BLOB = "cfcfa8aadd2e3b2db8082f71dc23db555e24644f"
COLUMNS = ["tag", "selection", "masks", "stop", "declined", "prices", "writes", "gold",
           "check", "cleared", "requested", "inserted", "grant", "outer", "post"]
LIMITS = dict(native_actor=False, native_purse=False, native_item_insertion=False,
              dr_verified=False, time_verified=False, full_route=False, production_write=False,
              complete_story=False)
RULES = dict(ticket_levels=[10, 11, 12], dr_source=[["<", 11], ["=", 77], ["=", 777]],
             price_level_multiplier=3, keyword_count=3, sink_prior_credit=1149, max_gold_stub=100000)


def _selected(phase):
    checks = phase["checks"]
    values = phase["returns"].get("ExChangeManEventCheck", [])
    require(len(values) == len(checks), "missing condition result")
    if not checks:
        return None
    require(all(i == -1 or 1 <= i <= 10 for i in values), "unexpected branch")
    return [checks[-1], values[-1]] if values[-1] > 0 else [-1, -1]


def _compact(tag, trace):
    phases = trace["phases"]
    require(phases[-1]["header"] is None and all(p["stop"] == "return" for p in phases[:-1]),
            "unfinished callbacks")
    headers = [p["header"] for p in phases[:-1]]
    normal = [[0, 12, 235], [0, 1, 430]]
    require(headers in ([], [[0, 4, 231]], normal, normal + [[0, 1, 231]]), "unrecognized window")
    require([p["response"] for p in phases] == [None] + [4 if h[1] == 12 else h[1] for h in headers],
            "response sequence")
    decline = trace["decline"]
    if decline is not None:
        require(decline["response"] == 8 and decline["stop"] == "return"
                and not any(decline[k] for k in ("writes", "inserted", "cleared", "requested", "header")),
                "decline mutated inventory")
    def join(name):
        return [v for p in phases for v in p[name]]
    def status(name):
        calls = [v for p in phases for v in p["returns"].get(name, [])]
        require(calls in ([], [0], [1]), "unexpected return count")
        return calls[0] if calls else None
    for p in phases:
        if p["requested"]:
            require(p["before_add"] == len(p["cleared"]), "debit order")
        require(p["deletion_flags"] in ([], [0]), "altered deletion")
    return [tag, list(map(_selected, phases)), [h[1] for h in headers], phases[-1]["stop"],
            decline is not None, join("prices"), join("writes"), trace["gold"], status("ItemFullCheck"),
            join("cleared"), join("requested"), join("inserted"), status("EventAddItem"),
            status("AcceptDel"), trace["post"]]


def _fields(row):
    return dict(zip(COLUMNS, row, strict=True))


def _choice(path, inp, ids):
    # Cross-check the finite input matrix. The DR clauses remain unassigned.
    bag = set(ids)
    if path.startswith("chatroom/"):
        new = ticket(path)
        if new <= 2524:
            return [0, 1] if inp.level else [-1, -1]
        if inp.level <= 10:
            return [0, 1]
        return [1 if new in bag else 2, 1]
    if path in SWAPS:
        old, new = SWAPS[path]
        return [-1, -1] if new in bag else [int(old in bag), 1]
    if path == SINK:
        if 2708 not in bag:
            return [5, 1]
        for i in range(2709, 2719):
            if i in bag:
                return [0, i - 2708]
        return [inp.keyword or 4, 1]
    if path == BOY:
        return [0, min(ids) - 2247] if ids else [-1, -1]
    if path == MARY:
        return [int(18562 not in bag), 1] if ids else [-1, -1]
    require(path == MULTI and ids, "outside the retained inputs")
    return [2434 - max(ids), 1]


def _terms(path, ordinal, source):
    if source is not None:
        debit = [i for i, qty in source["DelItem"] if qty is None]
        award = [i for i, qty in source["GetItem"] for _ in range(qty or 1)]
        return debit, award
    # Neighbouring ACCEPT blocks can take precedence but are never counted
    # as target observations or projected into a replay.
    if path == SINK and ordinal == 0:
        return [2708], []
    if path in SWAPS and ordinal == 0:
        return [], [SWAPS[path][1]]
    require(path == "chatroom/ticket110" and ordinal == 2, "unbound effect")
    return [], [2601]


def _validate(path, inp, row, sections):
    first = _choice(path, inp, inp.ids)
    ids = inp.ids if inp.changed is None else inp.changed
    last = _choice(path, inp, ids)
    i = last[0]
    target = sections.get((path, i))
    opening_message = first[0] == 1 and path.startswith("chatroom/")
    choices, masks, prices = [first], [], []
    check = outer = grant = None
    cleared, inserted, requested, writes = [], [], [], []
    carried = {n: v for n, v in enumerate(ids, 5)}
    if first[0] == -1:
        stop = "_rand"
    else:
        stop = "return"
        if opening_message or (path == SINK and first[0] >= 4):
            check = outer = 1
            if not opening_message:
                masks, choices = [4], [first, None]
        else:
            choices, masks = [first, first, last], [12, 1]
            fee = 3 * inp.level if path.startswith("chatroom/") and first[0] == 2 else 0
            if fee:
                prices.append(fee)
            message = (path == SINK and i >= 4) or (path.startswith("chatroom/") and i == 1)
            if i != -1 and not message:
                debit, award = _terms(path, i, target)
                # Only the recorded capacity boundaries. At one slot short
                # the observed precheck can pass and leave a partial award.
                check = int(len(ids) + len(award) <= 16)
                if not check or inp.gold < fee:
                    masks.append(1)
                    choices.append(None)
                    outer = 0
                else:
                    outer = 1
                    delta = 1149 if path == SINK and i == 0 else -fee
                    if delta:
                        prices.append(abs(delta))
                        writes.append(inp.gold + delta)
                    for item in debit:
                        for n in sorted(k for k, v in carried.items() if v == item):
                            cleared.append(n)
                            del carried[n]
                    for item in award:
                        requested.append(item)
                        if inp.failure or len(carried) == 15:
                            break
                        n = min(set(range(5, 20)) - carried.keys())
                        carried[n] = item
                        inserted.append(n)
                    if award:
                        grant = int(len(award) == len(inserted))
    expected = [inp.tag, choices, masks, stop, 12 in masks, prices, writes,
                writes[-1] if writes else inp.gold, check, cleared, requested, inserted,
                grant, outer, [[k, carried[k]] for k in sorted(carried)]]
    require(digest(expected) == digest(row), f"projection drift {path} {inp.tag}")


def _decision(path, ordinal):
    if path == MULTI:
        return CONFLICT
    if path in (MARY, BOY):
        return "centre_only"
    if path.startswith("chatroom/") and ticket(path) > 2524:
        return "currency" if ordinal == 2 else "unresolved_dr"
    return REPLAY


def _eligible(path, inp, row):
    return (inp.level == 1 and inp.gold == 99 and not inp.failure and inp.changed is None
            and not inp.late_word and inp.ids and row["selection"] == [row["selection"][0]] * 3
            and row["masks"] == [12, 1] and row["declined"]
            and row["check"] == row["grant"] == row["outer"] == 1
            and not row["writes"] and row["gold"] == 99
            and sorted(row["cleared"]) == list(range(5, 5 + len(inp.ids)))
            and row["inserted"] == [5] and len(row["requested"]) == 1
            and row["post"] == [[5, row["requested"][0]]]
            and (inp.keyword == row["selection"][0][0] if path == SINK else inp.keyword == 0))


def _check_ticket(section):
    if not section["path"].startswith("chatroom/"):
        return
    n, i = ticket(section["path"]), section["ordinal"]
    expr = ("LV>0" if n <= 2524 else "LV<11,DR<11,DR=77,DR=777") if i == 0 else "LV>10"
    require(sha256(expr.encode()).hexdigest() == section["condition_sha256"]
            and section["GetItem"] == [[n, None]]
            and ("DelStone" in section["extra_fields"]) == (i == 2), "ticket evidence")


def _reconcile(windows, report):
    sections = {(r["path"], r["ordinal"]): r for r in report["sections"]}
    paths = sorted({k[0] for k in sections})
    require([w["path"] for w in windows] == paths, "script coverage")
    sites = audit_sites()
    candidates, records, all_rows = [], [], []
    for w in windows:
        path = w["path"]
        vectors_here = list(vectors(path))
        require(w["inputs_sha256"] == digest([asdict(v) for v in vectors_here])
                and len({v.tag for v in vectors_here}) == len(vectors_here), "input order")
        hits, complete, accepted = Counter(), Counter(), Counter()
        for inp, raw in zip(vectors_here, w["rows"], strict=True):
            _validate(path, inp, raw, sections)
            row = _fields(raw)
            all_rows.append(row)
            ordinal, branch = row["selection"][0]
            key = path, ordinal
            if key not in sections:
                continue
            hits[ordinal] += 1
            if (row["grant"] == 1 and row["outer"] == 1
                    and all(s == [ordinal, branch] for s in row["selection"])):
                complete[ordinal] += 1
            if _decision(*key) != REPLAY or not _eligible(path, inp, row):
                continue
            accepted[ordinal] += 1
            observed = Outcome(ordinal, branch, "accepted", tuple(row["cleared"]), tuple(row["requested"]),
                               tuple(row["inserted"]), row["grant"], row["outer"])
            for site in sites[key]:
                candidates.append((Sample(path, site, inp.ids, observed, REPLAY), inp.keyword))
        for key, source in sections.items():
            if key[0] != path:
                continue
            _check_ticket(source)
            i = key[1]
            decision = _decision(*key)
            require(hits[i] >= complete[i] > 0 and (decision == REPLAY) == bool(accepted[i]),
                    "unobserved target or unsafe promotion")
            records.append(dict(path=path, ordinal=i, section_sha256=source["section_sha256"],
                                sites=[s["key"] for s in source["sites"]], initial=hits[i],
                                inserted_same_selection=complete[i], decision=decision,
                                replay_inputs=accepted[i]))
    keys = {(s.site.key, s.ids, keyword) for s, keyword in candidates}
    require(len(keys) == len(candidates) == 31, "remaining position count")
    decisions = Counter(r["decision"] for r in records)
    require(decisions == {REPLAY: 9, CONFLICT: 3, "centre_only": 3, "currency": 4, "unresolved_dr": 5},
            "section accounting")
    failed = [r for r in all_rows if r["grant"] == 0]
    summary = dict(inputs=len(all_rows), initial_target=sum(r["initial"] for r in records),
                   declines=sum(r["declined"] for r in all_rows),
                   inserted=sum(r["grant"] == 1 for r in all_rows),
                   failed=len(failed), partial=sum(bool(r["inserted"]) for r in failed),
                   failed_after_debit=sum(bool(r["cleared"]) for r in failed),
                   failed_after_charge=sum(bool(r["writes"]) for r in failed),
                   decisions=dict(decisions), replay_inputs=sum(r["replay_inputs"] for r in records),
                   site_replays=len(candidates))
    return records, summary, tuple(candidates)


def collect(report, items, rows):
    verify_items(items)
    windows = []
    for path, raw in sorted(rows.items()):
        inputs = list(vectors(path))
        require(raw.keys() == {v.tag for v in inputs}, "missing observation")
        windows.append(dict(path=path, inputs_sha256=digest([asdict(v) for v in inputs]),
                            trace_sha256=digest(raw), rows=[_compact(v.tag, raw[v.tag]) for v in inputs]))
    records, summary, _ = _reconcile(windows, report)
    return dict(schema="stoneage.quest.exchange.remaining.r1", sources_sha256=digest(report),
                previous_blob=report["prior_blob"], carrier_sha256=report["carrier_sha256"],
                inputs=RULES, items=items, columns=COLUMNS, windows=windows,
                sections=records, summary=summary, limits=LIMITS)


def serialize(report):
    # Keep one compact JSON line per script, so diffs stay grouped by source.
    parts = []
    for k, v in sorted(report.items()):
        if k in ("windows", "sections"):
            encoded = "[\n" + ",\n".join("  " + json.dumps(x, sort_keys=True, separators=(",", ":"))
                                          for x in v) + "\n ]"
        else:
            encoded = json.dumps(v, sort_keys=True, separators=(",", ":"))
        parts.append(" " + json.dumps(k) + ": " + encoded)
    return "{\n" + ",\n".join(parts) + "\n}"


def load_report():
    return _load(NAME, BLOB)


def verify(data):
    report = source_report()
    require(data["sources_sha256"] == digest(report) and data["previous_blob"] == report["prior_blob"]
            and data["carrier_sha256"] == report["carrier_sha256"]
            and data["schema"] == "stoneage.quest.exchange.remaining.r1"
            and data["columns"] == COLUMNS and digest(data["limits"]) == digest(LIMITS)
            and digest(data["inputs"]) == digest(RULES), "source or scope mismatch")
    verify_items(data["items"])
    records, summary, candidates = _reconcile(data["windows"], report)
    require(digest(records) == digest(data["sections"]) and digest(summary) == digest(data["summary"]),
            "derived decision changed")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "unverified observation digest")
    return candidates


@cache
def replay_candidates():
    return verify(load_report())


def catalogue():
    """Apply only verified, nonoverlapping decisions to the original 51 section IDs."""
    before = _load(SITE_RECEIPT, SITE_BLOB)["matrix"]["rows"]
    recent = prior_report()
    data = load_report()
    pairs = replay_candidates()
    key = lambda row: (row["path"], row["ordinal"])
    records = {key(r): dict(path=r["path"], ordinal=r["ordinal"], section_sha256=r["section_sha256"],
                            sites=r["sites"], decision=r["decision"], evidence="site_checks") for r in before}
    for label, updates in (("handoff", recent["summary"]["overlay"]["changes"]),
                           ("remaining", data["sections"])):
        for change in updates:
            record = records[key(change)]
            require(record["decision"] == "no_window_evidence" and change["sites"] == record["sites"]
                    and change.get("section_sha256", record["section_sha256"]) == record["section_sha256"],
                    "overlapping section or placement")
            record.update(decision=change["decision"], evidence=label)
    counts = Counter(r["decision"] for r in records.values())
    require(len(records) == len(before) == 51 and "no_window_evidence" not in counts, "incomplete coverage")
    old = [s for s in sample_index().values() if s.decision == REPLAY]
    inputs = Counter((s.path, s.outcome.ordinal, s.ids, k) for s, k in pairs)
    inputs.update((s.path, s.outcome.ordinal, s.ids, 0) for s in old)
    require({k[:2] for k in inputs} == {k for k, r in records.items() if r["decision"] == REPLAY}
            and all(n == len(records[k[:2]]["sites"]) for k, n in inputs.items()), "replay scope")
    return dict(counts=dict(counts), replay_inputs=len(inputs), site_replays=inputs.total(),
                rows=list(records.values()), limits=LIMITS)


if __name__ == "__main__":
    from tools.stoneage_quest_exchange_remaining_lab import run
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    matrix = catalogue()
    if not args.details:
        del matrix["rows"]
    summary = load_report()["summary"]
    lab = run()
    require(lab["replayed"] == summary["site_replays"], "incomplete replay")
    print(json.dumps(dict(remaining=summary, lab=lab, combined=matrix), sort_keys=True, indent=1))
