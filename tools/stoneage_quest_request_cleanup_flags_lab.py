"""Keep simulated CLEAN writes outside the disposable pre-confirmation save.

No fixture starts with the target both active and complete. Those controls
are substitutions only, never transitions from a recorded input.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_cleanup_flags as audit
from tools import stoneage_quest_request_cleanup_lab as prior
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

SLOT = prior.SLOT
SINGLE = ("accept_end", "refuse_end")
OVERLAP = ("accept_both", "refuse_now", "refuse_second", "refuse_both")


def _key(row):
    return serialize([row[k] for k in ("script","ordinal","section","branch","field30","guarded","flag")])


@cache
def _originals():
    records = {}
    for name, (state, plan) in prior._plans().items():
        if name.endswith("-confirm"):
            (text, outcome), = plan
            key = _key(json.loads(text))
            require(key not in records and outcome == "clear_refused", "unverified prior confirmation")
            records[key] = state, text, name
    require(len(records) == 14, "incomplete CLEAN inputs")
    return MappingProxyType(records)


def _classify(record, state):
    original, mode, trial = record["origin"], record["mode"], record["trial"]
    require(mode in SINGLE and _originals().get(_key(original), ())[:2] == (state, serialize(original))
            and prior._classify(original, state) == "clear_refused", "unbound confirmation")
    flag = original["flag"]
    accepted = mode == "accept_end"
    before = [list(state.now), list(state.end)]
    after = [list(state.now), [n for n in state.end if not accepted or n != flag]]
    require(serialize([trial["before"],trial["after"],trial["writes"]]) ==
            serialize([before,after,[["end",int(accepted)]]]), "changed synthetic write")
    return "simulated_accept_refused" if accepted else "simulated_failure_refused"


def _build(entries):
    plans, changes, seen = {}, {}, set()
    for row in entries:
        key = _key(row)
        require(key in _originals() and key not in seen and set(row["trials"]) == set(SINGLE+OVERLAP),
                "changed source or missing controls")
        seen.add(key)
        state, text, base = _originals()[key]
        origin = json.loads(text)
        trials = row["trials"]
        overlap = [sorted((*state.now, row["flag"])), list(state.end)]
        require(all(serialize(trials[m]["before"]) == serialize(overlap) for m in OVERLAP),
                "invalid overlap control")
        for mode in SINGLE:
            name = base + "-" + mode
            record = dict(origin=origin, mode=mode, trial=trials[mode])
            plans[name] = state, ((serialize(record), _classify(record,state)),)
            # Keep the same profile and mode when substituting incompatible inputs.
            changes[name] = tuple(serialize(dict(record, trial=trials[m])) for m in OVERLAP)
    require(seen == set(_originals()) and len(plans) == 28, "wrong CLEAN control scope")
    return MappingProxyType(plans), MappingProxyType(changes)


@cache
def _profiles():
    return _build(audit.report()["entries"])


def _plans():
    return _profiles()[0]


class _Trial(prior._Trial):
    prefix = "cleanup-flags-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def report():
    counts, rejected = Counter(), Counter()
    for name, (_, ((text, goal),)) in _plans().items():
        record = json.loads(text)
        with _Trial(name) as trial:
            initial = trial.store.load(SLOT)
            trial.reopen()
            for change in _profiles()[1][name]:
                require(trial.apply(json.loads(change)) == "unexpected" and trial.index == 0, "overlap accepted")
                rejected["overlap"] += 1
            base = _originals()[_key(record["origin"])][2]
            other = base + ("-refuse_end" if record["mode"] == "accept_end" else "-accept_end")
            for reason, wrong in (("other_result", json.loads(_plans()[other][1][0][0])),
                                  ("native_stop", record["origin"])):
                require(trial.apply(wrong) == "unexpected" and trial.index == 0, "foreign result accepted")
                rejected[reason] += 1
            require(trial.apply(record) == goal, "unverified outcome")
            counts[goal] += 1
            trial.reopen()
            require(trial.store.load(SLOT) == trial.last == initial and trial.apply(record) == "closed",
                    "simulated result saved or repeated")
    require(counts == dict(simulated_accept_refused=14, simulated_failure_refused=14)
            and rejected == dict(overlap=112, other_result=28, native_stop=28), "CLEAN save coverage")
    return dict(schema="stoneage.quest.request-cleanup-flags-lab.r1", source=audit.BLOB, prior=prior.audit.BLOB,
                profiles=len(_plans()), counts=dict(counts), rejected=dict(rejected),
                limits=dict(player_write=False, native_success=False, native_rollback=False,
                            flags_persisted=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
