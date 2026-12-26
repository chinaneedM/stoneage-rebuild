"""Check marked alternatives against their own pre-call snapshots.

The carried flag, path origin and step are bound alongside the full response.
A matching item alone cannot authorize a callback from the unmarked profile.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_competing_lab as guard
from tools import stoneage_quest_request_keyword_forks as forks
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize


def _key(row):
    return tuple(row[k] for k in ("script", "ordinal", "group", "section"))


def _build(records, entries):
    marked = {}
    for edge, row in zip(records, entries, strict=True):
        require(_key(edge) == _key(row) and serialize(edge["before"]) == serialize(row["before"]),
                "crossed observation")
        if row["before"][2]:
            require(_key(row) not in marked, "duplicate path input")
            marked[_key(row)] = edge, row
    plans = {}
    for name, (original, ((text, expected),)) in guard._plans().items():
        prior = json.loads(text)
        edge, row = marked[_key(prior)]
        state = forks.paths.adjacent._start(row["before"])
        require(state.end in ((2,), (17,)) and state.ids == original.ids and
                (state.now, state.level, state.field17) == (original.now, original.level, original.field17),
                "changed initial state")
        branch = prior["branch"]
        outcome = row["decline"] if branch == "decline" else {
            k: v for k, v in row.items() if k not in guard.FIELDS and k != "decline"}
        record = dict({k:row[k] for k in guard.FIELDS}, branch=branch, outcome=outcome,
                      start=edge["start"], step=edge["step"], observation_sha256=edge["observation_sha256"])
        require(guard._classify(record, state) == expected, "changed outcome")
        plans[name] = state, ((serialize(record), expected),)
    require(len(marked) == 72 and len(plans) == 144, "marked profile scope")
    return MappingProxyType(plans)


@cache
def _plans():
    _, records, entries = forks._verified()
    return _build(records, entries)


class _Trial(guard._Trial):
    prefix = "marked-"
    profiles = staticmethod(_plans)


def report():
    counts, rejected = Counter(), Counter()
    original = guard._records()
    for name, (_, ((text, goal),)) in _plans().items():
        with _Trial(name) as trial:
            before = trial.store.load(guard.SLOT)
            trial.reopen()
            stripped = json.loads(text)
            stripped["before"][2] = []
            stripped["outcome"]["post"][2] = []
            for tag, wrong in (("unmarked", original[name]), ("stripped", stripped)):
                require(trial.apply(wrong) == "unexpected" and trial.index == 0, "foreign input")
                rejected[tag] += 1
            record = json.loads(text)
            require(trial.apply(record) == goal, "changed decision")
            counts[goal] += 1
            trial.reopen()
            require(trial.store.load(guard.SLOT) == trial.last == before and trial.apply(record) == "closed",
                    "post-call state persisted or replayed")
    require(counts == dict(cancelled=72, service_refused=42, debit_refused=30)
            and rejected == dict(unmarked=144, stripped=144), "marked profile counts")
    return dict(schema="stoneage.quest.request-keyword-forks-lab.r1", source=forks.BLOB,
                profiles=len(_plans()), counts=dict(counts), substitutions_rejected=dict(rejected),
                limits=dict(player_write=False, service_result=False, native_rollback=False,
                            partial_debit_saved=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
