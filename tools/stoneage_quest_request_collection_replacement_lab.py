"""Task 13 immediate replacement on single-writer disposable save images.

One injected fault affects the first opening only. The acknowledgment and
interrupted-receipt paths share a measured revisit, never a delayed grant.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_collection_offer_guard as guard
from tools import stoneage_quest_request_collection_replacement as source
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import Step
from tools.stoneage_quest_request_relay import serialize

disk = guard.disk
SLOT = guard.SLOT


def _bind(plans):
    """Freeze both measured openings and independently build a complete award."""
    records, cases = [], {}
    for (mask, hole), initial, slots in source.seeds():
        for fault in ((None,) if hole == 0 else source.retry.FAULTS):
            key = mask, hole, fault
            require(key in plans and plans[key][:2] == (initial, slots), "unbound replacement input")
            _, _, first, revisit = plans[key]
            header = tuple(first["header"][1:])
            records.append([*key, slots, first, header[0], revisit, revisit])
            bag = dict(slots)
            grants = ()
            if hole == 0:
                require(first == revisit and header == (1, 231) and not first["calls"], "full bag changed")
            else:
                k = next(v for v in range(5, 20) if v not in bag)
                bag[k] = source.ISSUED
                grants = ((k, source.ISSUED),)
                success = first if fault is None else revisit
                require(header == (4, 231) and success["inserted"] == [k]
                        and success["requested"] == [source.ISSUED], "unobserved replacement")
                if fault is not None:
                    require(not first["inserted"] and first["calls"][-1:] == [["take", 13]]
                            and first["state"][0] == list(map(list, slots)), "unexpected failed grant")
            post = tuple(sorted(bag.items()))
            after = replace(initial, ids=tuple(v for _, v in post))
            # The receipt has no commit index. A complete grant is published
            # in open(), before the caller can receive a page.
            step = Step(13, initial, after, slots, post, (), grants, (header,), (header[0],), -1)
            cases[key] = step
    require(len(cases) == len(plans) and source.digest(records) == source.TRACE,
            "changed replacement observations")
    return MappingProxyType(cases)


@cache
def _cases():
    return _bind(source.plans())


class Trial(guard.Trial):
    """Reuse offer ownership, detached staging, atomic publication and receipt checks."""
    def __init__(self, mask, hole=None, fault=None):
        key = mask, hole, fault
        require(type(mask) is int and (hole is None or type(hole) is int)
                and (fault is None or type(fault) is str) and key in _cases(), "unknown replacement")
        self._step = step = _cases()[key]
        self._number = 1 if fault is None else 2
        self._failed_opening = fault is not None
        self._busy = self._issued = False
        self.profile = self._profile = f"replacement-13-{mask}-{hole}-{fault}"
        self._before = disk._image(self.profile, step.before, step.slots, {})
        self._after = disk._image(self.profile, step.after, step.post_slots,
                                  {k: self._number for k, _ in step.grants})
        self._temp = TemporaryDirectory(prefix="quest-replacement-13-")
        try:
            self._root = Path(self._temp.name)
            store = disk.LocalFilesystemPersistenceStore(self._root)
            require(store.load(SLOT) is None, "occupied replacement slot")
            store.save(SLOT, self._before)
            self.reopen()
        except BaseException:
            self._temp.cleanup()
            raise

    def reopen(self):
        before = super().reopen()
        require(not (self._issued and before), "replacement checkpoint rewound")
        self._issued = not before
        return before

    def open(self, site=13):
        require(type(site) is int and site == 13 and not self._busy and self._pending is None,
                "wrong or busy replacement contact")
        self._check(self._after if self._issued else self._before)
        if self._issued:
            # No continuation beyond the observed held-item opening.
            return disk._Page(13, 0, (12, 232))
        if self._failed_opening:
            self._failed_opening = False
        elif self._step.grants:
            self._commit()
            self._issued = True
        return self._issue(0, self._after if self._issued else self._before)


def report():
    counts = Counter()
    for key in _cases():
        _, hole, fault = key
        for interrupted in (False, True):
            with Trial(*key) as trial:
                receipt = trial.open()
                initial_grant = hole != 0 and fault is None
                raw = trial._after if initial_grant else trial._before
                require(trial.store.load(SLOT) == disk.encode(trial.actor) == raw, "opening timing")
                if not interrupted:
                    require(trial.respond(receipt, 13, receipt.header[0]) is None, "unclosed receipt")
                require(trial.reopen() != initial_grant, "changed on restart")
                revisit = trial.open()
                expected = (1, 231) if hole == 0 else (4, 231) if fault else (12, 232)
                require(revisit.header == expected and trial.store.load(SLOT) == trial._after
                        and disk.encode(trial.actor) == trial._after, "unverified revisit")
                counts["interrupted" if interrupted else "acknowledged"] += 1
                counts["full" if hole == 0 else "retried" if fault else "held"] += 1
    require(counts == dict(interrupted=343, acknowledged=343, full=14, retried=448, held=224),
            "replacement replay coverage")
    return dict(schema="stoneage.quest.collection-replacement-lab.r1", observations_sha256=source.TRACE,
                counts=dict(counts), limits=dict(player_write=False, native_rollback=False,
                                                material_acquisition=False, held_reply=False))


if __name__ == "__main__":
    print(serialize(report()))
