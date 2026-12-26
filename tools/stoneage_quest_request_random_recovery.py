"""Exercise interrupted debits on disposable snapshots. No service result is available."""
from collections import Counter
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from tools import stoneage_quest_request_handoff_recovery as handoff
from tools import stoneage_quest_request_random_inputs as inputs
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_relay import serialize

disk = handoff.disk
SLOT = handoff.SLOT
cases = inputs.cases


def _record(key):
    require(type(key) is str and key in inputs._records(), "unknown observation")
    return json.loads(inputs._records()[key])


@cache
def _checkpoint(key):
    row = _record(key)
    state = inputs.flag._state(row["before"])
    slots = tuple(map(tuple, row["before"][0]))
    if row["kind"] != "carried":
        profile = "random-" + key
        return profile, disk._image(profile, state, slots, {}), True

    plan = handoff._plan("preloaded-71")
    if row["control"] == "normal":
        last = plan.steps[-1]
        require(len(plan.steps) == 6 and (last.after, last.post_slots) == (state, slots),
                "different carried actor")
        return plan.profile, plan.images[-1], True
    require(row["control"] in ("factory", "insert") and plan.steps[2].before != state,
            "unknown failure or already committed")
    return plan.profile, plan.images[2], False


def _store(root, key, *, create=False):
    root = Path(root)
    require(root.parent == Path(gettempdir()).resolve() and root.name.startswith("quest-random-")
            and root.is_dir() and root.resolve() == root and not root.is_symlink(), "not a lab root")
    directory = root / sha256(key.encode()).hexdigest()
    require(not directory.is_symlink(), "linked profile")
    if create:
        require(not directory.exists(), "occupied profile")
        directory.mkdir(mode=0o700)
    require(directory.is_dir(), "missing profile")
    return disk.LocalFilesystemPersistenceStore(directory)


def seed(root, key):
    """Only bootstrap may publish, including the verified 71 contacts before interruption."""
    row = _record(key)
    _, expected, eligible = _checkpoint(key)
    store = _store(root, key, create=True)
    if row["kind"] == "carried":
        plan = handoff._plan("preloaded-71")
        store.save(SLOT, plan.images[0])
        for i, step in enumerate(plan.steps):
            if not eligible and i == 2:
                failed, = [obs for name, n, tag, target, obs in inputs.flag.failed()
                           if (name, n, tag, target) == (plan.name, i, row["control"], 1)]
                require(not handoff._publish(store, plan, i, failed), "fault became a checkpoint")
                break
            if step.commit_index >= 0:
                require(handoff._publish(store, plan, i, step), "incomplete 71 contact")
            else:
                require(i in handoff._read(store, plan), "contact changed the prefix")
    else:
        store.save(SLOT, expected)
    require(inspect_slot(root, key) == expected, "bad initial save")


def inspect_slot(root, key):
    _record(key)
    profile, expected, _ = _checkpoint(key)
    raw = _store(root, key).load(SLOT)
    require(raw == expected and disk.encode(disk.seq._decode(profile, raw)) == raw,
            "missing, foreign or changed checkpoint")
    return raw


def _slots(player):
    require(all(k == item.slot for k, item in player.inventory.items()), "relocated inventory")
    return sorted([k.value + 5, item.template_id.value] for k, item in player.inventory.items())


def attempt(root, key, record, *, observe=None):
    """Reevaluate the known prefix from disk on every attempt. Never adopt a partial draft."""
    row = _record(key)
    require(_same(record, row), "observation changed or belongs to another input")
    profile, _, eligible = _checkpoint(key)
    raw = inspect_slot(root, key)
    if not eligible:
        return "uncommitted_prefix"
    snapshot = disk.seq._decode(profile, raw)
    original = snapshot.session.player_state
    require(_slots(original) == row["before"][0], "wrong initial slots")
    draft = disk.clone_transaction_state(original)
    for physical in row["cleared"]:
        slot = disk.seq._slot(physical)
        require(slot in draft.inventory, "absent debit")
        del draft.inventory[slot]
        if observe is not None:
            observe("removed", _slots(draft))
    require(_slots(draft) == row["remaining"], "wrong surviving slots")
    if observe is not None:
        observe("refused", _slots(draft))
    require(disk.encode(snapshot) == raw == inspect_slot(root, key), "source changed during refusal")
    return "service_refused"


def report():
    counts = Counter()
    with TemporaryDirectory(prefix="quest-random-") as tmp:
        root = Path(tmp).resolve()
        for key, row in cases().items():
            seed(root, key)
            saved = inspect_slot(root, key)
            result = attempt(root, key, row)
            require(result == attempt(root, key, row) and saved == inspect_slot(root, key),
                    "non-repeatable refusal")
            counts[result] += 1
    require(counts == {"service_refused": 230, "uncommitted_prefix": 2}, "recovery scope")
    return dict(inputs=inputs.summary(), outcomes=dict(counts), attempts_per_source=2,
                scope="disposable snapshots only", service_returns=0, published_after_seed=0)


if __name__ == "__main__":
    print(serialize(report()))
