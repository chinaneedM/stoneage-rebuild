"""Reconcile the 16 same-sequence numbers with disposable handoff checks.

A number is counted once even when several ordered profiles witness it.
Keep all other classifications in the original 28-pair denominator.
"""
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_handoff_recovery as recovery
from tools import stoneage_quest_request_pair_coverage as census
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

fixed = census.fixed


def _links():
    # Explicit zero-based endpoints within each previously verified trace.
    yield "early-1", fixed.first.BLOB, ((1, 0, 2),)
    yield "early-3-5", fixed.chain.BLOB, ((3, 0, 1), (5, 2, 3))
    yield "transfer", fixed.routes.BLOB, ((8, 3, 4),)
    for first in (10, 11):
        yield f"route-{first}", fixed.quartet.BLOB, ((9, 0, 6),)
    yield "jaruga-18-19", fixed.jaruga.BLOB, ((18, 0, 4), (19, 1, 3))
    for a, b in fixed.garuna.CASES:
        yield f"garuna-{a}-{b}", fixed.garuna.BLOB, ((a, 0, 1), (b, 2, 4))
    yield "relay", census.relay.BLOB, ((32, 0, 1), (33, 2, 3), (34, 4, 5))
    yield "interlock", fixed.routes.BLOB, ((41, 0, 2), (42, 1, 3))


def _window(number, plan, start, end):
    require(type(number) is type(start) is type(end) is int and 0 <= start < end < len(plan.steps),
            "invalid pair endpoints")
    first, last = plan.steps[start], plan.steps[end]
    require(number not in first.before.now + first.before.end and
            number in last.after.end and number not in last.after.now, "wrong pair boundary")
    for step in plan.steps[start:end]:
        require(number in step.after.now and number not in step.after.end, "activity interrupted")
    require(all(step.commit_index >= 0 for step in (first, last)), "missing pair commit")
    return [plan.name, start, end]


@cache
def _reference():
    return serialize(census.report())


def _join(reference, links):
    rows = reference["pairs"]
    require(serialize(reference) == _reference(), "unverified pair census")
    expected = {row["number"]: row["blob"] for row in rows if row["kind"] == "same_sequence"}
    require(len(expected) == 16 and len(rows) == 28, "wrong pair denominator")
    seen = set()
    witnesses = {n: [] for n in sorted(expected)}
    for name, blob, endpoints in links:
        require(name not in seen and endpoints, "empty or duplicate witness profile")
        seen.add(name)
        plan = recovery._plan(name)
        for n, start, end in endpoints:
            require(n in expected and blob == expected[n], "cross-receipt substitution")
            proof = _window(n, plan, start, end)
            require(proof not in witnesses[n], "duplicate witness")
            witnesses[n].append(proof)
    require(all(witnesses.values()) and len(seen) == 12 and sum(map(len, witnesses.values())) == 21
            and serialize(links) == serialize(tuple(_links())), "partial or replaced witness set")
    return witnesses


def summary():
    reference = json.loads(_reference())
    witnesses = _join(reference, tuple(_links()))
    profiles = sorted({name for group in witnesses.values() for name, _, _ in group})
    verified = Counter()
    for name in profiles:
        verified.update(recovery._replay(name))
    held = {kind: sorted(r["number"] for r in reference["pairs"] if r["kind"] == kind)
            for kind in reference["classes"] if kind != "same_sequence"}
    return dict(schema="stoneage.quest.request-pair-recovery.r1", catalogue=reference["catalogue_blob"],
                denominator=len(reference["pairs"]), numbers=len(witnesses), profiles=len(profiles),
                windows=sum(map(len, witnesses.values())), witnesses={str(k): v for k, v in witnesses.items()},
                other_pairs=held, replay=dict(verified),
                limits=dict(new_original_observations=False, actual_travel=False,
                            independent_inputs_joined=False, player_write=False, all_quests_complete=False))


if __name__ == "__main__":
    print(serialize(summary()))
