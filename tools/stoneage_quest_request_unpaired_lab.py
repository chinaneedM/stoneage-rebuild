"""Disposable saves for unpaired requests. Keep every writer out of the save."""
from collections import Counter
from dataclasses import replace
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_other_lab as lab
from tools import stoneage_quest_request_unpaired as event
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize


def _writer(obs, key, before):
    n, i = key
    row = obs["writers"][f"{n}/{i}"]
    if key in event.PET:
        require(row["decline"] is True and row["section"] == i
                and serialize(row["post"]) == serialize(event._post(before)), "changed decline")
        return serialize(row), "unchanged"
    _, active, completed, _, _ = row["post"]
    require(n in before.now and n not in before.end and set(active) & set(completed) == {n},
            "missing conflict")
    return serialize(row), "overlap"


@cache
def _plans():
    receipt = event.load_report()
    obs = receipt["observations"]
    # The prior lab owns the 37/38 trial. Bind its two exact rows without replaying it.
    start, shared = lab._verified()["shared"]
    require(start == event.REQUESTS[37][3] and shared == (
        (serialize(obs["requests"]["37"]), event.previous.LETTER),
        (serialize(obs["writers"]["37/0"]), "overlap")), "different shared profile")
    plans = {}
    for n, (_, _, _, before) in event.REQUESTS.items():
        if n == 37:
            continue
        ids = {30: (2549,), 70: ()}.get(n, before.ids)
        goal = replace(before, ids=ids, now=tuple(sorted((*before.now, n))))
        steps = [(serialize(obs["requests"][str(n)]), goal)]
        if n == 30:
            goal = replace(goal, now=(30, 54))
            steps.append((serialize(obs["carried_54"]), goal))
        if n in event.FOLLOW:
            steps.append(_writer(obs, event.FOLLOW[n], goal))
        plans[str(n)] = before, tuple(steps)
    for key, before in event.INDEPENDENT.items():
        n, i = key
        require(serialize(receipt["independent_inputs"][f"{n}/{i}"]) == serialize(event._post(before)),
                "independent input drift")
        plans[f"independent-{n}-{i}"] = before, (_writer(obs, key, before),)
    return MappingProxyType(plans)


class _Trial(lab._Trial):
    """Use the existing exact-window classifier and atomic R2 publication."""
    profiles = staticmethod(_plans)
    prefix = "unpaired-"


def report():
    profiles, counts = {}, Counter()
    for name in _plans():
        with _Trial(name) as trial:
            outcomes = []
            for text, _ in trial.plan:
                before = trial.last
                outcome = trial.apply(json.loads(text))
                trial.reopen()
                require((outcome == "returned") == (before != trial.last), "wrong publication")
                outcomes.append(outcome)
                counts[outcome] += 1
            profiles[name] = dict(outcomes=outcomes, post=event._post(trial.state))
    require(len(profiles) == 14 and counts == dict(returned=11, unchanged=6, overlap=4), "trial scope")
    return dict(schema="stoneage.quest.request-unpaired-lab.r1", event_blob=event.BLOB,
                reused={"37": "other_lab.shared"}, profiles=profiles, counts=dict(counts),
                limits=dict(earned_inputs=False, travel=False, overlap_reloaded=False, flags_repaired=False,
                            reward_granted=False, service=False, completed=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
