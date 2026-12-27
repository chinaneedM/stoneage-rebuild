"""Follow a successful replacement with a keep or abandon reply in the same slot."""
from collections import Counter

from tools import stoneage_quest_request_collection_replacement_lab as immediate
from tools import stoneage_quest_request_collection_revisit as revisit
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = immediate.disk
SLOT = immediate.SLOT


class Trial(immediate.guard.Trial):
    """Prepare a real temporary replacement, then attach its verified next window."""

    def __init__(self, mask, hole, *, interrupted):
        require(type(mask) is int and (hole is None or type(hole) is int) and hole != 0
                and type(interrupted) is bool and (mask, hole, interrupted, 8) in revisit.plans(),
                "no held replacement")
        self._choices = {b: revisit.plans()[mask, hole, interrupted, b] for b in (8, 4)}
        self._initial = prior = immediate.Trial(mask, hole)
        try:
            self._old = prior.open()
            require(self._old.header == (4, 231), "missing immediate notice")
            if interrupted:
                require(not prior.reopen(), "missing replacement on restart")
            else:
                require(prior.respond(self._old, 13, 4) is None, "receipt still open")
            start = prior.open()
            self._step = self._choices[8]
            require(start.header == self._step.headers[0] and prior._step.after == self._step.before
                    and prior._step.post_slots == self._step.slots, "different held opening")
            self._temp, self._root = prior._temp, prior._root
            self.store = self._store = prior.store
            self.actor = self._actor = prior.actor
            self.profile = self._profile = prior.profile
            self._pending, self._busy = None, False
            self._number = 2
            self._before = self._after = prior._after
            self._guard = prior._guard
            self._check(self._before)
        except BaseException:
            prior.__exit__(None, None, None)
            raise

    def __exit__(self, *exc):
        self._pending = self._temp = None
        self._initial.__exit__(*exc)

    def respond(self, page, site, button):
        if (self._pending is not None and self._pending[0] is page and self._pending[1] == 0
                and type(button) is int and button in self._choices):
            self._step = step = self._choices[button]
            position, = [p for p, v in step.slots if v == revisit.replacement.ISSUED]
            self._after = disk._image(self.profile, step.after, step.post_slots, {position: 1})
        return super().respond(page, site, button)


def report():
    counts = Counter()
    for mask, hole, interrupted, button in revisit.plans():
        with Trial(mask, hole, interrupted=interrupted) as trial:
            before = trial.store.load(SLOT)
            ack = trial.respond(trial.open(), 13, button)
            decided = trial.store.load(SLOT)
            require((before != decided) == (button == 4) and ack.header == (1, 231),
                    "wrong choice timing")
            require(trial.respond(ack, 13, 1) is None and trial.reopen() == (button == 8)
                    and disk.encode(trial.actor) == decided, "unstable choice")
            counts["abandoned" if button == 4 else "kept"] += 1
            counts["restarted" if interrupted else "acknowledged"] += 1
    require(counts == dict(abandoned=224, kept=224, restarted=224, acknowledged=224),
            "revisit slot counts")
    return dict(schema="stoneage.quest.collection-revisit-lab.r1", observations_sha256=revisit.TRACE,
                counts=dict(counts), limits=dict(natural_loss=False, player_write=False, native_save=False))


if __name__ == "__main__":
    print(serialize(report()))
