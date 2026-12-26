"""Cold-read checks for paired, unpublishable delivery receipts.

After a refusal only the input is on disk. A retry can be evaluated again,
but no checkpoint establishes the right to apply the follow-up. This also
holds when the failed callback left every observable input field unchanged.
"""
from collections import Counter
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_delivery_revisits as audit
from tools import stoneage_quest_request_delivery_restart as disk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

SLOT = "revisit-guard-r1"


@cache
def _pairs():
    entries = audit.report()["entries"]
    pairs = {r["key"]: serialize(r) for r in entries}
    require(len(pairs) == len(entries) > 0, "ambiguous revisit")
    return MappingProxyType(pairs)


def _pair(key):
    require(type(key) is str and key in _pairs(), "unknown revisit")
    return json.loads(_pairs()[key])


def _record(pair, phase):
    require(phase in ("first", "again"), "unknown contact")
    before = pair["before"] if phase == "first" else pair["first"]["post"]
    return dict(key=pair["key"], event=pair["event"], phase=phase, before=before, row=pair[phase])


def _profile(pair):
    return "revisit-" + digest(pair)


def _initial(pair):
    slots, now, end, level, field = pair["before"]
    state = Start(tuple(v for _, v in slots), tuple(now), tuple(end), level, field)
    return disk._image(_profile(pair), state, tuple(map(tuple, slots)), {})


class _Trial:
    """Own only the fixture and its name. Never carry a cursor across reads."""

    def __init__(self, key):
        initial = _initial(_pair(key))
        self.key = key
        self._temp = TemporaryDirectory(prefix="quest-revisit-")
        try:
            require(self.store.load(SLOT) is None, "occupied test slot")
            self.store.save(SLOT, initial)
        except Exception:
            self._temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._temp.cleanup()
        self._temp = None

    @property
    def store(self):
        require(self._temp is not None, "closed test slot")
        return disk.LocalFilesystemPersistenceStore(Path(self._temp.name))

    def check(self, record):
        pair = _pair(self.key)
        payload = self.store.load(SLOT)
        require(payload == _initial(pair), "damaged or foreign input")
        if _same(record, _record(pair, "again")):
            return "orphan"
        if not _same(record, _record(pair, "first")):
            return "unexpected"
        first = record["row"]
        # A failed creation may truncate the request list itself.
        expected = {4: 1, 28: 1, 53: 3, -1: 1}[pair["event"]]
        granted = len(first["inserted"])
        require(first["stop"] == "return" and first["requested"] and not first["cleared"]
                and granted <= len(first["requested"]) <= expected, "unreviewed first contact")
        return "incomplete" if granted < expected else "retained"


def report():
    reasons, outcomes = Counter(), Counter()
    equal = 0
    for key in _pairs():
        pair = _pair(key)
        first, again = (_record(pair, phase) for phase in ("first", "again"))
        equal += int(_same(first["before"], again["before"]))
        with _Trial(key) as trial:
            initial = trial.store.load(SLOT)
            require(trial.check(again) == "orphan", "unearned follow-up")
            result = trial.check(first)
            require(result in ("incomplete", "retained") and trial.check(again) == "orphan"
                    and trial.check(first) == result and trial.store.load(SLOT) == initial,
                    "revisit advanced the slot")
            reasons[result] += 1
            outcomes[pair["outcome"]] += 1
    return dict(schema="stoneage.quest.request-revisit-guard.r1", source=audit.BLOB,
                profiles=len(_pairs()), first=dict(reasons), refused_followups=dict(outcomes),
                unchanged_first_inputs=equal,
                limits=dict(player_write=False, completion_saved=False, reward_saved=False,
                            persistent_cursor=False, native_rollback=False, runtime_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
