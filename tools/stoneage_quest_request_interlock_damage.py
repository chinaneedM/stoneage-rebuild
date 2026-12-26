"""Keep the two damaged event-41 histories separate from the clean route.

The original receipt already verifies the numeric effects and carries state
between calls in each group. A successful retry can reproduce a clean actor
image. It cannot turn that history into a verified checkpoint.
"""
from dataclasses import dataclass, replace
from functools import cache

from tools import stoneage_quest_request_interlock as pair
from tools import stoneage_quest_request_routes as routes
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize


@dataclass(frozen=True, slots=True)
class Observation:
    tag: str
    path: str
    ordinal: int
    before: Start
    after: Start
    fault: str | None
    first_failure: str | None
    headers: tuple
    replies: tuple
    change_index: int
    operations: tuple
    cleared: tuple
    requested: tuple
    inserted: tuple


@dataclass(frozen=True, slots=True)
class Review:
    main: tuple[Observation, ...]
    histories: tuple[tuple[Observation, ...], ...]
    failed_42: tuple[Observation, ...]


def _read(row, tag, path, ordinal, before, after, *, fault=None, history=None, decline=False):
    """Check operations independently of the final item and flag totals."""
    request = (path, ordinal) in ((pair.FIRST, 3), (pair.SECOND, 1))
    replacement = (path, ordinal) == (pair.THIRD, 2)
    event = 41 if ordinal == 3 or replacement else 42
    cleared, requested, inserted = [], [], []
    if request:
        ops = [["take", event]]
    else:
        ops = []
        if not replacement and event == 42:
            cleared = [5]
            ops.append(["remove"])
        requested = [2736 if replacement or event == 41 else 2735]
        ops.append(["create"])
        if fault != "factory":
            ops.append(["insert"])
        if fault is None:
            inserted = [5]
        if not replacement:
            ops += [["clear", event], ["finish", event], ["field17", before.field17 + 1]]
    choice = [ordinal, 1]
    expected = dict(selected=[choice, choice, None if request else choice],
                    headers=[[12, 234], [1, 231]] if request else [[12, 235], [1, 430]],
                    replies=[4, 1], decline=decline, stop="return", changes=[[1 if request else 2, ops]],
                    cleared=cleared, requested=requested, inserted=inserted, post=pair._state(after))
    require(_same(row, expected), "unexpected 41/42 callback: " + tag)
    bag = dict(enumerate(before.ids, 5))
    for slot in row["cleared"]:
        require(bag.pop(slot, None) == 2736, "wrong hand-in slot")
    for slot in row["inserted"]:
        require(slot not in bag, "occupied grant slot")
        bag[slot] = row["requested"][0]
    require(list(bag.items()) == list(enumerate(after.ids, 5)), "unexplained slot change")
    phase, calls = row["changes"][0]
    return Observation(tag, path, ordinal, before, after, fault, history,
                       tuple(map(tuple, row["headers"])), tuple(row["replies"]), phase - 1,
                       tuple(map(tuple, calls)), tuple(cleared), tuple(requested), tuple(inserted))


def _bind(data):
    controls = data["controls"]
    groups = tuple(pair.checks())
    require(type(data["main"]) is list and len(data["main"]) == 7
            and set(controls) == {c.tag for group in groups for c in group}, "41/42 scope")
    states = (*pair.STARTS, pair.DONE)
    main = tuple(_read(data["main"][i], f"main-{i}", path, pair.ORDINALS[i], states[i], states[i+1],
                       decline=True) for i, path in enumerate(pair.ORDER))
    both, ready, done = states[2:]
    missing = replace(done, ids=())
    # These controls were started independently. They are not another
    # callback after the failed 42 reward or after a successful reissue.
    _read(controls["reissue"], "reissue", pair.THIRD, 2, pair.LOST, ready, decline=True)
    idle = dict(selected=[[2, 1], None], headers=[[4, 231]], replies=[4], decline=False, stop="return",
                changes=[], cleared=[], requested=[], inserted=[], post=pair._state(missing))
    require(_same(controls["missing-2735"], idle), "invented replacement for 2735")

    chains, terminal = [], []
    grouped = {tuple(c.tag for c in group): group for group in groups if any(c.fault for c in group)}
    require(len(grouped) == 4, "unreviewed fault group")
    for fault in ("factory", "insert"):
        tags = tuple(k + "-" + fault for k in ("41", "reissue", "retry", "finish"))
        last = "42-" + fault
        require(tags in grouped and (last,) in grouped, "merged or split history")
        chain = []
        before = both
        for case, path, ordinal, after, injected in zip(
                grouped[tags], (pair.THIRD, pair.THIRD, pair.THIRD, pair.FIRST), (3, 2, 2, 0),
                (pair.LOST, pair.LOST, ready, done), (fault, fault, None, None), strict=True):
            require(case == pair.Check(case.tag, path, before, fault=injected), "changed retry input")
            entry = _read(controls[case.tag], case.tag, path, ordinal, before, after,
                          fault=injected, history=tags[0])
            chain.append(entry)
            before = entry.after
        chains.append(tuple(chain))
        case, = grouped[last,]
        require(case == pair.Check(last, pair.FIRST, ready, fault=fault), "changed 42 control")
        terminal.append(_read(controls[last], last, pair.FIRST, 0, ready, missing, fault=fault, history=last))
    return Review(main, tuple(chains), tuple(terminal))


@cache
def review():
    doc = routes.load_report()
    routes.verify(doc)
    return _bind(doc["observation"]["interlock"])


def clean_step(index, entry):
    """Only the original ordered main observations qualify for comparison."""
    main = review().main
    require(type(index) is int and 0 <= index < len(main) and entry is main[index],
            "not an original clean step")
    return main[index]


def summary():
    records = review()
    rows = [r for chain in records.histories for r in chain] + list(records.failed_42)
    equivalent = [r for r in rows if any(r.after == step.after for step in records.main)]
    return dict(schema="stoneage.quest.request-interlock-damage.r1", source=routes.BLOB,
                main_steps=len(records.main), histories=len(records.histories),
                affected=len(rows), faults=sum(r.fault is not None for r in rows),
                failed_but_finished=sum(bool(r.fault) and r.before.end != r.after.end for r in rows),
                failed_reissues=sum(bool(r.fault) and r.before == r.after for r in rows),
                independent_42_failures=len(records.failed_42),
                same_as_clean_after=[r.tag for r in equivalent],
                same_as_clean_pair=[r.tag for r in equivalent if any(
                    r.before == step.before and r.after == step.after for step in records.main)],
                limits=dict(damaged_continuation_saved=False, followup_after_42_failure=False,
                            native_rollback=False, field17_interpreted=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
