"""Public verification of the four ranch and three Poru exchange holds.

The observations distinguish a currently selected section from the section
that opened a window. An observed grant does not imply permission to commit.
"""
from collections import Counter
from dataclasses import asdict
import json
import re

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_exchange_pending_birth import birth_report
from tools.stoneage_quest_exchange_pending_probe import (
    ACK, B, BOY, C, MARY, OFFER, RANCH, TARGETS, cases, guards,
)
from tools.stoneage_quest_exchange_pending_sources import source_report
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_remaining import catalogue as prior_catalogue
from tools.stoneage_quest_exchange_sites import _load

NAME = "STONEAGE-QUEST-EXCHANGE-PENDING-20261225.json"
BLOB = "2891bf45bd22c7fc13c5ae3ac8464b783dfb75b3"
COLUMNS = ["ordinal", "tag", "selected", "window_numbers", "decline_checked",
           "capacity", "accepted", "granted", "cleared", "requested", "inserted", "post", "reopen"]
LIMITS = dict(native_roster=False, pet_exchange=False, delimiter_applied=False, live_presence=False,
              native_loader_default=False, native_factory=False, player_write=False, new_replay=False)


def _choose(path, ids):
    if path in RANCH:
        x, y = ids.count(2591), ids.count(2590)
        for k, hits in enumerate((x >= 2, x >= 1 and y >= 2, y >= 4), 6):
            if hits:
                return [k, 1]
        for branch, item in enumerate((2594, 2595, 2596), 1):
            if item in ids:
                return [9, branch]
    elif path == BOY:
        for branch, item in enumerate(range(2248, 2254), 1):
            if item in ids:
                return [0, branch]
    else:
        require(path == MARY, "unknown parameter")
        for k, item in enumerate((18562, 18561)):
            if item in ids:
                return [k, 1]
    return [-1, -1]


def _open(path, ids, separator=None):
    choice = _choose(path, ids)
    if choice[0] == -1:
        return [choice, None, "_rand"]
    if choice[0] == 9:
        return [choice, [0, 4, 231], "return"]
    return [choice, ACK if path == C and choice[0] != separator else OFFER, "return"]


def ranch_lab():
    """Exercise every original window and its immediate neighbours on disposable saves."""
    from tools import stoneage_quest_exchange_lab as lab
    held = Counter()
    for sample in lab.sample_index().values():
        if sample.path not in RANCH:
            continue
        k, key = sample.outcome.ordinal, sample.site.key
        expected = "ack_only" if sample.path == C else ("no_accept" if k == 7 else "debit_conflict")
        require(k in (6, 7, 8) and sample.decision == expected, "changed ranch eligibility")
        with lab.Trial(sample) as t:
            require(t.open(key) == expected and t.pending is None, "offered held exchange")
            require(all(t.respond(key, lab.Step(phase), button) == "stale"
                        for phase, button in (("first", 4), ("last", 1))), "unissued reply accepted")
            require(lab.encode_local_runtime_save(t.snapshot) == t.initial, "in-memory change")
            t.snapshot.session.player_state.inventory.clear()
            require(t.open(key) == "stale" and t.store.load(lab.SLOT) == t.initial, "inventory drift")
            t.reload()
            require(t.open(key) == expected and t.pending is None and
                    lab.encode_local_runtime_save(t.snapshot) == t.initial == t.store.load(lab.SLOT),
                    "saved content changed")
        held[expected] += 1
    require(held == {"ack_only": 130, "no_accept": 13, "debit_conflict": 117}, "coverage")
    return dict(status=dict(held), sessions=held.total(), reopened=held.total(),
                stale_replies=held.total() * 2, changed_bags=held.total(), committed=0)


