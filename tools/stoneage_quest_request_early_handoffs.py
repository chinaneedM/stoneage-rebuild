"""Bind the independent empty-bag event 1 and event 3/5 observations.

Only returned decision sequences are exposed as steps. Keep the two
page-less contacts after event 5 separate, including the random stop.
Loaded event-1 starts and individual fault controls are independent inputs.
"""
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_delivery_faults as faults
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_quartet_handoffs as physical
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step, _same
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

CHAIN_SITES = {chain.LEFT: 1, chain.RIGHT: 2}


def _first(obs):
    rows = obs["route"]
    require(type(rows) is list and len(rows) == 3 and set(obs["loaded"]) == {"14", "15"},
            "event-1 contact count")
    for occupied in (14, 15):
        require(_same(obs["loaded"][str(occupied)], first._expected_route(occupied)), "loaded event-1 control")
    steps = []
    before, slots = Start(), ()
    for i, (site, row, expected) in enumerate(zip(first.ORDER, rows, first._expected_route(0), strict=True)):
        step = physical._step(site, before, slots, row, expected)
        require((before, step.after) == first.STATES[i:i+2] and row["selected"][0] == [first.SECTIONS[i], 1],
                "wrong event-1 actor or group")
        steps.append(step)
        before, slots = step.after, step.post_slots
    require(steps[1].commit_index == 5 and steps[1].grants == ((5, 2401),)
            and steps[2].cleared == (5,) and steps[2].grants == ((5, 2427),), "event-1 delivery")
    return tuple(steps)


def _chain(obs):
    rows = obs["main"]
    require(type(rows) is list and len(rows) == 6, "event-3/5 contact count")
    steps = []
    before, slots = Start(), ()
    for path, start, row in zip(chain.ORDER, chain.STARTS, rows[:4], strict=True):
        require(start == before, "event-3/5 actor discontinuity")
        expected = chain._expected(chain.Check("route", path, start), True)
        step = physical._step(CHAIN_SITES[path], before, slots, row, expected)
        steps.append(step)
        before, slots = step.after, step.post_slots
    require(before == Start((2448,), end=(3, 5)) and slots == ((5, 2448),), "event-5 endpoint")
    for row, path, stop in zip(rows[4:], (chain.RIGHT, chain.LEFT), ("return", "_rand"), strict=True):
        require(_same(row, chain._expected(chain.Check("done", path, before))) and row["stop"] == stop
                and not row["headers"] and not row["replies"], "unverified post-5 contact")
    return tuple(steps)


def _controls(one, both):
    for key, site, start, options in first.controls():
        if "fault" not in options:
            continue
        index = int(key.split("_")[0])
        fault = options["fault"]
        # The failed material callback still has six replies. Only the
        # final hand-in loses the old item and completes the event.
        good = first._expected_route(0)[index]
        ops = [["remove"]] * len(good["cleared"]) + [["create"]]
        if fault == "insert":
            ops.append(["insert"])
        if index == 2:
            ops.extend([["clear", 1], ["finish", 1]])
        after = start if index == 1 else Start(end=(1,))
        expected = dict(good, decline=False, changes=[[len(good["replies"]), ops]], inserted=[],
                        post=first._post(after))
        yield ("early-1", index, "first/"+key, first.PATHS[site], site, start, fault,
               one["controls"][key], expected)
    for c in chain.checks():
        if c.fault:
            index = int(c.tag.split("-")[0])
            yield ("early-3-5", index, "chain/"+c.tag, c.path, CHAIN_SITES[c.path], c.start, c.fault,
                   both["controls"][c.tag], chain._expected(c))


def _bind(one, both, cases):
    plans = {"early-1": _first(one), "early-3-5": _chain(both)}
    # These are a subset of the previous 46, never ten more observations.
    prior = {case.key: case for case in cases if case.key.startswith(("chain/", "first/"))}
    require(len(cases) == len({case.key for case in cases}) == 46 and len(prior) == 10, "fault reference scope")
    failures = []
    for name, index, key, path, site, start, fault, row, expected in _controls(one, both):
        good = plans[name][index]
        old = prior.pop(key, None)
        require(old is not None and old.trace_sha256 == digest(row) and old.script == path
                and old.fault == fault and type(old.target) is int and old.target == 1 and old.stop == "return"
                and start == old.before == good.before and old.slots == good.slots and site == good.site,
                "mismatched failure case or starting actor")
        step = physical._step(site, start, old.slots, row, expected)
        require(step.commit_index == good.commit_index and step.after != good.after
                and step.after == old.post and step.post_slots == old.post_slots
                and step.cleared == old.cleared and step.grants == old.credits == ()
                and old.requested == tuple(item for _, item in good.grants), "wrong incomplete handoff")
        failures.append((name, index, fault, old.target, step))
    require(not prior and len({r[:4] for r in failures}) == 10, "missing or duplicate early fault")
    return MappingProxyType(plans), tuple(failures)


@cache
def _verified():
    one = first.load_report()
    both = chain.load_report()
    chain.verify(both)
    require(one["carrier_sha256"] == both["carrier_sha256"] == CARRIER
            and one["balance"] == 99, "early source")
    return _bind(one["observations"], both["observation"], faults.cases())


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[Step, ...]:
    require(type(name) is str and name in names(), "unknown early profile")
    return _verified()[0][name]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    return _verified()[1]


def summary():
    plans, failures = _verified()
    steps = [step for plan in plans.values() for step in plan]
    changed = sum(s.before != s.after for s in steps)
    require(changed == len(steps) == 7, "early handoff count")
    return dict(schema="stoneage.quest.request-early-handoffs.r1", carrier_sha256=CARRIER,
                sources=[first.BLOB, chain.BLOB], prior_faults_sha256=faults.CASES_SHA256,
                counts=dict(routes=len(plans), steps=len(steps), pages=sum(len(s.headers) for s in steps),
                            changed=changed, unchanged=len(steps)-changed,
                            failures=len(failures), overlap_with_46=len(failures)),
                independent_loads=[14, 15], post_5_contacts=["return", "_rand"],
                limits=dict(joined_starts=False, movement=False, random_result=False, native_inventory=False,
                            native_rollback=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
