"""Bind four Garuna callback sequences without bridging the 31204 travel gap.

The five contacts share the observed inventory and flags. The two abandonment
checks and twelve reward failures are independent controlled inputs, not
extensions of a completed route. A setter operand of -1 is never a task ID.
"""
from dataclasses import replace
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_delivery_evidence as evidence
from tools import stoneage_quest_request_garuna as garuna
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

CONTROLLED = ((23, 25), (24, 26))


def _window(a, b, i, after, fault=None):
    """Check the selected groups and the callback which performed the change."""
    accept = i in (1, 4)
    event = (a, a, b, -1, b)[i]
    choice = ([3, 1], [4 if a == 23 else 6, 1], [8, a-22], [3, 1], [6, 1])[i]
    pages = [[12, 235], [1, 430]] if accept else [[12, 234], [1, 231]]
    selected = [choice, choice, choice if accept else None]
    replies = [4, 1]
    if i == 1 and a == 23:
        pages.insert(0, [32, 235])
        replies.insert(0, 32)
        selected.insert(1, None)
    if fault and not accept:
        pages.pop()
        replies.pop()
        selected.pop()
    cleared = [6] if i in (3, 4) else []
    requested = [] if i == 1 else [after.ids[-1]]
    inserted = [] if fault or not requested else [5 if i == 0 else 6]
    ops = [["remove"]] * len(cleared)
    if requested:
        ops.append(["create"])
        if fault != "factory":
            ops.append(["insert"])
    if accept:
        ops += [["clear", event], ["finish", event]]
    elif not fault:
        ops.append(["take", event])
    change = len(replies) if accept else 1
    # Failed exchanges have lost their input. Failed final rewards still
    # show the completed flag. The initial 2414 remains in the same slot.
    if fault:
        after = replace(after, ids=(2414,), now=() if i == 2 else after.now)
    return dict(selected=selected, headers=pages, replies=replies, changes=[[change, ops]],
                decline=fault is None, stop="return", cleared=cleared, requested=requested,
                inserted=inserted, post=garuna._post(after))


def _route(a, b, rows, zero):
    require(type(rows) is list and len(rows) == 5, "Garuna contact count")
    sites, states = garuna.sequence(a, b), garuna.states(a, b)
    steps = []
    for i, (site, row) in enumerate(zip(sites, rows, strict=True)):
        before, after = states[i:i+2]
        step = evidence._step(site, before, after, row, _window(a, b, i, after))
        require(step.post_slots[0] == (5, 2414) and (not steps or steps[-1].post_slots == step.slots),
                "Garuna slot continuity")
        steps.append(step)
    # The setter-zero control only covers the exchange and final callback.
    # Compare its digest to those two original contacts, including -1.
    swap = steps[3]
    require(type(zero) is str and zero == digest(rows[3:])
            and rows[3]["changes"][0][1][-1] == ["take", -1]
            and swap.before.now == swap.after.now == (b,) and swap.before.end == swap.after.end == (a,)
            and swap.cleared == (6,) and steps[4].after.end == (a, b), "sentinel or completion changed")
    return tuple(steps)


def _abandon(a, b, plan, site, before, row):
    # The contact is at the issuing site, not at the swap location.
    require(site == plan[2].site and site != plan[3].site and before == plan[3].before,
            "abandon input or owner")
    after = replace(before, now=(), field17=19)
    choice = [8, a-22]
    expected = dict(selected=[choice, choice, None], headers=[[12, 232], [1, 231]], replies=[4, 1],
                    decline=False, stop="return", changes=[[1, [["clear", b], ["field17", 19]]]],
                    cleared=[], requested=[], inserted=[], post=garuna._post(after))
    return evidence._step(site, before, after, row, expected)


def _failure(a, b, plan, key, site, before, fault, row):
    index = int(key[0])+2
    good = plan[index]
    require(fault in ("factory", "insert") and key == f"{index-2}_{fault}"
            and (site, before) == (good.site, good.before), "fault does not match measured input")
    want = _window(a, b, index, good.after, fault)
    require(evidence._same(row, want), "changed failed grant or confirmation")
    after = (before, replace(before, ids=(2414,)), replace(good.after, ids=(2414,)))[index-2]
    require(evidence._same(row["post"], garuna._post(after)), "wrong failed post-state")
    step = replace(good, after=after, post_slots=((5, 2414),), grants=(),
                   headers=tuple(map(tuple, row["headers"])), replies=tuple(row["replies"]),
                   commit_index=row["changes"][0][0]-1)
    return index, step


def _bind(obs):
    tags = {f"{a}-{b}" for a, b in garuna.CASES}
    require(type(obs) is dict and set(obs) == {"routes", "controls", "sentinel_zero"}
            and set(obs["routes"]) == set(obs["sentinel_zero"]) == tags
            and set(obs["controls"]) == {"25", "26"}, "Garuna evidence scope")
    plans, failures, abandoned = {}, [], []
    for a, b in garuna.CASES:
        tag = f"{a}-{b}"
        name = "garuna-" + tag
        plans[name] = plan = _route(a, b, obs["routes"][tag], obs["sentinel_zero"][tag])
        if (a, b) not in CONTROLLED:
            continue
        rows = obs["controls"][str(b)]
        cases = tuple(garuna._controls(a, b))
        require(type(rows) is dict and set(rows) == {k for k, *_ in cases}, "Garuna control identities")
        for key, site, before, fault in cases:
            if key == "abandon":
                abandoned.append((name, 3, _abandon(a, b, plan, site, before, rows[key])))
            elif fault:
                index, step = _failure(a, b, plan, key, site, before, fault, rows[key])
                failures.append((name, index, fault, 1, step))
    require(len(plans) == 4 and len(abandoned) == 2 and len(failures) == len({x[:4] for x in failures}) == 12,
            "Garuna comparison scope")
    return MappingProxyType(plans), tuple(failures), tuple(abandoned)


@cache
def _verified():
    doc = garuna.load_report()
    require(doc["carrier_sha256"] == CARRIER and doc["controlled_balance"] == 99
            and garuna.ENTRY == Start(level=31), "Garuna input")
    return _bind(doc["observations"])


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[Step, ...]:
    plans = _verified()[0]
    require(type(name) is str and name in plans, "unknown Garuna observation")
    return plans[name]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    return _verified()[1]


def abandoned() -> tuple[tuple[str, int, Step], ...]:
    """Separate cancellation at the same input state as the next exchange."""
    return _verified()[2]


def summary():
    plans, failures, abandons = _verified()
    steps = [s for path in plans.values() for s in path]
    counts = dict(routes=len(plans), steps=len(steps), pages=sum(len(s.headers) for s in steps),
                  changed=sum(s.before != s.after for s in steps), unchanged=sum(s.before == s.after for s in steps),
                  failures=len(failures), abandons=len(abandons), sentinel_comparisons=len(plans))
    return dict(schema="stoneage.quest.request-garuna-handoffs.r1", source=garuna.BLOB, carrier_sha256=CARRIER,
                counts=counts, travel_boundary=31204, limits=dict(crossing_verified=False, movement=False,
                sentinel_semantics=False, negative_flag_stored=False, earned_level=False, field17_meaning=False,
                native_inventory=False, native_rollback=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
