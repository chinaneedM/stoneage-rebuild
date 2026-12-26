"""Event 65 on the supplied two-item branch of the Poru observation.

The preloaded request, independent delivery and revisit carry one bag and
work area in poru._observe. The empty-bag branch and both interrupted NPC
services have no observed handoff to this run. Keep the existing independent
classification and the missing request terminator.
"""
from functools import cache

from tools import stoneage_quest_request_poru as source
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_delivery_evidence import Step, _same
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_quartet_handoffs import _failure_template, _step
from tools.stoneage_quest_request_relay import serialize

NAME = "supplied-65"
OWNER = ("poru/poru02.create", 0)
ENTRY = Start((18551, 18552), (64,), (63,))
READY = Start(ENTRY.ids, (64, 65), (63,))
DONE = Start((18553,), (64,), (63, 65))


def _sources(doc):
    require(doc["carrier_sha256"] == CARRIER and doc["balance"] == 99
            and doc["materials"]["65"] == list(ENTRY.ids)
            and source.ASK[65] == source.GIVE[65] == "poru/titan"
            and source.SECTIONS[65] == (7, 3) and doc["sources"]["request_closed"][-1] is False,
            "changed Poru source or request terminator")
    site, = [s for s in source.site_report()["sites"] if s["path"] == source.ASK[65]]
    require(site["qualification"] == "center_missing_time" and _same(site["key"], list(OWNER))
            and [OWNER[1], site["block_sha256"], site["script_sha256"], None] in doc["sources"]["centers"],
            "unverified Poru owner or supplied time")


def _boundaries(inputs, stops):
    # The second probe starts afresh with the first item already supplied.
    require(set(inputs) == set(stops) == {"first", "second"}, "missing auxiliary control")
    for i, key in enumerate(("first", "second")):
        initial = Start(ENTRY.ids[:i], READY.now, READY.end)
        expected = dict(selected=[[3-i, 1]]*2, headers=[[0, 12, 235], [0, 1, 430]],
                        decline=True, replies=[4, 1], stop=source.SERVICE,
                        calls=[["create"], ["insert"]], requested=[ENTRY.ids[i]],
                        inserted=[5+i], cleared=[])
        require(_same(inputs[key], source._post(initial)) and _same(stops[key], expected),
                "changed auxiliary input or invented service result")


def _bind(data):
    ask = dict(selected=[[7, 1], [7, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
               decline=True, stop="return", changes=[[1, [["take", 65]]]],
               cleared=[], requested=[], inserted=[], post=source._post(READY))
    ops = [["remove"], ["remove"], ["create"], ["insert"], ["clear", 65], ["finish", 65]]
    hand = dict(selected=[[3, 1]]*3, headers=[[12, 235], [1, 430]], replies=[4, 1],
                decline=True, stop="return", changes=[[2, ops]], cleared=[5, 6],
                requested=[18553], inserted=[5], post=source._post(DONE))
    revisit = dict(selected=[[2, 1], None], headers=[[4, 231]], replies=[4], decline=False,
                   stop="return", changes=[], cleared=[], requested=[], inserted=[], post=source._post(DONE))

    steps = []
    before, slots = ENTRY, tuple(enumerate(ENTRY.ids, 5))
    for label, expected in (("preloaded", ask), ("independent", hand), ("repeat", revisit)):
        require(label in data, "missing supplied contact")
        step = _step(OWNER[1], before, slots, data[label], expected)
        steps.append(step)
        before, slots = step.after, step.post_slots
    require(steps[0].after == READY and steps[1].after == steps[2].after == DONE
            and steps[1].post_slots == steps[2].post_slots and steps[2].commit_index == -1,
            "broken supplied handoff")

    failures = []
    for key, path, state, ordinal, mode in source.controls(65):
        if mode not in ("factory", "insert"):
            continue
        require(key == mode and key in data["controls"] and path == source.GIVE[65]
                and state == READY and ordinal == 3, "wrong delivery control")
        failed_step = _step(OWNER[1], state, steps[1].slots, data["controls"][key],
                            _failure_template(hand, mode, 1))
        require(not failed_step.grants and failed_step.post_slots == ()
                and failed_step.after == Start((), (64,), (63, 65)), "unverified lost reward")
        failures.append((NAME, 1, mode, 1, failed_step))
    require(len(failures) == 2 and {f[2] for f in failures} == {"factory", "insert"}, "fault coverage")
    return tuple(steps), tuple(failures)


@cache
def _verified():
    doc = source.load_report()
    _sources(doc)
    data = doc["observations"]["65"]
    _boundaries(doc["service_inputs"], data["service_stops"])
    return _bind(data)


def names() -> tuple[str, ...]:
    return (NAME,)


def route(name: str) -> tuple[Step, ...]:
    require(type(name) is str and name == NAME, "unknown or unsupplied Poru route")
    return _verified()[0]


def failed() -> tuple[tuple[str, int, str, int, Step], ...]:
    return _verified()[1]


def summary():
    steps, failures = _verified()
    counts = dict(routes=1, steps=len(steps), pages=sum(len(s.headers) for s in steps),
                  changed=sum(s.commit_index >= 0 for s in steps), unchanged=sum(s.commit_index == -1 for s in steps),
                  failures=len(failures), factory=1, insert=1)
    return dict(schema="stoneage.quest.request-poru-handoffs.r1", source=source.BLOB,
                carrier_sha256=CARRIER, counts=counts, supplied=source._post(ENTRY),
                delivery="independent", request_closed=False, site="center_missing_time",
                auxiliary_stops=[dict(item=item, slot=5+i, stop=source.SERVICE) for i, item in enumerate(ENTRY.ids)],
                limits=dict(material_acquisition=False, service_return=False, fixed_presence=False,
                            earned_end63=False, earned_end64=False, movement=False, native_inventory=False,
                            native_rollback=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
