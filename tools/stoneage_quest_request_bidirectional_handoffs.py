"""Bind the four measured event-2 routes to their exact public callbacks.

The earlier branching receipt already covers the opening matrix and final
bags. Here we bind each reply and physical effect to one step. The event-6
comparisons and failed steps never become selectable routes.
"""
from copy import deepcopy
from dataclasses import replace
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_delivery_evidence as evidence
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

# Field 30 is a supplied input. The two routes in each direction have
# different opening groups even when their actor snapshots coincide.
DIRECTIONS = MappingProxyType({1: (22, 21, 1), 2: (21, 22, 1), 4: (21, 22, 2), 8: (22, 21, 2)})
ITEM = MappingProxyType({21: 2414, 22: 2415})


def _sources(doc):
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99
            and branches.ORDERS == {f: d[:2] for f, d in DIRECTIONS.items()}, "changed branch origins")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in frozen_catalogue()["source_event_blocks"] if b["event_number"] == 2}
    for site, other in ((21, 22), (22, 21)):
        path = branches.PATHS[site]
        ask, hand = (blocks[path, i] for i in (2, 1))
        require(ask["raw_type"] == "REQUEST" and hand["raw_type"] == "ACCEPT"
                and ask["item_numeric_refs"] == dict(GetItem=[ITEM[site]], predicate_ITEM=[])
                and hand["item_numeric_refs"] == dict(GetItem=[ITEM[site]], DelItem=[ITEM[other]],
                                                      predicate_ITEM=[ITEM[other]]), "unbound item references")


def _request(group, item, after, slot=5, fault=None):
    ops = [["create"]]
    if fault != "factory":
        ops.append(["insert"])
    if not fault:
        ops.append(["take", 2])
    return dict(selected=[[2, group]] * 2 + ([] if fault else [None]),
                headers=[[12, 234]] + ([] if fault else [[1, 231]]), replies=[4] if fault else [4, 1],
                decline=not fault, stop="return", changes=[[1, ops]], cleared=[], requested=[item],
                inserted=[] if fault else [slot], post=branches._post(after))


