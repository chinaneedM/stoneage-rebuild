"""Check complete and interrupted public traces on disposable single-writer slots.

A cold reader can identify an exact bag and actor, not which of several unchanged
pages a user saw. Preserve all matching positions. Only replay the recorded
no-op between them, and do not write a synthetic "seen" bit to break ties.
"""
from collections import Counter
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_bidirectional_handoffs as pair
from tools import stoneage_quest_request_delivery_restart as disk
from tools import stoneage_quest_request_early_handoffs as early
from tools import stoneage_quest_request_flag_71 as flag71
from tools import stoneage_quest_request_flag_split as split
from tools import stoneage_quest_request_garuna_handoffs as garuna
from tools import stoneage_quest_request_jaruga_handoffs as jaruga
from tools import stoneage_quest_request_linked_handoffs as linked
from tools import stoneage_quest_request_origin_handoffs as origin
from tools import stoneage_quest_request_poru_handoffs as poru
from tools import stoneage_quest_request_quartet_handoffs as quartet
from tools import stoneage_quest_request_sparse_handoffs as sparse
from tools import stoneage_quest_request_supplied_handoffs as supplied
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

SLOT = "handoff-recovery-r1"
SOURCES = (pair, quartet, origin, sparse, garuna, linked, early, jaruga, poru, supplied, flag71, split)


@dataclass(frozen=True, slots=True)
class _Plan:
    name: str
    profile: str
    steps: tuple
    images: tuple[str, ...]


def _successor(profile, pre, step, number):
    # Build an independent target directly from the physical post-state.
    # Preserve old test identities except for actual credited slots.
    bag = disk.seq._decode(profile, pre).session.player_state.inventory
    origins = {slot: bag[disk.seq._slot(slot)].view["origin"]["step"] for slot, _ in step.slots}
    for slot in step.cleared:
        del origins[slot]
    for slot, _ in step.grants:
        require(slot not in origins, "unverified slot replacement")
        origins[slot] = number
    require(sorted(origins) == [k for k, _ in step.post_slots], "wrong surviving slots")
    return disk._image(profile, step.after, step.post_slots, origins)


@cache
def _plan(name):
    require(type(name) is str, "invalid trace name")
    sources = [module for module in SOURCES if name in module.names()]
    require(len(sources) == 1, "unknown or ambiguous trace")
    steps = sources[0].route(name)
    profile = "handoff-" + name + "-r1"
    first = steps[0]
    seen = {(first.before, first.slots)}
    images = [disk._image(profile, first.before, first.slots, {})]
    for i, step in enumerate(steps):
        require(not i or (steps[i-1].after, steps[i-1].post_slots) == (step.before, step.slots),
                "broken actor continuity")
        target = _successor(profile, images[-1], step, i+1)
        if step.commit_index < 0:
            require(step.commit_index == -1 and target == images[-1]
                    and not step.cleared and not step.grants, "unaccounted no-op")
        else:
            # A test-only origin marker cannot disambiguate identical source states.
            require((step.after, step.post_slots) not in seen, "repeat in original actor states")
            seen.add((step.after, step.post_slots))
            require(step.commit_index < len(step.replies) and target not in images,
                    "non-unique changed checkpoint")
        images.append(target)
    return _Plan(name, profile, steps, tuple(images))


def _read(store, plan):
    require(type(plan) is _Plan and plan is _plan(plan.name), "detached handoff plan")
    payload = store.load(SLOT)
    positions = tuple(i for i, image in enumerate(plan.images) if image == payload)
    require(positions and positions[-1] - positions[0] + 1 == len(positions), "unknown save image")
    require(all(plan.steps[i].commit_index == -1 for i in positions[:-1]),
            "changed contact cannot share a checkpoint")
    return positions