def _expected(path, case):
    """Check the finite probes without extrapolating to a playable NPC."""
    first = _choose(path, case.ids)
    require(first[0] == case.ordinal and bool(case.when) == (case.changed is not None),
            "unbound inventory change")
    ids = case.ids if case.changed is None else case.changed
    last = _choose(path, ids)
    bag = dict(enumerate(ids, 5))
    ack = path == C and not case.delimiter
    choices = [first, None] if ack else [first, last if case.when == 1 else first, last]
    windows = [231] if ack else [235, 430]
    full = outer = grant = None
    cleared, requested, inserted = [], [], []
    n = last[0]
    if not ack and n not in (-1, 9) and (case.delimiter or (path, n) != (B, 7)):
        if path in RANCH:
            # The counterfactual separator permits the action, but the explicit
            # quantity does not remove an item in these observations.
            remove, item, count = (), 2592, 1
        elif path == BOY:
            remove, item, count = range(2248, 2254), 2414, 1
        else:
            remove, item, count = (18562 - n,), 18558, 2 - n
        slots = [s for key in remove for s, value in bag.items() if value == key]
        full = outer = int(15 - len(bag) + len(slots) >= count)
        if not full:
            windows.append(231)
            choices.append(None)
        else:
            cleared = slots
            for s in slots:
                del bag[s]
            grant = int(case.failure is None)
            requested = [item] * (count if grant else 1)
            if grant:
                inserted = [i for i in range(5, 20) if i not in bag][:count]
                bag.update(dict.fromkeys(inserted, item))
    post = [[key, bag[key]] for key in sorted(bag)]
    reopening = _open(path, list(bag.values()), case.ordinal if case.delimiter else None)
    return [case.ordinal, case.tag, choices, windows, not ack, full, outer, grant,
            cleared, requested, inserted, post, reopening]


def _guards(path, rows):
    if path not in RANCH:
        require(rows == [], "unexpected roster cases")
        return 0
    earlier = {"one": [5, 1], "two": [4, 1], "three": [3, 1], "four": [2, 1],
               "five": [0, 1], "one-plus-four": [0, 5], "five-without-2590": [1, 1]}
    fields = {"certificate": [], "other-number": [53], "field-67": [53, 67]}
    for (tag, *_), row in zip(guards(path), rows, strict=True):
        choice = earlier.get(tag, [7, 1])
        header = ACK if path == C and choice[0] == 7 else OFFER
        require(digest(row[:-1]) == digest([tag, choice, header, fields.get(tag, [8, 53, 67])])
                and re.fullmatch("[0-9a-f]{64}", row[-1]), "roster opening mismatch")
    return len(earlier)


def _windows(windows):
    require([r["path"] for r in windows] == list(TARGETS), "script coverage")
    counts = Counter()
    by_section = {}
    for data in windows:
        path = data["path"]
        batch = list(cases(path))
        profile = [[asdict(c) for c in batch], list(guards(path)) if path in RANCH else []]
        require(data["inputs_sha256"] == digest(profile)
                and re.fullmatch("[0-9a-f]{64}", data["trace_sha256"]), "probe identity")
        counts["roster_openings"] += len(data["guards"])
        counts["earlier_selected"] += _guards(path, data["guards"])
        for case, raw in zip(batch, data["rows"], strict=True):
            require(digest(raw) == digest(_expected(path, case)), f"window mismatch {path} {case.tag}")
            row = dict(zip(COLUMNS, raw, strict=True))
            counts["sessions"] += 1
            counts["reopened"] += 1
            counts["decline_forks"] += int(row["decline_checked"])
            counts["faults"] += int(case.failure is not None)
            if case.delimiter:
                counts["separator_controls"] += 1
                counts["separator_grants"] += int(row["granted"] == 1)
                continue
            counts["original_sessions"] += 1
            counts["inventory_changes"] += int(bool(case.when))
            if case.tag == "same":
                by_section[path, case.ordinal] = row
            if path == C:
                counts["ack_only"] += 1
                counts["changed_before_ack"] += int(bool(case.when))
            elif path == B:
                counts["switched_into_seven"] += int(case.ordinal != 7)
                counts["switched_to_accept"] += int(row["accepted"] == 1)
                counts["granted_without_clear"] += int(row["granted"] == 1 and not row["cleared"])
            else:
                counts["poru"] += 1
                counts["poru_issued"] += int(row["granted"] == 1)
                counts["poru_failed_after_clear"] += int(row["granted"] == 0 and bool(row["cleared"]))
                counts["poru_blocked_space"] += int(row["capacity"] == 0)
    return dict(counts), by_section


