"""Protect pre-conversation saves while comparing team hand-in observations.

Roster fields only bind the transient input. Never treat an inspected slot
as a transfer, or a fresh selection as consent for a different transaction.
"""
from collections import Counter, defaultdict
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_paths_lab as fixtures
from tools import stoneage_quest_request_roster_debits as roster
from tools import stoneage_quest_request_service_decisions as services
from tools import stoneage_quest_request_team_checks as audit
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SLOT = fixtures.SLOT


def _key(row):
    return row["script"], row["ordinal"], row["group"], row["section"]


@cache
def _inputs():
    states = {_key(r): (roster._state(r), serialize(r["roster"])) for r in roster._cases()}
    for row in services.cases():
        if row["roster"]:
            require(_key(row) not in states, "duplicate team origin")
            states[_key(row)] = row["state"], serialize(row["roster"])
    require(len(states) == 42, "missing recorded team inputs")
    return MappingProxyType(states)


def _classify(row, state):
    require(serialize(row["before"]) == serialize(_post(state)), "changed initial actor")
    initial, final = row["initial"], row["final"]
    decision = initial[:-1] if row["case"] in ("confirm_early","confirm_restored") else initial
    require(serialize(row["decision"]) == serialize(decision), "unverified intermediate team")
    require(1 <= len(initial) <= 5 and len(final) <= 5
            and all(len(unit) == 3 and all(type(v) is int for v in unit) for unit in initial+final),
            "invalid team fixture")
    require(all(type(i) is int and 0 <= i < len(final) for i in row["inspected"])
            and len(row["selected"]) == 2 and all(type(n) is int for n in row["selected"]),
            "unbound check or selection")
    if row["stop"] == "return":
        require(not final and not row["inspected"] and not row["results"] and row["selected"][0] == 9,
                "invalid empty return")
        return "empty_return_refused"
    require(row["stop"] == audit.TRANSFER and row["inspected"]
            and row["results"] == [0] * (len(row["inspected"]) - 1) + [1], "unverified team stop")
    return "handoff_refused"


def _build(entries):
    plans, owners = {}, set()
    for row in entries:
        key = _key(row)
        source = key, row["case"]
        require(type(key[1]) is type(key[2]) is int and key in _inputs() and source not in owners
                and type(source[1]) is str and source[1], "unknown or duplicate group")
        owners.add(source)
        state, initial = _inputs()[key]
        require(serialize(row["initial"]) == initial, "changed opening team")
        name = digest([source, row["initial"], row["final"]])
        plans[name] = state, ((serialize(row), _classify(row, state)),)
    require({k for k, _ in owners} == set(_inputs()) and len(plans) == 203, "missing comparisons")
    require(digest(entries) == _load(audit.NAME, audit.BLOB)["entries_sha256"], "changed branch or outcome")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(audit.report()["entries"])


class _Trial(fixtures._Trial):
    prefix = "team-check-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def _records():
    return {name: json.loads(plan[0][0]) for name, (_, plan) in _plans().items()}


def _peers(row, siblings):
    # One actual sibling per applicable category. Never fabricate a missing
    # branch or count two cases with different player inputs as a pair.
    wrong = {}
    for other in siblings:
        if other["case"] == row["case"]:
            continue
        if other["initial"] != row["initial"] or other["final"] != row["final"]:
            wrong.setdefault("changed_team", other)
        else:
            wrong.setdefault("same_input_other_case", other)
    original = [row["ordinal"], row["group"]]
    if row["selected"] != original:
        wrong["stale_selection"] = dict(row, selected=original)
    return wrong


def report():
    records = _records()
    groups = defaultdict(list)
    for row in records.values():
        groups[_key(row), serialize(row["before"])].append(row)
    counts, rejected = Counter(), Counter()
    for name, row in records.items():
        with _Trial(name) as trial:
            before = trial.store.load(SLOT)
            trial.reopen()
            siblings = groups[_key(row), serialize(row["before"])]
            for kind, other in _peers(row, siblings).items():
                require(trial.apply(other) == "unexpected" and trial.index == 0, "accepted substitution")
                rejected[kind] += 1
            counts[trial.apply(row)] += 1
            trial.reopen()
            require(before == trial.store.load(SLOT) == trial.last and trial.apply(row) == "closed",
                    "team decision saved or reused")
    require(counts == dict(handoff_refused=191, empty_return_refused=12), "unexpected team save scope")
    return dict(schema="stoneage.quest.request-team-checks-lab.r1", source=audit.BLOB, groups=len(groups),
                profiles=len(records), counts=dict(counts), rejected=dict(rejected),
                limits=dict(team_transfer=False, service_result=False, inventory_write=False,
                            player_write=False, native_rollback=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