def _publish(store, plan, i, observation, *, validate=None, guard=None):
    """A fault's own post-state may be accurate but still incomplete."""
    positions = _read(store, plan)
    require(type(i) is int and 0 <= i < len(plan.steps), "invalid handoff index")
    step = plan.steps[i]
    require(type(observation) is type(step), "incomplete handoff observation")
    pre, target = plan.images[i:i+2]
    require(i in positions and step.commit_index >= 0 and
            (step.site, step.before, step.slots, step.commit_index) ==
            (observation.site, observation.before, observation.slots, observation.commit_index),
            "unbound handoff")
    draft = disk._stage(disk.seq._decode(plan.profile, pre), observation, i+1)
    payload = disk.encode(draft)
    require(payload == _successor(plan.profile, pre, observation, i+1), "misprojected observation")
    if payload != target:
        return False
    if validate is not None:
        validate()
    require(observation is step and store.load(SLOT) == pre, "changed receipt or stale draft")
    if guard is None:
        save_verified(store, SLOT, payload)
    else:
        guard.publish(store, SLOT, pre, payload)
    return True


def _replay(name):
    plan = _plan(name)
    counts = Counter()
    with TemporaryDirectory(prefix="quest-handoff-") as root:
        store = disk.LocalFilesystemPersistenceStore(Path(root))
        store.save(SLOT, plan.images[0])
        for i, step in enumerate(plan.steps):
            require(i in _read(store, plan), "missing input")
            for j, _ in enumerate(zip(step.headers, step.replies, strict=True)):
                if j == step.commit_index:
                    require(_publish(store, plan, i, step), "missing complete handoff")
                    counts["commits"] += 1
                # No in-memory progress is passed to the cold reader.
                store = disk.LocalFilesystemPersistenceStore(Path(root))
                positions = _read(store, plan)
                expected = i + int(0 <= step.commit_index <= j)
                require(expected in positions, "page advanced at the wrong time")
                counts["pages"] += 1
            if step.commit_index == -1:
                require({i, i+1} <= set(_read(store, plan)), "unobserved no-op cursor")
                counts["unchanged"] += 1
            counts["contacts"] += 1
        require(len(plan.steps) in _read(store, plan), "unexpected terminal image")
    return counts


@cache
def _faults():
    cases = {}
    for module in SOURCES:
        for name, i, fault, target, observation in module.failed():
            key = name, i, fault, target
            require(name in module.names() and type(i) is int and 0 <= i < len(module.route(name))
                    and fault in ("factory", "insert") and type(target) is int
                    and target == len(observation.grants)+1 and key not in cases, "ambiguous fault")
            cases[key] = observation
    return MappingProxyType(cases)


def _fault(name, i, fault, target, observation):
    require(type(i) is int and type(target) is int and observation is not None
            and _faults().get((name, i, fault, target)) is observation, "unbound fault trace")
    plan = _plan(name)
    with TemporaryDirectory(prefix="quest-short-grant-") as root:
        store = disk.LocalFilesystemPersistenceStore(Path(root))
        store.save(SLOT, plan.images[i])
        require(not _publish(store, plan, i, observation), "incomplete grant reached disk")
        fresh = disk.LocalFilesystemPersistenceStore(Path(root))
        require(fresh.load(SLOT) == plan.images[i] and i in _read(fresh, plan),
                "failure altered the source image")
        # An isolated new attempt using the complete receipt must still work.
        # The following contact may be a read-only revisit (supplied-65).
        # Only the first matching position must be the new committed step.
        require(_publish(fresh, plan, i, plan.steps[i]) and _read(store, plan)[0] == i+1,
                "valid retry did not advance exactly once")


def summary():
    counts = Counter()
    for source in SOURCES:
        for name in source.names():
            counts.update(_replay(name))
            counts["profiles"] += 1
    for key, observation in _faults().items():
        _fault(*key, observation)
        counts["rejections"] += 1
        counts[key[2]] += 1
        if key[3] == 2:
            counts["second_item"] += 1
    require(counts == dict(profiles=44, contacts=174, pages=371, commits=157, unchanged=17,
                           rejections=104, factory=52, insert=52, second_item=4), "handoff replay scope")
    return dict(schema="stoneage.quest.request-handoff-recovery.r1", counts=dict(counts),
                limits=dict(native_recovery=False, service_result=False, player_write=False,
                            earned_inputs=False, movement=False, persistent_page_cursor=False))


if __name__ == "__main__":
    print(serialize(summary()))
