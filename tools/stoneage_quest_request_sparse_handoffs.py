"""Check sparse event-19 bags against three independent event-18 inputs.

The ordered template list in Start omits gaps. Always carry the physical
slots alongside it. Packing is used only to detect a false match.
"""
from functools import cache
from types import MappingProxyType

from tools import stoneage_quest_request_jaruga as source
from tools import stoneage_quest_request_quartet_handoffs as physical
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step, _same
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize


def _delivery(free):
    # Three removals, then an actual replacement at 5. The old copies of
    # 2479 retain their individual slots from 8 through the last used slot.
    slots = [[5, 2465]] + [[i, 2479] for i in range(8, 20-free)]
    ops = [["remove"]] * 3 + [["create"], ["insert"], ["clear", 19], ["finish", 19]]
    return dict(selected=[[1, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1],
                decline=False, stop="return", changes=[[2, ops]], cleared=[7, 5, 6],
                requested=[2465], inserted=[5], post=[slots, [18], [19], 15, 20])


def _comparison(before, free):
    # The final control with one free slot requests two items and marks
    # completion even though it inserts just the first. It is not a route.
    blocked = free == 0
    ops = [["create"], ["insert"]] * 2 + [["clear", 18], ["finish", 18]]
    after = before if blocked else Start(before.ids + (2467, 2484)[:free], end=(18, 19), level=15)
    return dict(selected=[[2, 1]] * 3 + ([None] if blocked else []),
                headers=[[12, 235], [1, 430]] + ([[1, 231]] if blocked else []),
                replies=[4, 1] + ([1] if blocked else []), decline=False, stop="return",
                changes=[] if blocked else [[2, ops]], cleared=[], requested=[] if blocked else [2467, 2484],
                inserted=list(range(20-free, 20)), post=source._post(after))


def _matches(step, before):
    # Compare every actor field twice. The second result is a counterexample,
    # never a condition for making another step available.
    actual = [list(map(list, step.post_slots)), list(step.after.now), list(step.after.end),
              step.after.level, step.after.field17]
    target = source._post(before)
    return _same(actual, target), _same(source._post(step.after), target)


def _bind(rows):
    specs = {key: (site, start, fault, target) for key, site, start, fault, target in source.controls()}
    require(type(rows) is dict and set(rows) == set(specs), "wrong control set")
    plans, comparisons = {}, {}
    for free in range(3):
        key, other = f"3_space_{free}", f"4_space_{free}"
        start = Start((2466, 2463, 2464) + (2479,) * (12-free), (18, 19), level=15)
        final = Start((2465,) + (2479,) * (14-free), (18,), (19,), 15)
        require(specs[key] == (1, start, None, None) and specs[other] == (3, final, None, None),
                "wrong site or starting actor")
        step = physical._step(1, start, tuple(enumerate(start.ids, 5)), rows[key], _delivery(free))
        require(step.post_slots[1:] == step.slots[3:] and step.grants == ((5, 2465),),
                "changed surviving slots")
        require(_same(rows[other], _comparison(final, free)), "changed independent final control")
        plans[f"space-{free}"] = (step,)
        comparisons[other] = final

    failed_inputs = {(site, start) for site, start, fault, _ in specs.values() if fault}
    require(all((s.site, s.before) not in failed_inputs for s, in plans.values()),
            "unreviewed failure on the same input")
    pairs = {(name, tag): _matches(step, before) for name, (step,) in plans.items()
             for tag, before in comparisons.items()}
    require(not any(exact for exact, _ in pairs.values()) and
            [k for k, (_, packed) in pairs.items() if packed] == [("space-0", "4_space_2")],
            "changed sparse handoff comparison")
    return MappingProxyType(plans), MappingProxyType(pairs)


@cache
def _verified():
    doc = source.load_report()
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99, "unknown evidence source")
    return _bind(doc["observations"]["controls"])


def names() -> tuple[str, ...]:
    return tuple(_verified()[0])


def route(name: str) -> tuple[Step, ...]:
    require(type(name) is str and name in names(), "unknown or comparison-only input")
    return _verified()[0][name]


def failed() -> tuple:
    _verified()
    return ()


def summary():
    plans, pairs = _verified()
    return dict(schema="stoneage.quest.request-sparse-handoffs.r1", source=source.BLOB,
                routes=len(plans), steps=len(plans), failures=len(failed()), comparisons=len(pairs),
                physical_matches=sum(exact for exact, _ in pairs.values()),
                packed_only=[list(k) for k, (exact, packed) in pairs.items() if packed and not exact],
                retained_slots={name: [s for s, _ in step.post_slots[1:]] for name, (step,) in plans.items()},
                limits=dict(continued_to_18=False, level_earned=False, material_acquisition=False,
                            movement=False, native_inventory=False, native_rollback=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
