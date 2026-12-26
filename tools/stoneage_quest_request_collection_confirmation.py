"""Two-page collection replies bound to a single actor and disposable save.

Use only the two recorded affirmative replies. The service prefix at 45 has
no return image. Live inventory changes invalidate the offer at either page.
"""
from collections import Counter

from tools import stoneage_quest_request_collection_retry_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = lab.disk
SLOT = lab.SLOT
HEADERS = ((12, 235), (1, 430))


class _Save(lab.Trial):
    """Reuse the retry lab's final disk check to revalidate the live actor too."""
    validate = None

    def _current(self):
        before = super()._current()
        if self.validate is not None:
            self.validate()
        return before


class Trial:
    def __init__(self, n, layout, shift):
        self._site = n
        self._save = _Save(n, layout, shift)
        try:
            self.profile = self._save.profile
            self.reopen()
        except BaseException:
            self._save.__exit__(None, None, None)
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._pending = None
        self._save.__exit__(*exc)

    def reopen(self):
        self._pending = None
        require(self._save.validate is None, "reload during collection staging")
        before = self._save.reopen()
        self.store = self._save.store
        raw = self._save._before if before else self._save._after
        self.actor = self._actor = disk.seq._decode(self._save.profile, raw)
        return before

    def _check_actor(self):
        require(self.store is self._save.store and self.profile == self._save.profile,
                "redirected collection save")
        try:
            valid = self.actor is self._actor and disk.encode(self.actor) == self._save._before
        except (AttributeError, KeyError, TypeError, ValueError):
            valid = False
        require(valid, "stale collection actor")

    def _issue(self, offset):
        page = disk._Page(self._site, offset, HEADERS[offset])
        self._pending = page, offset
        return page

    def open(self):
        require(self._pending is None and self._save.validate is None and self._save._current(),
                "busy or spent collection")
        self._check_actor()
        return self._issue(0)

    def respond(self, page, site, button, *, fault=None):
        pending, self._pending = self._pending, None
        require(pending is not None and page is pending[0] and type(page) is disk._Page,
                "foreign or consumed collection page")
        offset = pending[1]
        require(type(site) is type(page.index) is int and site == self._site == page.index
                and type(page.offset) is int and page.offset == offset
                and type(page.header) is tuple and page.header == HEADERS[offset]
                and all(type(v) is int for v in page.header)
                and type(button) is int and button == (4, 1)[offset], "wrong collection reply")
        require(self._save._current(), "spent collection")
        self._check_actor()
        if offset == 0:
            require(fault is None, "fault before confirmation")
            return self._issue(1)
        if self._site == 45:
            require(not self._save._steps and self._save._after is None, "unverified service return")
        self._save.validate = self._check_actor
        try:
            changed = self._save.apply(self._save.begin(fault))
        finally:
            self._save.validate = None
        before = self.reopen()
        require(changed == (self._site == 13 and fault is None) and before != changed,
                "unexpected collection result")
        return changed


def report():
    counts = Counter()
    for key in lab._cases():
        n = key[0]
        with Trial(*key) as trial:
            counts["arrangements"] += 1
            for fault in ("factory", "insert", None):
                first = trial.open()
                final = trial.respond(first, n, 4)
                require(trial.store.load(SLOT) == disk.encode(trial.actor) == trial._save._before,
                        "changed before confirmation")
                changed = trial.respond(final, n, 1, fault=fault)
                require(changed == (n == 13 and fault is None), "wrong confirmation result")
                counts["replies"] += 2
                counts["stopped" if n == 45 else "committed" if changed else "missing_reward"] += 1
    require(counts == dict(arrangements=225, replies=1350, stopped=315, committed=120,
                           missing_reward=240), "collection confirmation scope")
    return dict(schema="stoneage.quest.collection-confirmation.r1", observations_sha256=lab.retry.TRACE,
                counts=dict(counts), limits=dict(service_return=False, player_write=False,
                                                native_rollback=False, multi_writer=False))


if __name__ == "__main__":
    print(serialize(report()))
