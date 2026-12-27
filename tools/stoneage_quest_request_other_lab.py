"""Task-specific refusal checks for unlocated or conflicting callbacks.

Test only the complete numeric input / output of each recorded window.
Never construct a save from an overlapping flag set or a stopped service.
"""
from dataclasses import replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_poru as p
from tools import stoneage_quest_request_uncertain as u
from tools.stoneage_quest_request_checkpoint import CheckpointGuard
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_relay import serialize

seq = travel.seq
SLOT = "only"


def _plans(odd, poru):
    a,b,c = [poru[str(n)] for n in (63,64,65)]
    # A tuple carries the expected post-state. A string records the exact
    # refusal reason. Use the same item slots as the individual fixtures.
    return {
        "region": (Start(), [(odd["request35"], Start(now=(35,)))]),
        "shared": (Start(level=50), [(odd["prefix"][0], u.LETTER), (odd["prefix"][1], "overlap")]),
        "random": (u.BOUNDARIES["supplied_38"], [(odd["independent"]["supplied_38"], "service")]),
        "first": (p.INITIAL[63], [(a["request"], p.ACTIVE[63]), (a["active"], "unchanged"),
                                   (a["offer"], "unchanged")]),
        "replacement": (p.INITIAL[64], [(a["controls"]["refill"], Start((18544,18544), end=(63,)))]),
        "four": (replace(p.INITIAL[64], ids=p.MATERIALS[64]), [
            (b["preloaded"], p.LOADED[64]), (b["ready"], "unchanged"), (b["offer"], "unchanged")]),
        "empty": (p.INITIAL[64], [(b["request"], p.ACTIVE[64]), (b["active"], "unchanged"),
                                    (b["missing"], "unchanged"), (c["request"], p.ACTIVE[65]),
                                    (c["active"], "unchanged"), (c["service_stops"]["first"], "service")]),
        "single": (replace(p.ACTIVE[65], ids=(18551,)), [(c["service_stops"]["second"], "service")]),
        "both": (replace(p.INITIAL[65], ids=p.MATERIALS[65]), [(c["preloaded"], p.LOADED[65]),
                     (c["independent"], p.DONE), (c["repeat"], "unchanged")]),
        **{key: (p.LOADED[65], [(c["controls"][key], "incomplete")]) for key in ("factory","insert")},
    }


def _classify(record, state):
    if "post" not in record:
        require(record["stop"] in (p.SERVICE, u.RANDOM), "unknown missing state")
        return "service"
    slots, active, completed, level, value = record["post"]
    if set(active) & set(completed):
        return "overlap"
    if len(record.get("requested", ())) != len(record.get("inserted", ())):
        return "incomplete"
    if record["post"] == p._post(state):
        return "unchanged"
    require(record.get("stop") == "return" and record["changes"] and level == state.level,
            "not a completed window")
    return "returned"


def _image(name, state):
    require(not set(state.now) & set(state.end), "overlapping task state")
    return seq._fixture("other-" + name, state, tuple(enumerate(state.ids, 5)))


@cache
def _verified():
    raw = _plans(u.load_report()["observations"], p.load_report()["observations"])
    return MappingProxyType({
        key: (state, tuple((serialize(row), post) for row,post in plan))
        for key,(state,plan) in raw.items()
    })


class _Trial:
    profiles = staticmethod(_verified)
    classify = staticmethod(_classify)
    prefix = ""

    def __init__(self, name):
        require(type(name) is str and name in self.profiles(), "unknown trial")
        self.state, self._plan = self.profiles()[name]
        self.name, self._index = self.prefix + name, 0
        self.last = travel.encode(_image(self.name, self.state))
        self._guard = CheckpointGuard(self.last)
        self.temp = TemporaryDirectory(prefix="isolated-windows-")
        try:
            self.store = travel.LocalFilesystemPersistenceStore(Path(self.temp.name))
            require(self.store.load(SLOT) is None, "unexpected save")
            self.store.save(SLOT, self.last)
            self.reload()
        except Exception:
            self.temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.temp.cleanup()

    @property
    def index(self):
        return self._index

    @property
    def plan(self):
        return self._plan

    def reopen(self):
        self._guard.require_idle()
        self.store = travel.LocalFilesystemPersistenceStore(Path(self.temp.name))
        self.reload()

    def reload(self):
        payload = self._guard.read(self.store, SLOT)
        require(self.last == travel.encode(_image(self.name, self.state)), "stale or foreign")
        # Several read-only contacts can share an image. Only the attempted
        # write at the current position can account for a different image.
        if payload != self.last:
            require(self.index < len(self.plan), "closed trial")
            goal = self.plan[self.index][1]
            require(type(goal) is Start and payload == travel.encode(_image(self.name, goal)),
                    "stale or foreign")
        snapshot = seq._decode("other-" + self.name, payload)
        self._guard.confirm(payload)
        if payload != self.last:
            self.last, self.state = payload, goal
            self._index += 1
        self.snapshot = snapshot

    def apply(self, record):
        self._guard.check(self.last)
        self.reload()
        if self.index >= len(self.plan):
            return "closed"
        text, goal = self.plan[self.index]
        if serialize(record) != text:
            return "unexpected"
        outcome = self.classify(record, self.state)
        if type(goal) is str:
            require(goal == outcome, "unreviewed transition")
        else:
            require(outcome == "returned" and record["post"] == p._post(goal), "state not retained")
            leg = seq._Leg("", -1, -1, self.state, goal, tuple(enumerate(self.state.ids, 5)),
                           tuple(map(tuple, record["post"][0])), (), (), -1)
            payload = travel.encode(seq._stage(self.snapshot, leg, None))
            require(payload == travel.encode(_image(self.name, goal)), "other fields changed")
            try:
                self._guard.publish(self.store, SLOT, self.last, payload)
            except OSError:
                self.reload()
                return outcome if self.last == payload else "failed"
            self.last, self.state = payload, goal
        self._index += 1
        self.reload()
        return outcome


def report():
    results = {}
    for name in _verified():
        with _Trial(name) as trial:
            reasons = []
            for raw,_ in trial.plan:
                before = trial.store.load(SLOT)
                result = trial.apply(json.loads(raw))
                require((result == "returned") == (trial.store.load(SLOT) != before), "wrong publication")
                reasons.append(result)
            results[name] = dict(outcomes=reasons, post=p._post(trial.state))
    require(results["shared"]["post"] == p._post(u.LETTER) and results["both"]["post"] == p._post(p.DONE),
            "unexpected endpoint")
    return dict(schema="stoneage.quest.request-other-lab.r1", profiles=results,
                sources=[u.BLOB, p.BLOB], limits=dict(actual_position=False, service_used=False,
                  overlap_reloaded=False, fixed_flags=False, player_write=False, native_rollback=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
