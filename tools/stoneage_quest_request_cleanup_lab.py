"""Disposable pre-reply snapshots for the five recorded CLEAN sections.

Field 30 is part of the input identity only. A changed inventory or flag
is a separate fixture, never an update made by the previous window.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_cleanup as audit
from tools import stoneage_quest_request_keyword_paths_lab as fixtures
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize

SLOT = fixtures.SLOT


def _classify(record, state):
    key = record["script"], record["ordinal"]
    target, _, fields = audit.TARGETS[key]
    branch, guarded = record["branch"], record["guarded"]
    require(type(branch) is int and 1 <= branch <= len(fields) and type(guarded) is bool
            and serialize(record["field30"]) == serialize(fields[branch-1])
            and record["flag"] == target, "wrong CLEAN origin")
    original, changes = audit._inputs(key, guarded)
    fork, stage = record["fork"], record["stage"]
    expected = changes.get(fork, original)
    require(state == expected and serialize(record["before"]) == serialize(_post(state))
            and serialize(record["offered"]) == serialize(_post(original)), "wrong pre-reply state")
    reply, checks, results, header, stop, operand, ops = record["callback"]
    require(not ops and len(checks) == len(results), "unexpected mutation or incomplete scan")
    if fork == "confirm":
        require(stage == fork and reply == 4 and header is None and target in state.end
                and stop == audit.CLEAR == "_NPC_NowEndEventSetFlgCls" and operand == target
                and record["opening"] == [None, checks*2, results*2, audit.OFFER, "return", None, []]
                and [checks[-1],results[-1]] == [key[1],branch], "unverified clear request")
        return "clear_refused"
    require(operand is None, "unexpected clear operand")
    if fork == "decline":
        require(stage == fork and record["callback"] == [8, [], [], None, "return", None, []],
                "mutating decline")
        return "cancelled"
    require(fork in changes and state != original, "unknown input change")
    if stage == fork:
        require(reply == 4 and header == audit.NOTICE and stop == "return", "missing stale notice")
        return "notice"
    if stage == fork + "_close":
        require(record["callback"] == [1, [], [], None, "return", None, []], "notice not closed")
        return "closed_notice"
    require(stage == fork + "_fresh" and reply is None, "not a fresh opening")
    if target == 19 and fork == "with_item":
        require(header == [0,4,231] and stop == "return" and [checks[-1],results[-1]] == [3,1],
                "wrong later message")
        return "redirected"
    require(stop == "_rand" and header is None and set(results) == {-1}, "unknown fallback")
    return "random_refused"


def _build(doc):
    require(git_blob((serialize(doc)+"\n").encode()) == audit.BLOB, "changed CLEAN evidence")
    plans = {}
    for row in doc["entries"]:
        key = row["script"], row["ordinal"]
        for case in row["cases"]:
            original, changes = audit._inputs(key, case["guarded"])
            phases = case["phases"]
            origin = dict(script=key[0], ordinal=key[1], section=row["section"], flag=row["flag"],
                          branch=case["branch"], field30=case["field30"], guarded=case["guarded"],
                          offered=_post(original), opening=phases["open"])
            for fork in ("confirm", "decline", *changes):
                state = changes.get(fork, original)
                stages = (fork, fork+"_close", fork+"_fresh") if fork in changes else (fork,)
                plan = []
                for stage in stages:
                    record = dict(origin, before=_post(state), fork=fork, stage=stage, callback=phases[stage])
                    plan.append((serialize(record), _classify(record,state)))
                plans[f"{len(plans)}-{fork}"] = state, tuple(plan)
    require(len(plans) == 40 and sum(len(p) for _,p in plans.values()) == 64, "CLEAN profile scope")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(audit.report())


class _Trial(fixtures._Trial):
    prefix = "cleanup-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def report():
    counts, rejected = Counter(), Counter()
    first = {name: json.loads(plan[0][0]) for name, (_,plan) in _plans().items()}
    for name, current in first.items():
        with _Trial(name) as trial:
            initial = trial.store.load(SLOT)
            trial.reopen()
            other = next(r for r in first.values() if r["fork"] == current["fork"]
                         and r["script"] != current["script"])
            # Retain the script and reply while substituting just the completion flags.
            stripped = json.loads(trial.plan[0][0])
            flags = stripped["before"][2]
            flag = current["flag"]
            stripped["before"][2] = sorted(set(flags) ^ {flag})
            wrong = dict(other_script=other, changed_flag=stripped)
            if current["fork"] in ("without_flag", "with_item"):
                wrong["original_confirm"] = next(r for r in first.values()
                    if r["fork"] == "confirm" and r["guarded"] and r["script"] == current["script"]
                    and r["branch"] == current["branch"])
            for reason, foreign in wrong.items():
                require(trial.apply(foreign) == "unexpected" and trial.index == 0, "accepted substitution")
                rejected[reason] += 1
            for i, (text, goal) in enumerate(trial.plan):
                record = json.loads(text)
                require(trial.apply(record) == goal, "wrong CLEAN outcome")
                counts[goal] += 1
                trial.reopen()
                replay = "closed" if i+1 == len(trial.plan) else "unexpected"
                require(trial.apply(record) == replay and trial.index == i+1
                        and trial.store.load(SLOT) == trial.last == initial, "reused or saved callback")
                rejected["replayed"] += 1
    require(counts == dict(clear_refused=14, cancelled=14, notice=12, closed_notice=12,
                           redirected=1, random_refused=11)
            and rejected == dict(other_script=40, changed_flag=40, original_confirm=12, replayed=64),
            "incomplete CLEAN controls")
    return dict(schema="stoneage.quest.request-cleanup-lab.r1", source=audit.BLOB, sections=5, groups=7,
                profiles=len(first), counts=dict(counts), rejected=dict(rejected),
                limits=dict(clear_return=False, flags_cleared=False, items_cleared=False,
                            player_write=False, native_rollback=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