def _catalogue(report, birth, examples):
    """Attach a seven-row review to the existing complete 51-section ledger."""
    prior = prior_catalogue()
    matrix = {(r["path"], r["ordinal"]): r for r in prior["rows"]}
    centres = {r["path"]: r for r in birth["sites"]}
    updates = []
    for section in report["sections"]:
        path, n = key = section["path"], section["ordinal"]
        base, row = matrix[key], examples[key]
        require(base["decision"] == section["decision"] and base["section_sha256"] == section["section_sha256"]
                and row["selected"][0][0] == n, "section review mismatch")
        if path in RANCH:
            require(row["accepted"] is None and not row["requested"] and
                    base["sites"] == [s["key"] for s in section["sites"]], "display-only evidence")
            finding = "acknowledgement_then_close" if path == C else "final_without_acceptance"
        else:
            centre = centres[path]
            require(not base["sites"] and n in centre["ordinals"] and row["granted"] == 1
                    and centre["script_sha256"] == section["script_sha256"]
                    and centre["delay_ms"] is None, "unexpected placement")
            finding = "single_cell_missing_delay_and_presence"
        updates.append(dict(path=path, ordinal=n, section_sha256=base["section_sha256"],
                            decision=base["decision"], finding=finding, new_replays=0))
    require(len(updates) == len(examples) == 7 and len(matrix) == 51 and prior["replay_inputs"] == 46
            and prior["site_replays"] == 55 and prior["counts"]["observed_bag_only"] == 14,
            "prior ledger drift")
    return dict(previous_sha256=digest(prior), counts=prior["counts"], sections=len(matrix),
                replay_inputs=prior["replay_inputs"], site_replays=prior["site_replays"], reviewed=updates)


def collect(windows):
    report, birth = source_report(), birth_report()
    counts, examples = _windows(windows)
    return dict(schema="stoneage.quest.exchange.pending.r1", previous_blob=report["prior_blob"],
                carrier_sha256=report["carrier_sha256"], sources_sha256=digest(report),
                birth_sha256=digest(birth), columns=COLUMNS, windows=windows, summary=counts,
                catalogue=_catalogue(report, birth, examples), limits=LIMITS)


def serialize(data):
    def encode(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"))
    pairs = []
    for name, value in sorted(data.items()):
        field = encode(value) if name != "windows" else "[\n  " + ",\n  ".join(map(encode, value)) + "\n ]"
        pairs.append(" " + encode(name) + ": " + field)
    return "{\n" + ",\n".join(pairs) + "\n}"


def load_report():
    return _load(NAME, BLOB)


def verify(data):
    require(digest(data) == digest(collect(data["windows"])), "scope, source or section totals changed")
    require(git_blob((serialize(data) + "\n").encode()) == BLOB, "unverified callback trace")


def catalogue():
    data = load_report()
    verify(data)
    matrix = prior_catalogue()
    reviews = {(r["path"], r["ordinal"]): r for r in data["catalogue"]["reviewed"]}
    matrix["rows"] = [dict(r, review=reviews[(r["path"], r["ordinal"])]["finding"])
                      if (r["path"], r["ordinal"]) in reviews else r for r in matrix["rows"]]
    return matrix


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    opts = parser.parse_args()
    ledger = catalogue()
    if not opts.details:
        del ledger["rows"]
    print(json.dumps(dict(catalogue=ledger, probes=load_report()["summary"], ranch=ranch_lab()),
                     indent=1, sort_keys=True))
