"""Bind each 71 material confirmation to one actor, slot, site and disposable session."""
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_flag_split as split
from tools import stoneage_quest_request_handoff_recovery as handoff
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = handoff.disk
CONTINUOUS = "preloaded-71"
CONTACTS = ((split.FIRST, 0), (split.SECOND, 0), (CONTINUOUS, 0), (CONTINUOUS, 2))


class Trial:
    """QA for the split and continuous material exchanges. No page survives a reload."""
    def __init__(self, name, index=0):
        require(type(name) is str and type(index) is int and (name, index) in CONTACTS,
                "unknown supplied contact")
        self._index = index
        self.plan = self._plan = handoff._plan(name)
        self._temp = TemporaryDirectory(prefix="quest-flag-confirm-")
        try:
            self.store = self._store = disk.LocalFilesystemPersistenceStore(Path(self._temp.name))
            require(self.store.load(handoff.SLOT) is None, "occupied confirmation slot")
            self.store.save(handoff.SLOT, self.plan.images[0])
            if index == 2:
                require(handoff._publish(self.store, self.plan, 0, self.plan.steps[0])
                        and handoff._read(self.store, self.plan) == (1, 2), "missing first exchange")
            self.reload()
        except BaseException:
            self._temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._pending = None
        self._temp.cleanup()
        self._temp = None

    def _positions(self):
        require(self._temp is not None and self.plan is self._plan and self.store is self._store,
                "closed or changed confirmation owner")
        return handoff._read(self._store, self._plan)

    def reload(self):
        self._pending = None
        positions = self._positions()
        self.actor = self._actor = disk.seq._decode(self.plan.profile, self.plan.images[positions[0]])
        return positions

    def _initial(self):
        require(self._index in self._positions() and self.actor is self._actor
                and disk.encode(self.actor) == self.plan.images[self._index], "stale confirmation actor")

    def _issue(self, index):
        page = disk._Page(self._index, index, self.plan.steps[self._index].headers[index])
        self._pending = (page, index)
        return page

    def open(self):
        require(self._pending is None, "already open")
        self._initial()
        return self._issue(0)

    def respond(self, page, site, button):
        pending, self._pending = self._pending, None
        require(pending is not None and page is pending[0] and type(page) is disk._Page,
                "foreign or consumed confirmation")
        j = pending[1]
        step = self._plan.steps[self._index]
        require(type(site) is int and site == step.site and type(button) is int
                and type(page.index) is type(page.offset) is int and page.index == self._index and page.offset == j
                and page.header == step.headers[j] and all(type(v) is int for v in page.header),
                "changed site, response or page")
        self._initial()
        if button == 8 and page.header == (12, 235):
            return None
        require(button == step.replies[j], "unexpected confirmation response")
        if j != step.commit_index:
            require(j < step.commit_index, "unexpected trailing response")
            return self._issue(j+1)
        require(j == len(step.replies)-1 and handoff._publish(self.store, self.plan, self._index, step),
                "incomplete exchange")
        require(self.reload()[0] == self._index+1, "unverified committed result")
        return None


def report():
    pages = 0
    for name, index in CONTACTS:
        with Trial(name, index) as trial:
            step = trial.plan.steps[index]
            page = trial.open()
            for button in step.replies:
                page = trial.respond(page, step.site, button)
                pages += 1
            require(page is None and trial.reload()[0] == index+1, "did not close")
    return dict(supplied_profiles=3, replies=pages, complete_exchanges=len(CONTACTS), player_write=False)


if __name__ == "__main__":
    print(serialize(report()))