def _delivery(item, after, cleared, fault=None):
    ops = [["remove"]] * len(cleared) + [["create"]]
    if fault != "factory":
        ops.append(["insert"])
    ops += [["clear", 2], ["finish", 2]]
    return dict(selected=[[1, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1],
                decline=not fault, stop="return", changes=[[2, ops]], cleared=cleared, requested=[item],
                inserted=[] if fault else cleared[:1], post=branches._post(after))


def _failures(controls, plans):
    expected = list(branches.controls(2))
    require(set(controls) == {k for k, *_ in expected}, "event-2 control scope")
    for key, site, before, field, options in expected:
        if "fault" not in options:
            continue
        fault = options["fault"]
        name = f"field-{field}"
        index = int(key.startswith("delivery_"))
        label = ("request", "delivery")[index]
        require(field in (1, 2) and fault in ("factory", "insert")
                and key == f"{label}_{field}_{fault}", "unmeasured failure")
        good = plans[name][index]
        require((site, before) == (good.site, good.before), "changed failure input")
        after = Start(end=(2,)) if index else Start()
        want = (_delivery(ITEM[site], after, [5], fault) if index else
                _request(1, ITEM[site], after, fault=fault))
        row = controls[key]
        require(evidence._same(row, want), "wrong failed callback or unexpected insertion")
        # An insert attempt has no grant slot. A failed request also has no
        # closing page, while the failed delivery has already ended event 2.
        step = replace(good, after=after, post_slots=(), grants=(), headers=tuple(map(tuple, row["headers"])),
                       replies=tuple(row["replies"]), commit_index=row["changes"][0][0] - 1)
        yield name, index, fault, 1, step


def _six(prefix):
    end = (2,) if prefix else ()
    ready = Start(prefix, (6,), end)
    one = prefix == (2414,)
    issued = [2414] if one else [2414, 2414]
    slots = list(range(5 + len(prefix), 5 + len(prefix) + len(issued)))
    return [
        dict(selected=[[2, 1], [2, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
             decline=True, stop="return", changes=[[1, [["take", 6]]]], cleared=[], requested=[],
             inserted=[], post=branches._post(ready)),
        dict(selected=[[2 if one else 0, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1],
             decline=True, stop="return", changes=[[2, [["create"], ["insert"]] * len(issued)]],
             cleared=[], requested=issued, inserted=slots,
             post=branches._post(replace(ready, ids=prefix + tuple(issued))))]


def _cross(obs):
    cross = obs["cross"]
    require(set(cross) == {"1-2", "2-2", "1-6", "2-6"} and evidence._same(obs["6"]["route"], _six(())),
            "changed comparison set")
    for field in (1, 2):
        ask, hand, group = DIRECTIONS[field]
        for first in (2, 6):
            key = f"{field}-{first}"
            if first == 2:
                order = [ask, hand, 61, 62]
                rows = obs["2"]["routes"][str(field)] + _six((ITEM[hand],))
            else:
                order = [61, 62, ask, hand]
                ready = Start((2414, 2414, ITEM[ask]), (2, 6))
                done = Start((2414, 2414, 2414) if field == 1 else (2415,), (6,), (2,))
                rows = _six(()) + [_request(group, ITEM[ask], ready, 7),
                                  _delivery(ITEM[hand], done, [7] if field == 1 else [5, 6, 7])]
            require(evidence._same(cross[key], dict(order=order, rows=rows)), "changed cross-order effects")
            actual = cross[key]["rows"]
            debit = actual[order.index(hand)]["cleared"]
            issued = actual[order.index(62)]["inserted"]
            # A later use of the same slot number does not establish a loss.
            lost = [s for s in issued if first == 6 and s in debit]
            yield dict(case=key, order=order, cleared_by_2=debit, issued_by_6=issued,
                       lost_from_6=lost, conflict=bool(lost), post_slots=actual[-1]["post"][0])


def _bind(obs):
    data, plans = obs["2"], {}
    require(set(data["routes"]) == set(map(str, DIRECTIONS))
            and set(data["matrix"]) == set(map(str, range(16))), "route scope")
    for field, (ask, hand, group) in DIRECTIONS.items():
        rows, matrix = (data[key][str(field)] for key in ("routes", "matrix"))
        opening = [[2, group], [0, 12, 234], "return", True]
        idle = [[-1, -1], None, "_rand", True]
        require(type(rows) is list and len(rows) == 2 and evidence._same(
            matrix, [opening if site == ask else idle for site in (21, 22)]), "wrong field or site")
        ready, done = Start((ITEM[ask],), (2,)), Start((ITEM[hand],), end=(2,))
        a = evidence._step(ask, Start(), ready, rows[0], _request(group, ITEM[ask], ready))
        b = evidence._step(hand, ready, done, rows[1], _delivery(ITEM[hand], done, [5]))
        require(a.post_slots == b.slots, "broken item handoff")
        plans[f"field-{field}"] = a, b
    failures = tuple(_failures(data["controls"], plans))
    comparisons = list(_cross(obs))
    require(len(failures) == 8 and [r["case"] for r in comparisons if r["conflict"]] == ["2-6"],
            "changed failure or conflict scope")
    return MappingProxyType(plans), failures, comparisons


@cache
def _verified():
    doc = branches.load_report()
    _sources(doc)
    return _bind(doc["observations"])


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[evidence.Step, ...]:
    require(type(name) is str and name in names(), "unknown or comparison-only route")
    return _verified()[0][name]


def failed() -> tuple[tuple[str, int, str, int, evidence.Step], ...]:
    return _verified()[1]


def summary():
    plans, failures, comparisons = _verified()
    return dict(schema="stoneage.quest.request-bidirectional-handoffs.r1", source=branches.BLOB,
                routes=len(plans), steps=sum(map(len, plans.values())), failures=len(failures),
                directions=[dict(field30=f, sites=[ask, hand], group=group,
                                 issued=ITEM[ask], received=ITEM[hand])
                            for f, (ask, hand, group) in DIRECTIONS.items()],
                cross=deepcopy(comparisons), conflicts=sum(r["conflict"] for r in comparisons),
                limits=dict(cross_route=False, field30_origin=False, end6_earned=False, native_inventory=False,
                            native_rollback=False, service_result=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
