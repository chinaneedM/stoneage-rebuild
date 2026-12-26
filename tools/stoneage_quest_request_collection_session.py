"""Carry verified collection offers through one disposable slot per initial bag.

Only saved bytes select a subsequent contact. A reply, retry counter or
previous menu position cannot establish eligibility. Delivery fixtures and
the acquisition of missing materials are outside these sessions.
"""
from collections import Counter
from types import MappingProxyType

from tools import stoneage_quest_request_collection_offer_guard as guard
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = guard.disk
SLOT = guard.SLOT


class Session(guard.Trial):
    """Re-enter a recorded contact only when disk and live actor both agree."""

    def __init__(self, n, holes):
        self._records = MappingProxyType({
            (kind, fault): plan for (number, kind, layout, fault), plan in guard._plans().items()
            if number == n and layout == holes
        })
        self._known = frozenset(raw for plan in self._records.values() for raw in plan[-2:])
        super().__init__(n, "accept", holes)

    def _available(self, raw):
        require(raw in self._known, "unknown collection session")
        return tuple(key for key, plan in self._records.items() if plan[-2] == raw)

    def reopen(self):
        self._pending = None
        require(self._temp is not None and not self._busy, "closed or busy collection session")
        self.store = self._store = disk.LocalFilesystemPersistenceStore(self._root)
        raw = self.store.load(SLOT)
        available = self._available(raw)
        self.actor = self._actor = disk.seq._decode(self._profile, raw)
        return available

    def available(self):
        require(self._temp is not None and not self._busy and self._pending is None,
                "closed or pending collection session")
        raw = self.store.load(SLOT)
        self._check(raw)
        return self._available(raw)

    def open(self, kind, *, fault=None):
        key = kind, fault
        require(type(kind) is str and (fault is None or type(fault) is str)
                and key in self.available(), "unavailable collection contact")
        profile, self._number, self._step, self._before, self._after = self._records[key]
        require(profile == self._profile, "wrong collection profile")
        return super().open()


def _run(n, holes, counts):
    with Session(n, holes) as trial:
        # These attempts deliberately cover both controlled fault branches
        # before success. A failure is not a required step of normal play.
        for kind, fault in guard._contacts(holes):
            original = trial.store.load(SLOT)
            page = trial.open(kind, fault=fault)
            replies = trial._step.replies
            for index, button in enumerate(replies):
                page = trial.respond(page, n, button)
                raw = trial.store.load(SLOT)
                expected = trial._after if index >= trial._step.commit_index else original
                require(raw == expected == disk.encode(trial.actor), "wrong session write phase")
                counts["replies"] += 1
            require(page is None and trial.available() == trial.reopen(), "stale session on reopen")
            counts["contacts"] += 1
            counts["unchanged" if raw == original else "changes"] += 1
        items = trial.actor.session.player_state.inventory
        origins = {k.value+5: v.view["origin"]["step"] for k, v in items.items()
                   if v.template_id.value == guard.offers.events.ITEMS[n][0]}
        require(origins == dict(zip(holes, (3, 7))) and len(items) == 15, "changed item lineage")
        # The last blocked actor is still eligible for the same blocked offer.
        # Two grants leave no further *recorded* contact, not a completed quest.
        next_sites = ((("accept", None),), (("reoffer", None),), ())[len(holes)]
        require(trial.available() == next_sites, "invented continuation")
        counts[("full", "held_after_abandon", "accepted_again")[len(holes)]] += 1


def report():
    counts = Counter()
    for n in guard.offers.events.PATHS:
        for holes in guard.offers._vacancies():
            _run(n, holes, counts)
    require(counts == dict(contacts=362, replies=695, changes=150, unchanged=212, full=2,
                           held_after_abandon=30, accepted_again=30), "collection session scope")
    return dict(schema="stoneage.quest.collection-session.r1", observations_sha256=guard.offers.TRACE,
                slots=62, counts=dict(counts), limits=dict(delivery=False, earned_materials=False,
                native_save=False, player_write=False, battle=False))


if __name__ == "__main__":
    print(serialize(report()))
