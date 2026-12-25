"""Isolate an opening which removes inventory before the first reply.

Use reviewed entry snapshots only. Keep the actual item-bearing save after
the earlier grant, including its slot, even on a subsequent destructive open.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_condition_coverage as evidence
from tools import stoneage_quest_request_other_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize


def _observation(row):
    selected, stop, header, _, delta = row
    return dict(selected=selected, stop=stop, header=header, opening=delta)


@cache
def _plans():
    receipt = evidence.load_report()
    assigned = {}
    for i, (s,row) in enumerate(zip(evidence.visits(),receipt["repeat_openings"],strict=True)):
        if s.level == 4:
            tag = "stopped"
        elif not s.ids or 2589 in s.ids:
            tag = "unchanged"
        else:
            tag = "early_debit"
        assigned[f"repeat-{i}"] = s, ((serialize(_observation(row)),tag),)

    # The actual accepted -1 request supplies the before-state of the next open.
    first = evidence.anon.load_report()["observations"][evidence.BAIT]
    start, given = Start(level=5), Start((2593,),level=5)
    same = [steps for s,steps in assigned.values() if s == given]
    require(first["post"] == lab.p._post(given) and len(same) == 1, "grant to repeat handoff")
    assigned["fresh"] = start, ((serialize(first),given), *same[0])

    groups = evidence._resolve(evidence.request_index()["requests"],receipt["supplements"])
    for (key,_,i,state,_),row in zip(evidence._cases(groups),receipt["observations"],strict=True):
        if i == 2 and key in evidence.REPEATS:
            num = evidence.REPEATS[key]
            assigned[f"repeat-flag-{num}"] = state, ((serialize(_observation(row)),"reasserted"),)
        if key == evidence.BAIT and i == 2:
            require(state == given and serialize(_observation(row)) == same[0][0][0], "different revisit")
    require(len(assigned) == 29, "opening profile count")
    return MappingProxyType(assigned)


class _Trial(lab._Trial):
    profiles = staticmethod(_plans)
    prefix = "opening-"

    @staticmethod
    def classify(row, state):
        if "opening" not in row:
            return lab._classify(row, state)
        delta = row["opening"]
        if delta is None:
            return "stopped" if row["stop"] == "_rand" else "unchanged"
        ops, cleared, requested, inserted, post = delta
        require(row["stop"] == "return" and not requested and not inserted, "unknown opening")
        if cleared:
            removed = [k for k,n in enumerate(state.ids,5) if n == 2593]
            require(cleared == removed and ops == [["remove"]]*len(removed), "unreviewed debit")
            return "early_debit"
        require(post == lab.p._post(state) and ops == [["take",state.now[0]]], "unexpected repeat write")
        return "reasserted"


def report():
    counts = Counter()
    for name in _plans():
        with _Trial(name) as t:
            for text,_ in t.plan:
                previous = t.last
                tag = t.apply(json.loads(text))
                t.reopen()
                require((previous != t.last) == (tag == "returned"), "unsafe publication")
                counts[tag] += 1
            if name == "fresh":
                require(t.state == Start((2593,),level=5), "lost grant on revisit")
    require(counts == dict(returned=1, early_debit=22, reasserted=2, stopped=2, unchanged=3),
            "opening boundaries")
    return dict(schema="stoneage.quest.request-conditions-lab.r1", source=evidence.BLOB,
                profiles=len(_plans()), counts=dict(counts),
                limits=dict(natural_acquisition=False, continuous_native_session=False,
                            native_rollback=False, player_write=False, enabled=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
