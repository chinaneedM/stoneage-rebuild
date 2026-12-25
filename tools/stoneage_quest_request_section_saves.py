"""Disposable save boundaries for the remaining selected request windows.

These are closed lists of reviewed receipts. A returned callback may still
have ambiguous debits. Stop before that row instead of editing its result.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_other_lab as lab
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_unnumbered as anon
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize


def _profiles():
    negative = anon.load_report()
    for i, section in enumerate(negative["sections"]):
        key = section["key"]
        before = anon._inputs(anon._terms(section["condition"]))
        row = negative["observations"][key]
        if key in negative["no_grant"]:
            goal = "unchanged"
        elif key in negative["held_debit"]:
            goal = "retained"
        else:
            # The independent debit/credit checks have verified the slot list.
            # Carry only the original non-negative flag sets, never the sentinel.
            ids = tuple(n for _,n in row["post"][0])
            goal = Start(ids, before.now, before.end, before.level, before.field17)
        yield f"minus-{i}", before, [(row, goal)]

    data = stations.load_report()["observations"]
    goals = [Start(stations.REQUIRED[:i], (28,), level=31) for i in range(6)]
    yield "stations", Start(level=31), list(zip(data["chain"][:7], [*goals,"retained"], strict=True))
    for key, _, before, _ in stations.controls():
        if key in ("full_finish","finish_factory","finish_insert","replace_factory","replace_insert"):
            yield key, before, [(data["controls"][key], "incomplete")]

    data = split.load_report()["observations"]
    starts = {k:v for k,v,*_ in split.cases()}
    goals = [Start((2486,)), Start(now=(20,)), Start((2487,),(20,)), Start((2487,),end=(20,)),
             Start(now=(21,),end=(20,)), "unchanged", "service"]
    yield "initial", starts["initial"], list(zip(data["initial"], goals, strict=True))
    yield "exchange", starts["exchange_both"], list(zip(data["exchange_both"], [
        Start((2534,2536),(27,),level=30), "retained"], strict=True))
    for n in (39,40,42):
        key = f"from{n}"
        yield key, starts[key], [(data[key][0], Start(now=(46,),end=(4,n),level=65)),
                                 (data[key][1], "unverified_input")]
    for key in ("end_factory","end_insert","swap_factory","swap_insert"):
        row, = data[key]
        yield key, starts[key], [(row,"incomplete")]

    rows = branches.load_report()["observations"]["cross"]["2-6"]["rows"]
    goals = [Start(now=(6,)), Start((2414,)*2,(6,)), Start((2414,)*3,(2,6)), "shared_debit"]
    yield "shared", Start(), list(zip(rows, goals, strict=True))


@cache
def _plans():
    plans = {key: (before, tuple((serialize(row), goal) for row, goal in steps))
             for key, before, steps in _profiles()}
    require(len(plans) == 39, "save scope")
    return MappingProxyType(plans)


class _Trial(lab._Trial):
    profiles = staticmethod(_plans)
    prefix = "sections-"

    def classify(self, row, state):
        result = lab._classify(row, state)
        if result != "returned":
            return result
        # Only reached after exact record and ordinal comparison. These
        # observations have no generic rule for authorising a larger debit.
        if self.name == self.prefix + "shared" and state.now == (2,6):
            require(state.ids == (2414,)*3 and row["cleared"] == [5,6,7], "unexpected shared loss")
            return "shared_debit"
        if state.now == (46,) and row["requested"] == [2769]:
            require(not state.ids and not row["cleared"], "unexpected exchange inputs")
            return "unverified_input"
        if self.name == self.prefix + "stations" and state.ids == stations.REQUIRED:
            require(not row["cleared"] and row["post"][2] == [28], "unexpected final debit")
            return "retained"
        if self.name == self.prefix + "exchange" and state.now == (27,):
            require(row["cleared"] == [6] and row["post"][0][0] == [5,2534], "wrong retained input")
            return "retained"
        if self.name.startswith(self.prefix + "minus-"):
            n = int(self.name.split("-")[-1])
            if _debit_required()[n] and not row["cleared"]:
                return "retained"
        return result


@cache
def _debit_required():
    return tuple(bool(r["debit"]) for r in anon.load_report()["sections"])


def report():
    counts, profiles = Counter(), {}
    for key in _plans():
        with _Trial(key) as trial:
            reasons = []
            for text, _ in trial.plan:
                before = trial.last
                result = trial.apply(json.loads(text))
                trial.reopen()
                require((result == "returned") == (trial.last != before), "wrong save boundary")
                counts[result] += 1
                reasons.append(result)
            profiles[key] = dict(outcomes=reasons, post=lab.p._post(trial.state))
    require(counts == dict(returned=31, retained=7, unchanged=6, service=1, incomplete=9,
                           unverified_input=3, shared_debit=1), "save outcome counts")
    return dict(schema="stoneage.quest.request-section-saves.r1", profiles=profiles, counts=dict(counts),
                sources=[m.BLOB for m in (anon, stations, split, branches)],
                limits=dict(travel=False, original_debit_semantics=False, native_rollback=False,
                            player_write=False, release=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
