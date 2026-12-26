"""Review pinned script histories with identical-looking states.

The relay, its last-slot control and each abandonment use different
disposable profiles. Damaged histories remain comparison data even if their
entire ending transition has the same numeric values as the clean one.
"""
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_garuna_handoffs as garuna
from tools import stoneage_quest_request_interlock_damage as damage
from tools import stoneage_quest_request_quartet_handoffs as physical
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_relay import serialize


def _relay(doc):
    relay.verify(doc)
    data = doc["observation"]
    main = []
    # Script indices 1 and 2 do not choose either placement of the receiver.
    for i, (before, row) in enumerate(zip(relay.inputs(), data["main"], strict=True)):
        source = (relay.FROM, relay.TO)[i % 2]
        expected = relay._expected(relay.Check("main", source, before), True)
        step = physical._step(1+i%2, before, tuple(enumerate(before.ids, 5)), row, expected)
        require(not main or (main[-1].after, main[-1].post_slots) == (before, step.slots),
                "relay actor discontinuity")
        main.append(step)
    failures = []
    for case in relay.controls():
        if case.fault:
            i = int(case.tag.split("-")[0])
            step = physical._step(main[i].site, case.start, main[i].slots,
                                  data["controls"][case.tag], relay._expected(case))
            require(case.start == main[i].before and (relay.FROM, relay.TO)[i%2] == case.path
                    and step.commit_index == main[i].commit_index and not step.grants, "relay failure")
            failures.append(("relay", i, case.fault, 1, step))
    last, = (c for c in relay.controls() if c.tag == "last-slot")
    start = last.start
    one = physical._step(1, start, tuple(enumerate(start.ids, 5)),
                         data["controls"][last.tag], relay._expected(last))
    require(start == relay.Start((2479,)*14, end=(4,)) and one.grants == ((19, 2603),)
            and one.after.now == (32,) and one.post_slots[:-1] == one.slots, "last slot")
    return tuple(main), one, failures


def _transfer():
    doc = damage.routes.load_report()
    damage.routes.verify(doc)
    data = doc["observation"]["transfer"]
    steps = []
    for i, (site, row) in enumerate(zip(transfer.ORDER, data["main"], strict=True)):
        before = transfer.STATES[i]
        case = transfer.Check("main", transfer.PATHS[site], before)
        step = physical._step(site, before, tuple(enumerate(before.ids, 5)),
                              row, transfer._expected(case, True))
        require(step.after == transfer.STATES[i+1], "wrong transfer output")
        steps.append(step)
    failures = []
    for case in transfer.checks():
        if case.fault:
            i = int(case.tag.split("-")[0])
            step = physical._step(steps[i].site, case.start, steps[i].slots,
                                  data["controls"][case.tag], transfer._expected(case))
            require(case.start == steps[i].before and transfer.PATHS[step.site] == case.path
                    and step.commit_index == steps[i].commit_index and not step.grants,
                    "unverified transfer failure")
            failures.append(("transfer", i, case.fault, 1, step))
    return tuple(steps), failures


def _projection(entry):
    # Deliberately forget the observation tag only after the source is bound.
    sites = (damage.pair.FIRST, damage.pair.SECOND, damage.pair.THIRD)
    slots = tuple(enumerate(entry.before.ids, 5))
    post = tuple(enumerate(entry.after.ids, 5))
    grants = tuple(zip(entry.inserted, entry.requested[:len(entry.inserted)], strict=True))
    bag = dict(slots)
    for k in entry.cleared:
        require(k in bag, "wrong interlock debit")
        del bag[k]
    for k, template in grants:
        require(k not in bag, "occupied interlock output")
        bag[k] = template
    require(tuple(sorted(bag.items())) == post, "interlock slot mismatch")
    return Step(sites.index(entry.path)+1, entry.before, entry.after, slots, post, entry.cleared,
                grants, entry.headers, entry.replies, entry.change_index)


@cache
def _bound():
    main, last, failures = _relay(relay.load_report())
    carried, failed_transfers = _transfer()
    failures.extend(failed_transfers)
    records = damage.review()
    clean = tuple(_projection(damage.clean_step(i, r)) for i, r in enumerate(records.main))
    for i, entries in ((2, (h[0] for h in records.histories)), (3, records.failed_42)):
        for entry in entries:
            failed_step = _projection(entry)
            require(entry.fault in ("factory", "insert") and failed_step.before == clean[i].before
                    and failed_step.after != clean[i].after, "not a matched failed handoff")
            failures.append(("interlock", i, entry.fault, 1, failed_step))
    plans = {"relay": main, "last-slot": (last,), "interlock": clean, "transfer": carried}
    for name, index, step in garuna.abandoned():
        parent = garuna.route(name)[index]
        require(step.site != parent.site and step.before == parent.before
                and step.slots == parent.slots == step.post_slots, "unverified abandonment")
        plans["cancel-" + name] = (step,)
    require(len(plans) == 6 and len(failures) == len({r[:4] for r in failures}) == 24,
            "linked handoff scope")
    return MappingProxyType(plans), tuple(failures)


def names():
    return tuple(_bound()[0])


def route(name):
    require(type(name) is str and name in names(), "unverified linked profile")
    return _bound()[0][name]


def failed():
    return _bound()[1]


def summary():
    plans, failures = _bound()
    steps = [s for route_steps in plans.values() for s in route_steps]
    return dict(schema="stoneage.quest.request-linked-handoffs.r1",
                profiles={key: len(v) for key, v in plans.items()},
                pages=sum(len(s.headers) for s in steps), steps=len(steps), faults=len(failures),
                limits=dict(joined_controls=False, movement=False, damaged_history_allowed=False,
                            native_rollback=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
