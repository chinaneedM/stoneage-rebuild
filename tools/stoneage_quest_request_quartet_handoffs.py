"""Read-only event 9–12 handoffs bound to the public quartet observations.

Routes include unchanged contacts. The ten interrupted grants are separate
fixtures keyed to one matching pre-state. Their outputs describe the damage
observed on that call and never become inputs to a route.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_quartet as quartet
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step, _same
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize


def _cases():
    for label, group in (("route", "routes"), ("declined", "declined_10"), ("cancelled", "cancelled_10")):
        for first in (10, 11):
            order = quartet.sequence(first)
            expected = quartet._expected_route(first)
            if group != "routes":
                # The extra event-10 contact asks whether to cancel. Button
                # 8 keeps the task and the later delivery can still occur.
                stop = group == "cancelled_10"
                order = (*order[:4], 10) + (() if stop else order[4:])
                expected = expected[:4] + [quartet._early_10(first, stop)] + ([] if stop else expected[4:])
            yield f"{label}-{first}", group, str(first), quartet.ENTRY, order, expected
    for used in range(12, 16):
        initial = replace(quartet.ENTRY, ids=(2479,)*used)
        expected = quartet._capacity(used)
        yield f"loaded-{used}", "loaded", str(used), initial, quartet.sequence(10)[:len(expected)], expected


def _step(site, before, slots, row, expected):
    require(_same(row, expected), "changed quartet window or result")
    bag = dict(slots)
    require(len(bag) == len(slots) and tuple(bag.values()) == before.ids, "broken slot handoff")
    for slot in row["cleared"]:
        require(slot in bag, "unoccupied debit")
        del bag[slot]
    # A failed creation/insert has a request but no corresponding grant.
    inserted = row["inserted"]
    grants = tuple(zip(inserted, row["requested"][:len(inserted)], strict=True))
    for slot, template in grants:
        require(slot == next((i for i in range(5, 20) if i not in bag), None), "wrong inserted slot")
        bag[slot] = template
    post_slots = tuple(sorted(bag.items()))
    active, completed = set(before.now), set(before.end)
    field = before.field17
    commit = -1
    if row["changes"]:
        (phase, ops), = row["changes"]
        require(1 <= phase <= len(row["replies"]), "unbound change phase")
        commit = phase-1
        for op in ops:
            if op[0] == "take":
                active.add(op[1])
            elif op[0] == "clear":
                require(op[1] in active, "cleared inactive task")
                active.remove(op[1])
            elif op[0] == "finish":
                completed.add(op[1])
            elif op[0] == "field17":
                field = op[1]
            else:
                require(op[0] in ("remove", "create", "insert"), "unknown operation")
    after = Start(tuple(item for _, item in post_slots), tuple(sorted(active)), tuple(sorted(completed)),
                  before.level, field)
    # Keep physical slot 6 when the first slot was removed on a failed 10.
    post = [list(map(list, post_slots)), list(after.now), list(after.end), after.level, after.field17]
    require(not active & completed and _same(row["post"], post), "unexplained slot, flag or field change")
    return Step(site, before, after, slots, post_slots, tuple(row["cleared"]), grants,
                tuple(map(tuple, row["headers"])), tuple(row["replies"]), commit)


def _failure_template(success, fault, target):
    """Bind the attempt prefix independently of the observed insert count."""
    require(fault in ("factory", "insert") and 1 <= target <= len(success["requested"]), "failure scope")
    (phase, ops), = success["changes"]
    attempted = [["create"], ["insert"]] * (target-1) + [["create"]]
    if fault == "insert":
        attempted.append(["insert"])
    # The calls following a failed reward may still complete tasks.
    tail = [op for op in ops if op[0] not in ("remove", "create", "insert")]
    actions = [["remove"]] * len(success["cleared"]) + attempted + tail
    missing = success["inserted"][target-1:]
    slots = [pair for pair in success["post"][0] if pair[0] not in missing]
    return dict(success, changes=[[phase, actions]], decline=False, requested=success["requested"][:target],
                inserted=success["inserted"][:target-1], post=[slots, *success["post"][1:]])


def _failures(rows, baseline):
    specs = list(quartet.controls())
    require(type(rows) is dict and set(rows) == {key for key, *_ in specs}, "control identities")
    templates = quartet._expected_route(10)
    for key, site, before, fault, target in specs:
        if fault is None:
            continue
        index = {12: 3, 11: 4, 10: 5, 9: 6}[site]
        parent = baseline[index]
        require(parent.site == site and before == parent.before and key == f"{site}_{fault}_{target}",
                "wrong failure input")
        expected = _failure_template(templates[index], fault, target)
        step = _step(site, before, parent.slots, rows[key], expected)
        require(step.grants == parent.grants[:target-1] and step.post_slots != parent.post_slots,
                "fault produced full reward")
        yield "route-10", index, fault, target, step


def _bind(obs):
    cases = list(_cases())
    require(type(obs) is dict and set(obs) == {"routes", "declined_10", "cancelled_10", "loaded", "controls"}
            and all(type(obs[group]) is dict and set(obs[group]) == {k for _, g, k, *_ in cases if g == group}
                    for group in obs if group != "controls"), "quartet scope")
    plans = {}
    for name, group, key, initial, order, expected in cases:
        rows = obs[group][key]
        require(type(rows) is list and len(rows) == len(order) == len(expected), "contact count")
        before, slots = initial, tuple(enumerate(initial.ids, 5))
        steps = []
        for site, row, template in zip(order, rows, expected, strict=True):
            step = _step(site, before, slots, row, template)
            steps.append(step)
            before, slots = step.after, step.post_slots
        plans[name] = tuple(steps)
    failures = tuple(_failures(obs["controls"], plans["route-10"]))
    require(len(plans) == 10 and sum(map(len, plans.values())) == 62
            and len(failures) == len({r[:4] for r in failures}) == 10, "handoff coverage")
    return MappingProxyType(plans), failures


@cache
def _verified():
    doc = quartet.load_report()
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99
            and quartet.ENTRY == Start(end=(4,), level=30), "quartet input")
    return _bind(doc["observations"])


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[Step, ...]:
    plans = _verified()[0]
    require(type(name) is str and name in plans, "unknown quartet profile")
    return plans[name]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    """Return (route, zero-based step, fault, one-based attempt, observed step)."""
    return _verified()[1]


def summary():
    plans, failures = _verified()
    steps = [s for plan in plans.values() for s in plan]
    commits = Counter(s.commit_index for s in steps)
    faults = Counter(fault for _, _, fault, _, _ in failures)
    require(commits == {-1: 5, 0: 32, 1: 25} and faults == dict(factory=5, insert=5), "phase coverage")
    counts = dict(routes=len(plans), steps=len(steps), pages=sum(len(s.headers) for s in steps),
                  changed=commits[0]+commits[1], unchanged=commits[-1], failures=len(failures), **faults)
    return dict(schema="stoneage.quest.request-quartet-handoffs.r1", source=quartet.BLOB,
                carrier_sha256=CARRIER, counts=counts, profiles={k: len(v) for k, v in plans.items()},
                limits=dict(earned_end4=False, earned_level=False, movement=False, native_inventory=False,
                            native_rollback=False, field17_meaning=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
