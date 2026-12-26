"""Bind the continuous empty-bag Jaruga run to its five physical transitions.

All twelve faults are the existing Jaruga subset of delivery_faults. They
start independently and never supply a subsequent input. Loaded controls
and follow-up contacts are outside this route.
"""
from collections import Counter
from functools import cache

from tools import stoneage_quest_request_delivery_faults as prior
from tools import stoneage_quest_request_jaruga as source
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_quartet_handoffs import _failure_template, _step
from tools.stoneage_quest_request_relay import serialize

NAME = "jaruga-18-19"


def _success(i):
    ask = i < 2
    selected = [source.SECTIONS[i], 1]
    requested = ([2466], [2463], [2464], [2465], [2467, 2484])[i]
    cleared = [7, 5, 6] if i == 3 else []
    ops = [["remove"]] * len(cleared) + [["create"], ["insert"]] * len(requested)
    if ask:
        ops.append(["take", source.NUMBERS[i]])
    elif i >= 3:
        ops += [["clear", source.NUMBERS[i]], ["finish", source.NUMBERS[i]]]
    return dict(selected=[selected, selected, None if ask else selected],
                headers=[[12, 234], [1, 231]] if ask else [[12, 235], [1, 430]],
                replies=[4, 1], decline=True, stop="return", changes=[[1 if ask else 2, ops]],
                cleared=cleared, requested=requested, inserted=([5], [6], [7], [5], [6, 7])[i],
                post=source._post(source.STATES[i+1]))


def _failures(controls, steps, earlier):
    subset = [r for r in earlier if r.key.startswith("jaruga/")]
    old = {r.key: r for r in subset}
    require(len(old) == len(subset) == 12, "wrong prior Jaruga subset")
    for key, site, before, fault, target in source.controls():
        if fault is None:
            continue
        indices = [i for i, s in enumerate(steps) if (s.site, s.before) == (site, before)]
        require(len(indices) == 1 and key == f"{indices[0]}_{fault}_{target}"
                and key in controls and "jaruga/" + key in old, "unbound failure input")
        i = indices[0]
        parent, row, receipt = steps[i], controls[key], old.pop("jaruga/" + key)
        success = _success(i)
        if i < 2:
            # A failed request has no receipt page and does not take the task.
            ops = [["create"]] if fault == "factory" else [["create"], ["insert"]]
            expected = dict(success, selected=success["selected"][:2], headers=[[12, 234]],
                            replies=[4], decline=False, changes=[[1, ops]], inserted=[],
                            post=source._post(before))
        else:
            expected = _failure_template(success, fault, target)
        step = _step(site, before, parent.slots, row, expected)
        require(receipt.trace_sha256 == digest(row) and receipt.script == source.PATHS[site]
                and (receipt.fault, receipt.target, receipt.before, receipt.slots)
                == (fault, target, before, parent.slots)
                and (receipt.cleared, receipt.credits, receipt.post, receipt.post_slots)
                == (step.cleared, step.grants, step.after, step.post_slots)
                and step.grants == parent.grants[:target-1] and step.post_slots != parent.post_slots
                and not receipt.write_allowed, "changed previously observed failure")
        yield NAME, i, fault, target, step
    require(not old, "unused Jaruga fault")


def _bind(obs, earlier):
    rows = obs["route"]
    require(type(rows) is list and len(rows) == 5 and source.STATES[0] == Start(level=15)
            and source.ORDER == (3, 1, 2, 1, 3) and source.NUMBERS == (18, 19, -1, 19, 18)
            and source.SECTIONS == (5, 4, 1, 1, 2), "unverified Jaruga order or entry")
    steps = []
    before, slots = source.STATES[0], ()
    for i, row in enumerate(rows):
        step = _step(source.ORDER[i], before, slots, row, _success(i))
        require(step.after == source.STATES[i+1], "unexplained Jaruga actor change")
        steps.append(step)
        before, slots = step.after, step.post_slots
    # The middle exchange retains 2463. The final double grant retains 2465.
    require(steps[2].post_slots[:2] == steps[1].post_slots
            and steps[3].post_slots == ((5, 2465),)
            and slots == ((5, 2465), (6, 2467), (7, 2484)), "material loss or slot shift")
    failures = tuple(_failures(obs["controls"], steps, earlier))
    require(len(failures) == len({row[:4] for row in failures}) == 12, "Jaruga failure scope")
    return tuple(steps), failures


@cache
def _verified():
    doc = source.load_report()
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99
            and prior.SOURCES["jaruga"] == source.BLOB, "wrong Jaruga receipt")
    return _bind(doc["observations"], prior.cases())


def names() -> tuple[str, ...]:
    return (NAME,)


def route(name: str) -> tuple[Step, ...]:
    require(type(name) is str and name == NAME, "unknown Jaruga route")
    return _verified()[0]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    return _verified()[1]


def summary():
    steps, failures = _verified()
    faults = Counter(row[2] for row in failures)
    counts = dict(routes=1, steps=len(steps), pages=sum(len(s.headers) for s in steps),
                  changed=sum(s.commit_index >= 0 for s in steps), unchanged=0, failures=len(failures),
                  second_item=sum(row[3] == 2 for row in failures), **faults)
    require(counts == dict(routes=1, steps=5, pages=10, changed=5, unchanged=0, failures=12,
                           second_item=2, factory=6, insert=6), "Jaruga handoff totals")
    return dict(schema="stoneage.quest.request-jaruga-handoffs.r1", source=source.BLOB,
                carrier_sha256=CARRIER, counts=counts, post_slots=list(map(list, steps[-1].post_slots)),
                overlap=dict(delivery_faults_sha256=prior.CASES_SHA256, key_prefix="jaruga/",
                             reused=len(failures), new_observations=0),
                limits=dict(earned_level=False, movement=False, native_inventory=False, native_rollback=False,
                            failures_in_main_route=False, loaded_inputs=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
