"""Strict public evidence for the three preloaded event-17 deliveries.

Each branch starts with the same three supplied items. Only the request
and one return with a complete reward are steps. The two later contacts,
fifteen unselected inputs and six lost rewards never supply a successor.
"""
from collections import Counter
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_branching as branches
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

SITES = (171, 172, 173)
INITIAL = Start((2457, 2458, 2459))
READY = Start((*INITIAL.ids, 2505), (17,))
Slots = tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class Step:
    site: int
    before: Start
    after: Start
    slots: Slots
    post_slots: Slots
    cleared: tuple[int, ...]
    grants: Slots
    headers: tuple[tuple[int, int], ...]
    replies: tuple[int, ...]
    commit_index: int


def _same(value, expected):
    """Enforce the native JSON types, including nested bool/int distinctions."""
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return (value.keys() == expected.keys() and all(type(k) is str for k in value)
                and all(_same(value[k], v) for k, v in expected.items()))
    if type(expected) is list:
        return len(value) == len(expected) and all(_same(x, y) for x, y in zip(value, expected))
    return value == expected


def _idle(state, *, revisit):
    return dict(selected=[[1, 1]] if revisit else [[-1, -1]], headers=[], replies=[],
                decline=False, stop="return" if revisit else "_rand", changes=[],
                cleared=[], requested=[], inserted=[], post=branches._post(state))


def _request():
    return dict(selected=[[1, 1], [1, 1], None], headers=[[12, 234], [1, 231]],
                replies=[4, 1], decline=True, stop="return",
                changes=[[1, [["create"], ["insert"], ["take", 17]]]],
                cleared=[], requested=[2505], inserted=[8], post=branches._post(READY))


def _delivery(reward, fault=None):
    # An insert *call* on the failing fork does not imply an inserted slot.
    ops = [["remove"] for _ in READY.ids] + [["create"]]
    if fault != "factory":
        ops.append(["insert"])
    ops += [["clear", 17], ["finish", 17]]
    post = Start(() if fault else (reward,), end=(17,))
    return dict(selected=[[0, 1], [0, 1], [0, 1]], headers=[[12, 235], [1, 430]],
                replies=[4, 1], decline=fault is None, stop="return", changes=[[2, ops]],
                cleared=[5, 6, 7, 8], requested=[reward], inserted=[] if fault else [5],
                post=branches._post(post))


def _step(site, before, after, row, expected):
    require(_same(row, expected), "changed event-17 decision or outcome")
    slots = tuple(enumerate(before.ids, 5))
    post_slots = tuple(map(tuple, row["post"][0]))
    bag = dict(slots)
    for physical in row["cleared"]:
        require(physical in bag, "unoccupied debit")
        del bag[physical]
    grants = tuple(zip(row["inserted"], row["requested"], strict=True))
    for physical, template in grants:
        require(physical not in bag, "occupied grant")
        bag[physical] = template
    require(tuple(sorted(bag.items())) == post_slots and _same(row["post"], branches._post(after)),
            "unexplained delivery transition")
    # compact() phase zero is the opening, reply index zero is phase one.
    (phase, _), = row["changes"]
    return Step(site, before, after, slots, post_slots, tuple(row["cleared"]), grants,
                tuple(map(tuple, row["headers"])), tuple(row["replies"]), phase-1)


def _controls(rows):
    specs = list(branches.controls(17))
    require(type(rows) is dict and set(rows) == {name for name, *_ in specs}, "control scope")
    counts = Counter()
    for name, site, before, field, options in specs:
        if site == 174:
            continue
        require(site in SITES and field is None, "control owner")
        if name == f"without_flag_{site}":
            kind = "without_flag"
            require(before == Start(READY.ids) and not options, "missing flag input")
        elif name.startswith(f"missing_{site}_"):
            kind = "missing_item"
            item = int(name.rsplit("_", 1)[1])
            require(item in READY.ids and before == Start(tuple(n for n in READY.ids if n != item), (17,))
                    and not options, "missing material input")
        else:
            kind = options.get("fault")
            require(kind in ("factory", "insert") and name == f"delivery_{site}_{kind}"
                    and before == READY, "lost reward input")
        expected = (_delivery(branches.REWARDS[site], kind) if kind in ("factory", "insert")
                    else _idle(before, revisit=False))
        require(_same(rows[name], expected), "changed event-17 control")
        counts[kind] += 1
    require(counts == dict(without_flag=3, missing_item=12, factory=3, insert=3), "control coverage")
    return counts


def _bind(data):
    routes = data["routes"]
    require(type(routes) is dict and set(routes) == set(map(str, SITES))
            and tuple(branches.REWARDS) == SITES and branches.MATERIALS == INITIAL.ids, "branch scope")
    counts = _controls(data["controls"])
    counts["controls"] = sum(counts.values())
    plans = {}
    for site in SITES:
        rows = routes[str(site)]
        require(type(rows) is list and len(rows) == 4, "event-17 contact count")
        reward = branches.REWARDS[site]
        done = Start((reward,), end=(17,))
        ask = _step(174, INITIAL, READY, rows[0], _request())
        hand = _step(site, READY, done, rows[1], _delivery(reward))
        require(ask.post_slots == hand.slots, "broken slot handoff")
        plans[site] = ask, hand
        # The original probe visits the two remaining sites in source order.
        # Their compact rows have identical contents and no new page.
        for row in rows[2:]:
            require(_same(row, _idle(done, revisit=True)), "unverified later contact")
            counts["revisits"] += 1
    counts.update(routes=len(plans), steps=sum(map(len, plans.values())))
    return MappingProxyType(plans), MappingProxyType(dict(counts))


@cache
def _verified():
    doc = branches.load_report()
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99
            and doc["sources"]["missing_catalogue_grants"] == list(INITIAL.ids), "event-17 source")
    return _bind(doc["observations"]["17"])


def route(site: int) -> tuple[Step, ...]:
    """Select one observed destination. The request and hand-in share a bag."""
    require(type(site) is int and site in SITES, "unknown event-17 delivery site")
    return _verified()[0][site]


def summary():
    plans, counts = _verified()
    return dict(schema="stoneage.quest.request-delivery-evidence.r1", source=branches.BLOB,
                carrier_sha256=CARRIER, counts=dict(counts), preloaded=list(INITIAL.ids),
                destinations=[dict(site=site, reward=hand.grants[0][1],
                                   commit_indices=[ask.commit_index, hand.commit_index])
                              for site, (ask, hand) in plans.items()],
                limits=dict(materials_earned=False, travel=False, native_inventory=False,
                            native_rollback=False, service_result=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
