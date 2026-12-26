"""Carry the two measured 2414 sources through event 8 and four later contacts.

Each ten-contact run is one observation. The four failure/retry pairs have
the same initial actor as the first request but were measured independently.
They are never part of the ten-contact run. The separate level-30 MESSAGE
and the one-off drift controls are outside these paths.
"""
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_origin as origin
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_quartet_handoffs import _step
from tools.stoneage_quest_request_relay import serialize


def _contacts(n, data, expected, baseline):
    # Site numbers 1, 2 and 3 identify the transfer paths. The first and
    # last contacts refer to the original 23/24 scripts.
    sites = (n, *origin.transfer.ORDER, 47-n, n, n, n)
    require(type(data["route"]) is list and len(data["route"]) == len(baseline) == 6
            and type(data["reopen"]) is list and len(data["reopen"]) == 4, "origin contact count")
    rows = data["route"] + data["reopen"]
    templates = expected["route"] + expected["reopen"]
    steps = []
    before, slots = origin.ENTRY, ()
    for i, (site, row, template) in enumerate(zip(sites, rows, templates, strict=True)):
        # The shared binder checks every numeric column, then reconstructs
        # the effect from actual slot removals, insertions and flag calls.
        step = _step(site, before, slots, row, template)
        if i < len(baseline):
            previous = baseline[i]
            path = origin.PATHS[n] if i == 0 else origin.transfer.PATHS[site]
            require(previous["path"] == path and row["selected"][0] == [previous["ordinal"], 1]
                    and previous["slots"] == slots and previous["post_slots"] == step.post_slots
                    and previous["commit_index"] == step.commit_index, "changed sequence prefix")
        steps.append(step)
        before, slots = step.after, step.post_slots
    return tuple(steps)


def _revisits(n, steps):
    hand, opposite, keep, cancel, retake = steps[5:]
    slots = ((5, 2414), (6, 1206))
    require(hand.after == Start((2414, 1206), (n,), (7, 8), 31, 20) and hand.post_slots == slots
            and opposite.site == 47-n and opposite.replies == (4,) and keep.replies == (8, 1)
            and all(step.commit_index == -1 and step.after == hand.after and step.post_slots == slots
                    for step in (opposite, keep)), "changed contact after event 8")
    # Preserve the gap at slot 5 on branch 24. Re-enumerating the templates
    # here would move 1206 and change the physical destination of the refill.
    retained = slots if n == 23 else slots[1:]
    grant = (7 if n == 23 else 5, 2414)
    final = tuple(sorted((*retained, grant)))
    require(keep.headers == cancel.headers == ((12, 232), (1, 231))
            and cancel.commit_index == retake.commit_index == 0 and cancel.replies == retake.replies == (4, 1)
            and cancel.cleared == (() if n == 23 else (5,)) and cancel.post_slots == retained
            and cancel.after == Start(tuple(v for _, v in retained), (), (7, 8), 31, 19)
            and retake.headers == ((12, 234), (1, 231)) and retake.slots == retained
            and retake.grants == (grant,) and retake.post_slots == final
            and retake.after == Start(tuple(v for _, v in final), (n,), (7, 8), 31, 19),
            "cancellation, field 17 or physical refill changed")


def _pairs(name, first, rows, expected):
    require(type(rows) is dict and set(rows) == {"factory", "insert"}
            and first.before == origin.ENTRY and first.slots == (), "failure input")
    for fault in ("factory", "insert"):
        pair = rows[fault]
        require(type(pair) is list and len(pair) == 2, "missing failure or retry")
        bad = _step(first.site, first.before, first.slots, pair[0], expected[fault][0])
        require(bad.commit_index == 0 and bad.replies == (4,) and not bad.grants
                and bad.after == first.before and bad.post_slots == first.slots, "partial origin grant")
        # The original observer carried the failed result directly to a
        # retry. It did not fork the optional decline used on the main run.
        retry = _step(first.site, bad.after, bad.post_slots, pair[1], expected[fault][1])
        require(retry == first and pair[1]["decline"] is False, "changed origin retry")
        yield name, 0, fault, 1, bad


def _bind(results, baseline):
    require(type(results) is dict and set(results) == {"23", "24"}, "origin identities")
    plans, failures = {}, []
    for n in (23, 24):
        name = f"origin-{n}"
        data = results[str(n)]
        expected = origin._scenario(n)
        steps = _contacts(n, data, expected, baseline[f"from{n}"])
        _revisits(n, steps)
        plans[name] = steps
        failures.extend(_pairs(name, steps[0], data["failures"], expected["failures"]))
    return MappingProxyType(plans), tuple(failures)


@cache
def _verified():
    doc = sequence.load_report()
    baseline = sequence.verify(doc)
    source = doc["observation"]["origin"]
    require(source["carrier_sha256"] == CARRIER and origin.ENTRY == Start(level=31), "origin source")
    return _bind(source["results"], baseline)


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[Step, ...]:
    plans = _verified()[0]
    require(type(name) is str and name in plans, "unknown origin profile")
    return plans[name]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    """Independent failed first requests, indexed to the matching route input."""
    return _verified()[1]


def summary():
    plans, failures = _verified()
    steps = [s for route_steps in plans.values() for s in route_steps]
    changed = sum(s.commit_index >= 0 for s in steps)
    counts = dict(routes=len(plans), steps=len(steps), pages=sum(len(s.headers) for s in steps),
                  changed=changed, unchanged=len(steps)-changed, failures=len(failures), retries=len(failures))
    require(counts == dict(routes=2, steps=20, pages=38, changed=16, unchanged=4, failures=4, retries=4),
            "origin handoff scope")
    return dict(schema="stoneage.quest.request-origin-handoffs.r1", source=sequence.BLOB,
                carrier_sha256=CARRIER, counts=counts,
                refills=[dict(name=name, cancelled_slots=list(plan[-2].cleared),
                              refill_slot=plan[-1].grants[0][0], field17=plan[-1].after.field17)
                         for name, plan in plans.items()],
                limits=dict(origin_completed=False, failure_in_main_run=False, earned_level=False,
                            movement=False, native_inventory=False, native_rollback=False,
                            field17_meaning=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
