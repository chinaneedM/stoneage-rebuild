"""Disposable saves for the 13/45 controlled collection attempts.

Keep each original physical arrangement. Retry a lost 13 reward only from
the original image. Even a recorded insertion at 45 has no returned actor.
"""
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_collection_retry as retry
from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_quartet_handoffs as binding
from tools.stoneage_quest_request_checkpoint import CheckpointGuard
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

SLOT = "collection-retry-r1"


def _bind(plans):
    # Freeze the verified observations before opening any files. An interrupted
    # service has no post state and never becomes a debit, a Step or a cursor.
    entries, bound = [], {}
    for key, before, slots in retry.seeds():
        require(key in plans and key not in bound, "missing collection arrangement")
        initial, physical, rows = plans[key]
        require((before, slots) == (initial, physical) and len(rows) == 3, "different collection input")
        entries.append([key, slots, rows])
        if key[0] == 45:
            require(all(row["stop"] == retry.events.SERVICE and "post" not in row for row in rows),
                    "unverified service result")
            steps = ()
        else:
            require(key[0] == 13 and all(row["stop"] == "return" for row in rows), "unknown return")
            steps = tuple(binding._step(13, before, slots, row, retry._project(13, slots, fault))
                          for row, fault in zip(rows, retry.FAULTS, strict=True))
            require(all(step.commit_index == 1 and step.replies == (4, 1) and not step.after.now
                        and step.after.end == (13,) for step in steps)
                    and not steps[1].grants and not steps[2].grants, "wrong delivery status")
        bound[key] = before, slots, steps
    require(len(plans) == len(bound) and retry.digest(entries) == retry.TRACE, "unverified retry receipts")
    return MappingProxyType(bound)


@cache
def _cases():
    return _bind(retry.plans())


def _target(profile, initial, slots):
    # Independent of the observed draft. Only original filler slots survive.
    bag = {k: item for k, item in slots if item == retry.FILLER}
    free = next(i for i in range(5, 20) if i not in bag)
    bag[free] = 2450
    post = tuple(sorted(bag.items()))
    state = retry.Start(tuple(v for _, v in post), (), (13,), initial.level, initial.field17)
    return disk._image(profile, state, post, {free: 1})


@dataclass(frozen=True, slots=True, eq=False)
class _Attempt:
    fault: str | None


class Trial:
    def __init__(self, n, layout, shift):
        key = n, layout, shift
        require(type(n) is int and type(layout) is str and type(shift) is int
                and key in _cases(), "unknown collection arrangement")
        initial, slots, self._steps = _cases()[key]
        self.profile = f"collection-{n}-{layout}-{shift}-r1"
        self._before = disk._image(self.profile, initial, slots, {})
        self._after = _target(self.profile, initial, slots) if n == 13 else None
        self._pending = None
        self._guard = CheckpointGuard(self._before)
        self._temp = TemporaryDirectory(prefix="quest-collection-retry-")
        try:
            self._root = Path(self._temp.name)
            store = disk.LocalFilesystemPersistenceStore(self._root)
            require(store.load(SLOT) is None, "occupied collection slot")
            store.save(SLOT, self._before)
            self.reopen()
        except BaseException:
            self._temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._pending = None
        self._temp.cleanup()
        self._temp = None

    def _current(self):
        require(self._temp is not None and self.store is self._store, "closed or redirected collection")
        raw = self.store.load(SLOT)
        self._guard.check(raw)
        return raw == self._before

    def reopen(self):
        self._pending = None
        require(self._temp is not None, "closed collection")
        store = disk.LocalFilesystemPersistenceStore(self._root)
        raw = store.load(SLOT)
        require(raw is not None and raw in (self._before, self._after), "unknown collection image")
        self._guard.confirm(raw)
        self.store = self._store = store
        return raw == self._before

    def begin(self, fault=None):
        require((fault is None or type(fault) is str and fault in retry.FAULTS)
                and self._pending is None and self._current(), "unknown or spent collection")
        token = _Attempt(fault)
        self._pending = token, fault
        return token

    def apply(self, token):
        require(type(token) is _Attempt and self._pending is not None
                and token is self._pending[0], "foreign or spent attempt")
        _, fault = self._pending
        self._pending = None
        require(token.fault is fault, "changed collection fault")
        require(self._current(), "stale collection")
        if not self._steps:
            return False
        step = self._steps[retry.FAULTS.index(fault)]
        original = disk.seq._decode(self.profile, self._before)
        draft = disk.encode(disk._stage(original, step, 1))
        require(disk.encode(original) == self._before and self._current(), "changed collection input")
        if fault is not None:
            require(draft != self._after, "unexpected full reward")
            return False
        require(draft == self._after, "incomplete collection delivery")
        self._guard.publish(self.store, SLOT, self._before, draft)
        return True


def report():
    counts = Counter()
    for key in _cases():
        if key[0] == 13:
            for fault in retry.FAULTS[1:]:
                with Trial(*key) as trial:
                    require(not trial.apply(trial.begin(fault)) and trial.reopen(), "saved damaged delivery")
                    require(trial.apply(trial.begin()) and not trial.reopen(), "lost complete retry")
                    counts[fault] += 1
                    counts["retries"] += 1
        else:
            with Trial(*key) as trial:
                for fault in retry.FAULTS:
                    require(not trial.apply(trial.begin(fault)) and trial.reopen(), "saved service prefix")
                    counts["stopped"] += 1
        counts["arrangements"] += 1
    require(counts == dict(arrangements=225, factory=120, insert=120, retries=240, stopped=315),
            "collection retry coverage")
    return dict(schema="stoneage.quest.collection-retry-lab.r1", observations_sha256=retry.TRACE,
                counts=dict(counts), limits=dict(service_return=False, material_acquisition=False,
                native_rollback=False, player_write=False, movement=False))


if __name__ == "__main__":
    print(serialize(report()))
