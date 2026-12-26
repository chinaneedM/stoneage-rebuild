"""Keep isolated MESSAGE opening effects out of a temporary save.

Only the pre-opening fixture is serialized to storage. No path parameter,
player data, private script, game callback, or later reply is involved.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_message_credits as audit
from tools import stoneage_quest_request_message_debits_lab as guard
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

SLOT = guard.lab.SLOT


def _variants(row):
    for trial, prefix in ((row, ""), (row["preloaded"], "preloaded_")):
        if trial is None:
            continue
        state = audit._state(trial["input"])
        yield prefix+"primary", state, trial
        for tag, free in (("one_free", 1), ("full", 0)):
            yield prefix+tag, audit._pad(state, free), trial[tag]
    if row["two_free"]:
        yield "two_free", audit._pad(audit._state(row["input"]), 2), row["two_free"]


@cache
def _plans():
    plans = {}
    for row in audit.by_group().values():
        for tag, state, opening in _variants(row):
            # Include the requested identity even when two target predicates
            # have the same fixture and redirect to the same actual branch.
            record = {k: row[k] for k in ("script", "ordinal", "group", "section", "roster")}
            record.update(tag=tag, input=audit._post(state))
            record.update({k: opening[k] for k in ("status", "selected", "header", "stop", "ops",
                                                   "requested", "inserted", "post", "trace_sha256")})
            goal = "unchanged"
            if record["inserted"]:
                goal = "credit_and_flag_refused" if record["post"][1] != record["input"][1] else "credit_refused"
            plans[f"input-{len(plans)}"] = state, ((serialize(record), goal),)
    require(len(plans) == 100 and len({steps[0][0] for _, steps in plans.values()}) == 100,
            "duplicate or missing trial")
    return MappingProxyType(plans)


class _Trial(guard._Trial):
    prefix = "message-credit-"
    profiles = staticmethod(_plans)

    @staticmethod
    def classify(record, state):
        require(record["stop"] == "return" and record["input"] == audit._post(state), "invalid opening")
        ids, slots = record["requested"], record["inserted"]
        if not slots:
            require(not ids and not record["ops"] and record["post"] == record["input"], "unexpected effect")
            return "unchanged"
        start = 5+len(state.ids)
        require(record["header"] == [0, 4, 231] and len(ids) == len(slots) and
                slots == list(range(start, start+len(ids))) and slots[-1] < 20, "credit placement")
        ops = [["create"], ["insert"]]*len(ids)
        active = set(state.now)
        if record["ops"] != ops:
            tail = record["ops"][len(ops):]
            require(record["ops"] == ops+tail and len(tail) == 1 and tail[0][0] == "take"
                    and len(tail[0]) == 2, "unreviewed flag effect")
            active.add(tail[0][1])
        expected = replace(state, ids=state.ids+tuple(ids), now=tuple(sorted(active)))
        require(record["post"] == audit._post(expected), "changed inventory or actor fields")
        if active != set(state.now):
            require(record["script"] == "quiz/equiz_02" and state.end == (44,) and not state.now
                    and active == {47} and ids == [2753], "unexpected new flag")
            return "credit_and_flag_refused"
        return "credit_refused"


def report():
    counts, variants = Counter(), Counter()
    slots = redirects = reassertions = 0
    for name in _plans():
        with _Trial(name) as trial:
            (text, _), = trial.plan
            row = json.loads(text)
            before, initial = trial.store.load(SLOT), trial.state
            result = trial.apply(row)
            require(trial.store.load(SLOT) == before, "opening published to storage")
            trial.reopen()
            require(trial.last == before == trial.store.load(SLOT) and trial.state == initial
                    and trial.apply(row) == "closed", "changed reopened fixture")
            counts[result] += 1
            variants[row["tag"]] += 1
            slots += len(row["inserted"])
            redirects += row["status"] == "redirected"
            reassertions += sum(op[0] == "take" and op[1] in initial.now for op in row["ops"])
    require(counts == dict(unchanged=38, credit_refused=60, credit_and_flag_refused=2)
            and variants == dict(primary=31, one_free=31, full=31, preloaded_primary=2,
                                 preloaded_one_free=2, preloaded_full=2, two_free=1)
            and (slots, redirects, reassertions) == (64, 6, 14), "temporary storage controls")
    return dict(schema="stoneage.quest.request-message-credits-lab.r1", source=audit.BLOB,
                profiles=len(_plans()), counts=dict(counts), variants=dict(variants),
                refused_slots=slots, redirected=redirects, reassertions=reassertions,
                limits=dict(player_write=False, native_rollback=False, later_reply=False,
                            roster_write=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
