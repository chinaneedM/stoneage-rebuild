"""Replay controlled vacancy cases from the three blocked quartet checkpoints.

Only a disposable clone loses filler items. Its profile also binds the source
history because a different starting load can produce the same surviving bag.
"""
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_handoff_recovery as handoff
from tools import stoneage_quest_request_quartet_capacity as cap
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

disk = handoff.disk
SLOT = "quartet-capacity-r1"


def _clone(source, profile, holes, first):
    original = disk.seq._decode(source.profile, source.images[-1])
    player = disk.clone_transaction_state(original.session.player_state)
    for physical in holes:
        slot = disk.seq._slot(physical)
        item = player.inventory.get(slot)
        require(item is not None and item.slot == slot and item.template_id.value == 2479
                and item.view == disk._origin(physical, 0), "not an original filler")
        del player.inventory[slot]
    session = replace(original.session, world_profile=disk.seq._profile(profile), player_state=player)
    raw = disk.encode(replace(original, session=session))
    origins = {k.value+5: item.view["origin"]["step"] for k, item in player.inventory.items()}
    require(disk.encode(original) == source.images[-1]
            and raw == disk._image(profile, first.before, first.slots, origins),
            "changed source or misplaced surviving items")
    return raw


class Trial:
    """The exact disk image identifies all matching positions, including a final no-op."""
    def __init__(self, used, holes):
        state, slots = cap._seed(used, holes)
        source = handoff._plan(f"loaded-{used}")
        self._steps = cap.plans()[used, holes]
        first = self._steps[0]
        require(source.steps[-1].commit_index == -1 and source.images[-2] == source.images[-1]
                and first.site == source.steps[-1].site and (first.before, first.slots) == (state, slots),
                "wrong blocked contact")
        self._profile = f"quartet-retry-{used}-" + ("-".join(map(str, holes)) or "none")
        self._offset = len(source.steps)
        images = [_clone(source, self.profile, holes, first)]
        for i, step in enumerate(self.steps):
            require((step.before, step.slots) == (state, slots), "broken capacity retry")
            if step.commit_index == -1:
                require(i == len(self.steps)-1 and not step.cleared and not step.grants
                        and (step.after, step.post_slots) == (state, slots), "changed blocked retry")
                images.append(images[-1])
            else:
                target = handoff._successor(self.profile, images[-1], step, self._offset+i+1)
                require(0 <= step.commit_index < len(step.replies) and target not in images,
                        "ambiguous capacity change")
                images.append(target)
            state, slots = step.after, step.post_slots
        self._images = tuple(images)
        self._temp = TemporaryDirectory(prefix="quest-quartet-capacity-")
        try:
            self.store = self._store = disk.LocalFilesystemPersistenceStore(Path(self._temp.name))
            require(self.store.load(SLOT) is None, "occupied retry slot")
            self.store.save(SLOT, self._images[0])
        except BaseException:
            self._temp.cleanup()
            raise

    @property
    def steps(self):
        return self._steps

    @property
    def profile(self):
        return self._profile

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._temp.cleanup()
        self._temp = None

    def reload(self):
        require(self._temp is not None and self.store is self._store, "closed or redirected trial")
        raw = self.store.load(SLOT)
        positions = tuple(i for i, image in enumerate(self._images) if raw == image)
        require(positions, "unknown capacity checkpoint")
        return positions

    def apply(self, index, step):
        require(type(index) is int and 0 <= index < len(self.steps)
                and self.steps[index] is step and index in self.reload(), "stale or foreign retry")
        if step.commit_index == -1:
            return False
        pre, target = self._images[index:index+2]
        original = disk.seq._decode(self.profile, pre)
        payload = disk.encode(disk._stage(original, step, self._offset+index+1))
        require(payload == target and disk.encode(original) == pre and index in self.reload(),
                "incomplete reward or changed source")
        save_verified(self.store, SLOT, payload)
        return True


def report():
    counts = Counter()
    for used, holes in cap.plans():
        with Trial(used, holes) as trial:
            counts["profiles"] += 1
            for i, step in enumerate(trial.steps):
                changed = trial.apply(i, step)
                positions = trial.reload()
                require(changed == (step.commit_index >= 0) and i+1 in positions
                        and (i in positions) != changed, "wrong retry checkpoint")
                counts["commits" if changed else "unchanged"] += 1
            if not trial.steps[-1].after.now:
                counts["completed"] += 1
    require(counts == dict(profiles=696, commits=2554, unchanged=137, completed=559),
            "capacity replay scope")
    return dict(schema="stoneage.quest.quartet-capacity-lab.r1", observations_sha256=cap.TRACE,
                counts=dict(counts), limits=dict(player_write=False, earned_space=False,
                native_recovery=False, movement=False))


if __name__ == "__main__":
    print(serialize(report()))
