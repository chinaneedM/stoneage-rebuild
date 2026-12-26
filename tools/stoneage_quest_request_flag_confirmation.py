"""Bind each 71 material confirmation to one actor, slot, site and disposable session."""

from tools import stoneage_quest_request_flag_split as split
from tools import stoneage_quest_request_handoff_recovery as handoff
from tools import stoneage_quest_request_handoff_windows as windows
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = handoff.disk
CONTINUOUS = "preloaded-71"
CONTACTS = ((split.FIRST, 0), (split.SECOND, 0), (CONTINUOUS, 0), (CONTINUOUS, 2))


class Trial(windows.Trial):
    """The split and continuous 71 exchanges have a verified cancel at the offer."""
    def __init__(self, name, index=0):
        require(type(name) is str and type(index) is int and (name, index) in CONTACTS,
                "unknown supplied contact")
        super().__init__(name, index)

    def _seed(self):
        self.store.save(handoff.SLOT, self.plan.images[0])
        if self._index == 2:
            require(handoff._publish(self.store, self.plan, 0, self.plan.steps[0])
                    and handoff._read(self.store, self.plan) == (1, 2), "missing first exchange")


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
