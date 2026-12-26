"""Keep timed hand-ins out of saves, including a return to an allowed phase.

The confirmation window can outlive its selection. Check the actual scans
on each callback and preserve the pre-offer fixture even after a credit.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_paths_lab as fixtures
from tools import stoneage_quest_request_time_windows as audit
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize

SLOT = fixtures.SLOT


def _classify(record, state):
    n, case, stage = record["ordinal"], record["case"], record["stage"]
    plan = audit.PLANS[case]
    before = _post(state)
    require(serialize(record["before"]) == serialize(before) and serialize(record["plan"]) == serialize(plan)
            and type(stage) is int and 0 <= stage < len(plan), "wrong timing or input")
    offset, reply = plan[stage]
    audit._verify_phase(n, state, record["credit"], offset, reply, record["callback"])
    _, checks, results, header, stop, ops, cleared, requested, inserted, post = record["callback"]
    require(stop == "return" and not cleared, "unexpected debit or stop")
    if not ops:
        require(not requested and not inserted and serialize(post) == serialize(before), "early change")
    if reply == 8:
        require(not any((ops, checks, results)) and header is None, "changed refusal")
        return "cancelled"

    # Determine whether this callback selected a group from its actual
    # checks. An identical header is also issued when nothing matched.
    hits = [(i,j) for i,j in zip(checks,results[audit.CHECK],strict=True) if j > 0]
    if not hits:
        # The extra final miss belongs to the stale reply, not a tenth site.
        require(not ops and reply in (4,1) and header == (audit.CONFIRM if reply == 4 else None),
                "expired selection treated as a successful check")
        return "expired_confirmation" if reply == 4 else "no_selection"

    require(hits == [(n,1)]*(1 if reply == 4 else 2), "different target")
    if reply is None or reply == 4:
        require(not ops and header == (audit.OFFER if reply is None else audit.CONFIRM)
                and set(results) == {audit.CHECK}, "changed intermediate window")
        return "offered" if reply is None else "valid_confirmation"
    expected = [[*before[0], [7,record["credit"]]], *before[1:]]
    require(reply == 1 and header is None and ops == [["create"],["insert"]]
            and results["EventDelItem"] == results["EventAddItem"] == results["AcceptDel"] == [1]
            and requested == [record["credit"]] and inserted == [7]
            and serialize(post) == serialize(expected), "changed material or credit evidence")
    return "credit_without_debit"


@cache
def _owners():
    return MappingProxyType({key:(section,state,credit) for key,section,state,credit in audit._inputs()
                             if credit is not None})


def _build(entries):
    plans = {}
    for row in entries:
        case = row["case"]
        if case == "open":
            continue
        key = row["script"], row["ordinal"]
        name = f"{key[1]}-{case}"
        require(type(key[1]) is int and key in _owners() and name not in plans and case in audit.PLANS,
                "unknown or repeated decision")
        section, state, credit = _owners()[key]
        require(row["section"] == section and row["credit"] == credit
                and len(row["phases"]) == len(audit.PLANS[case]), "unbound decision")
        origin = {k:row[k] for k in ("script","ordinal","section","before","credit","case","plan")}
        steps = []
        for i, callback in enumerate(row["phases"]):
            record = dict(origin, stage=i, callback=callback)
            steps.append((serialize(record), _classify(record,state)))
        require(steps[-1][1] == row["outcome"], "incorrect decision result")
        plans[name] = state, tuple(steps)
    require(len(_owners()) == 9 and len(plans) == 54, "missing timed hand-in")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(audit.report()["entries"])


class _Trial(fixtures._Trial):
    prefix = "timed-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def report():
    counts, rejected = Counter(), Counter()
    for name, (_, steps) in _plans().items():
        start = json.loads(steps[0][0])
        sibling = f"{(start['ordinal']+1)%9}-{start['case']}"
        with _Trial(name) as trial:
            before = trial.store.load(SLOT)
            trial.reopen()
            for i, (text, goal) in enumerate(steps):
                other = _plans()[sibling][1][i][0]
                wrong_step = steps[(i+1)%len(steps)][0]
                for reason, foreign in (("different_group",other), ("different_stage",wrong_step)):
                    require(trial.apply(json.loads(foreign)) == "unexpected" and trial.index == i,
                            "foreign callback accepted")
                    rejected[reason] += 1
                record = json.loads(text)
                require(trial.apply(record) == goal, "wrong timed outcome")
                counts[goal] += 1
                trial.reopen()
                replay = "closed" if i+1 == len(steps) else "unexpected"
                require(trial.apply(record) == replay and trial.index == i+1
                        and trial.store.load(SLOT) == trial.last == before, "replayed or saved timed state")
                rejected["replayed"] += 1
    require(counts == dict(offered=54, valid_confirmation=27, expired_confirmation=18,
                           cancelled=9, no_selection=18, credit_without_debit=27)
            and rejected == dict(different_group=153, different_stage=153, replayed=153),
            "timed save coverage")
    return dict(schema="stoneage.quest.request-time-windows-lab.r1", source=audit.BLOB,
                sections=len(_owners()), profiles=len(_plans()), counts=dict(counts), rejected=dict(rejected),
                limits=dict(player_write=False, credit_saved=False, material_debited=False,
                            native_rollback=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
