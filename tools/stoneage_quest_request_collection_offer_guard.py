"""Bind collection accept, abandon and re-offer replies to disposable images.

The recorded first vacancy defaults to slot 19. Each contact starts from its
own verified checkpoint. Acknowledging a receipt cannot grant or undo items.
"""
from collections import Counter
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_collection_reoffer as offers
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_checkpoint import CheckpointGuard
from tools.stoneage_quest_request_relay import serialize

disk = offers.disk
SLOT = "collection-offer-guard-r1"


def _contacts(holes):
    for fault in (("factory", "insert", None) if holes else (None,)):
        yield "accept", fault
    if holes:
        yield "abandon", None
        for fault in (("factory", "insert", None) if len(holes) == 2 else (None,)):
            yield "reoffer", fault


@cache
def _plans():
    offers.retry._scope()
    records = offers._expand()
    require(offers.digest(records) == offers.TRACE, "unverified collection offers")
    plans = {}
    for n, holes, rows in records:
        profile = f"collection-reoffer-{n}-" + ("-".join(map(str, holes)) or "none")
        slots = tuple((k, offers.retry.FILLER) for k in range(5, 20) if k not in holes)
        state = offers.Start(tuple(v for _, v in slots), level=offers.events.LEVELS[n])
        origins = {}
        before = disk._image(profile, state, slots, origins)
        for i, ((kind, fault), row) in enumerate(zip(_contacts(holes), rows, strict=True), 1):
            step = offers.binding._step(n, state, slots, row, row)
            require(len(step.headers) == len(step.replies) and step.replies.count(4) == 1
                    and (step.commit_index < 0 or step.replies[step.commit_index] == 4),
                    "unbound collection decision")
            for k, item in step.grants:
                require(k in holes and k not in origins and item == offers.events.ITEMS[n][0],
                        "unverified issued item")
                origins[k] = i
            state, slots = step.after, step.post_slots
            after = disk._image(profile, state, slots, origins)
            require((before != after) == (bool(step.grants) or kind == "abandon")
                    and (before == after or step.replies[-1] == 1 and step.commit_index == len(step.replies)-2),
                    "unverified collection write")
            plans[n, kind, tuple(holes), fault] = profile, i, step, before, after
            before = after
    return MappingProxyType(plans)


class Trial:
    def __init__(self, n, kind, holes=(19,), *, fault=None):
        key = n, kind, holes, fault
        require(type(n) is int and type(kind) is str and type(holes) is tuple
                and all(type(v) is int for v in holes) and (fault is None or type(fault) is str)
                and key in _plans(), "unknown collection offer")
        self.profile, self._number, self._step, self._before, self._after = _plans()[key]
        self._profile = self.profile
        self._start("quest-collection-offer-")

    def _start(self, prefix):
        self._busy = False
        self._guard = CheckpointGuard(self._before)
        self._temp = TemporaryDirectory(prefix=prefix)
        try:
            self._root = Path(self._temp.name)
            store = disk.LocalFilesystemPersistenceStore(self._root)
            require(store.load(SLOT) is None, "occupied collection offer slot")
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

    def _restore(self):
        """Resolve an interrupted write before rebinding this live trial."""
        self._pending = None
        require(self._temp is not None and not self._busy, "closed or busy collection offer")
        store = disk.LocalFilesystemPersistenceStore(self._root)
        raw = store.load(SLOT)
        require(raw in (self._before, self._after), "unknown collection offer checkpoint")
        actor = disk.seq._decode(self._profile, raw)
        self._guard.confirm(raw)
        self.store = self._store = store
        self.actor = self._actor = actor
        return raw

    def reopen(self):
        return self._restore() == self._before

    def _check(self, raw):
        require(self._temp is not None and self.store is self._store and self.profile == self._profile
                and self.store.load(SLOT) == raw, "stale collection offer save")
        self._guard.check(raw)
        try:
            valid = self.actor is self._actor and disk.encode(self.actor) == raw
        except (AttributeError, KeyError, TypeError, ValueError):
            valid = False
        require(valid, "stale collection actor")

    def _issue(self, offset, raw):
        page = disk._Page(self._step.site, offset, self._step.headers[offset])
        self._pending = page, offset, raw
        return page

    def open(self):
        require(not self._busy and self._pending is None, "busy collection offer")
        self._check(self._before)
        return self._issue(0, self._before)

    def _commit(self):
        self._busy = True
        try:
            prior = disk.seq._decode(self._profile, self._before)
            draft = disk.encode(disk._stage(prior, self._step, self._number))
            require(draft == self._after and disk.encode(prior) == self._before,
                    "invalid collection offer draft")
            self._check(self._before)
            if draft != self._before:
                self._guard.publish(self.store, SLOT, self._before, draft)
                self.actor = self._actor = disk.seq._decode(self._profile, draft)
        finally:
            self._busy = False

    def respond(self, page, site, button):
        pending, self._pending = self._pending, None
        require(pending is not None and page is pending[0] and type(page) is disk._Page,
                "foreign or consumed collection offer")
        _, offset, raw = pending
        step = self._step
        require(type(site) is type(page.index) is int and site == page.index == step.site
                and type(page.offset) is int and page.offset == offset
                and type(page.header) is tuple and page.header == step.headers[offset]
                and all(type(v) is int for v in page.header)
                and type(button) is int and button == step.replies[offset], "wrong collection offer reply")
        self._check(raw)
        if offset == step.commit_index:
            self._commit()
            raw = self._after
        if offset+1 < len(step.replies):
            return self._issue(offset+1, raw)
        return None


def report():
    counts = Counter()
    for (n, kind, holes, fault), (_, _, step, before, after) in _plans().items():
        with Trial(n, kind, holes, fault=fault) as trial:
            page = trial.open()
            for i, button in enumerate(step.replies):
                page = trial.respond(page, n, button)
                expected = before if i < step.commit_index else after
                require(trial.store.load(SLOT) == disk.encode(trial.actor) == expected,
                        "wrong collection offer timing")
                counts["replies"] += 1
            require(page is None and trial.reopen() == (before == after), "incorrect offer recovery")
            counts["contacts"] += 1
            counts["failed" if fault else "full" if before == after else kind] += 1
    require(counts == dict(contacts=362, replies=695, accept=60, abandon=60, reoffer=30,
                           full=32, failed=180), "collection offer scope")
    return dict(schema="stoneage.quest.collection-offer-guard.r1", observations_sha256=offers.TRACE,
                counts=dict(counts), limits=dict(player_write=False, native_rollback=False,
                                                multi_writer=False, material_acquisition=False))


if __name__ == "__main__":
    print(serialize(report()))
