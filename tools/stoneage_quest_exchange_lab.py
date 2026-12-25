"""Replay only pinned numeric observations in a disposable local save.

There is no save path argument, player import, free-form rule, or real item
factory. Each trial starts from a freshly constructed, tagged unit inventory.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache, partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, build_local_runtime_occupancy_delta, decode_local_runtime_save,
    encode_local_runtime_save, restore_local_runtime_occupancy_registry,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_reconcile import REPLAY, sample_index
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

CONTRACT = "quest-exchange-observation-lab-r1"
PROFILE = "isolated-window-samples"
SLOT = "ephemeral-exchange"


def _unit(slot, number):
    return InventoryItem(slot, ItemTemplateId(number), {"fixture": CONTRACT})


def _object_id(site):
    return f"{site.file_sha}/{site.key[1]}"


def _position(site):
    return MapPosition(site.floor, site.x, site.y)


def _population(sites):
    # Deliberately synthetic presence, not proof that these actors spawn.
    registry = RuntimeDynamicOccupancyRegistry()
    for site in sites:
        registry.register_character(object_id=_object_id(site), position=_position(site),
                                    overable=False, provenance=site.block_sha)
    require(len(registry.objects) == len(sites) > 0, "unexpected site population")
    return build_local_runtime_occupancy_delta(registry=registry, initial_occupancy=None)


@cache
def _occupancy():
    sites = {s.site for s in sample_index().values()}
    require(len(sites) == 8, "unexpected site population")
    return _population(sites)


def _fixture(sample, occupancy):
    inventory = {InventorySlot(i): _unit(InventorySlot(i), item) for i, item in enumerate(sample.ids)}
    player = PersistentPlayerState(character=PlayerState({"level": 1, "gold": 99}), inventory=inventory)
    site = sample.site
    pos = MapPosition(site.floor, site.x + 1, site.y)
    require(all(v.position != pos for v in occupancy.upserts), "occupied test position")
    session = LocalRuntimeSessionState(CONTRACT, PROFILE, 1, pos, player, frozenset({"fixture:keep"}))
    return LocalRuntimeSaveSnapshot(session, occupancy)


def _initial(sample):
    require(sample_index().get((sample.site.key, sample.ids)) is sample, "noncanonical sample")
    return _fixture(sample, _occupancy())


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=CONTRACT, expected_world_profile=PROFILE)


def _inventory_ids(snapshot, site):
    session = snapshot.session
    pos, player = session.player_position, session.player_state
    if (session.contract_id != CONTRACT or session.world_profile != PROFILE
            or any(type(n) is not int for n in (pos.x, pos.y, pos.floor_id))
            or pos.floor_id != site.floor or max(abs(pos.x-site.x), abs(pos.y-site.y)) != 1
            or player.pets or player.equipment or player.default_pet_slot is not None):
        return None
    registry = restore_local_runtime_occupancy_registry(delta=snapshot.occupancy, initial_occupancy=None)
    target = registry.objects.get(_object_id(site))
    if not target or target.position != _position(site) or target.provenance != site.block_sha:
        return None
    ids = []
    for i in range(len(player.inventory)):
        slot = InventorySlot(i)
        item = player.inventory.get(slot)
        if (not isinstance(item, InventoryItem) or item.slot != slot or item.view != {"fixture": CONTRACT}
                or not isinstance(item.template_id, ItemTemplateId) or type(item.template_id.value) is not int):
            return None
        ids.append(item.template_id.value)
    return tuple(ids)


def _eligible(snapshot, site):
    return sample_index().get((site.key, _inventory_ids(snapshot, site)))


def _stage(snapshot, sample):
    # Conversion is deliberately limited to the observed unit-slot mapping.
    row = sample.outcome
    require(sample.decision == REPLAY and row.kind == "accepted" and row.outer == row.grant == 1
            and len(row.requested) == len(row.inserted) > 0, "unsupported effect")
    player = clone_transaction_state(snapshot.session.player_state)
    for physical in row.cleared:
        slot = InventorySlot(physical - 5)
        require(player.inventory[slot].template_id.value == sample.ids[slot.value], "wrong input")
        del player.inventory[slot]
    for physical, item in zip(row.inserted, row.requested, strict=True):
        slot = InventorySlot(physical - 5)
        require(slot.value < 15 and slot not in player.inventory, "invalid insertion")
        player.inventory[slot] = _unit(slot, item)
    return replace(snapshot, session=replace(snapshot.session, player_state=player))


@dataclass(frozen=True, eq=False)
class Step:
    """One-use, in-memory identity. It carries no inventory operations."""
    phase: str


class Trial:
    """One test slot in a new private directory, never a caller-provided store."""
    __slots__ = ("__sample", "__store", "__initial", "__pending", "__snapshot", "__directory", "__keyword")

    def __init__(self, sample):
        self.__start(sample, _initial(sample), None)

    @classmethod
    def for_remaining(cls, index, *, keyword_index=0):
        """Only a numbered, verified case can select this second population."""
        from tools.stoneage_quest_exchange_remaining_lab import _select

        sample, occupancy = _select(index, keyword_index)
        trial = cls.__new__(cls)
        trial.__start(sample, _fixture(sample, occupancy), keyword_index)
        return trial

    def __start(self, sample, snapshot, keyword):
        self.__initial = encode_local_runtime_save(snapshot)
        self.__sample = sample
        self.__keyword = keyword
        self.__directory = TemporaryDirectory(prefix="quest-exchange-lab-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__directory.name))
            require(self.store.load(SLOT) is None, "occupied test slot")
            self.store.save(SLOT, self.initial)
            self.reload()
        except Exception:
            self.__directory.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.__pending = None
        self.__directory.cleanup()

    @property
    def store(self):
        return self.__store

    @property
    def initial(self):
        return self.__initial

    @property
    def sample(self):
        return self.__sample

    @property
    def pending(self):
        return self.__pending

    @property
    def snapshot(self):
        return self.__snapshot

    def reload(self):
        self.__pending = None
        self.__snapshot = _decode(self.store.load(SLOT))

    def _matches(self, key, keyword_index=0):
        # Conservative local policy: invalidate changed terms, even when the
        # original program could reselect another section at its next scan.
        if (type(keyword_index) is not int or keyword_index != (self.__keyword or 0)
                or type(key) is not tuple or len(key) != 2 or type(key[0]) is not str or type(key[1]) is not int
                or key != self.sample.site.key or self.store.load(SLOT) != self.initial):
            return False
        if encode_local_runtime_save(self.snapshot) != self.initial:
            return False
        if self.__keyword is None:
            return _eligible(self.snapshot, self.sample.site) is self.sample
        return _inventory_ids(self.snapshot, self.sample.site) == self.sample.ids

    def open(self, key, *, keyword_index=0):
        self.__pending = None
        if not self._matches(key, keyword_index):
            return "stale"
        if self.sample.decision != REPLAY:
            return self.sample.decision
        self.__pending = Step("first")
        return self.pending

    def respond(self, key, step, response, *, keyword_index=0):
        current, self.__pending = self.pending, None
        if (current is None or step is not current or type(response) is not int
                or not self._matches(key, keyword_index)):
            return "stale"
        if current.phase == "first":
            if response == 8:
                return "cancelled"
            if response != 4:
                return "invalid_response"
            self.__pending = Step("last")
            return self.pending
        if current.phase != "last" or response != 1:
            return "invalid_response"
        candidate = _stage(self.snapshot, self.sample)
        payload = encode_local_runtime_save(candidate)
        restored = _decode(payload)
        expected = {InventorySlot(n - 5): InventoryItem(InventorySlot(n - 5), ItemTemplateId(item),
                                                       {"fixture": CONTRACT})
                    for n, item in zip(self.sample.outcome.inserted, self.sample.outcome.requested, strict=True)}
        player = replace(self.snapshot.session.player_state, inventory=expected)
        check = replace(self.snapshot, session=replace(self.snapshot.session, player_state=player))
        require(candidate == restored == check and payload == encode_local_runtime_save(check),
                "unexpected staged output")
        if not self._matches(key, keyword_index):
            return "stale"
        # Publish in memory only after the atomic filesystem replacement.
        self.store.save(SLOT, payload)
        self.__snapshot = restored
        return "replayed"


def replay(sample):
    with Trial(sample) as lab:
        return _exercise(lab)


def _exercise(lab, *, keyword_index=0):
    sample = lab.sample
    key = sample.site.key
    prompt = partial(lab.open, key, keyword_index=keyword_index)
    reply = partial(lab.respond, key, keyword_index=keyword_index)
    first = prompt()
    if sample.decision != REPLAY:
        require(first == sample.decision and lab.pending is None and lab.store.load(SLOT) == lab.initial,
                "held sample changed")
        return first
    require(reply(first, 8) == "cancelled" and lab.pending is None
            and encode_local_runtime_save(lab.snapshot) == lab.initial == lab.store.load(SLOT),
            "cancellation changed state")
    last = reply(prompt(), 4)
    require(isinstance(last, Step) and lab.pending is last and last.phase == "last", "missing confirmation")
    lab.reload()
    require(reply(last, 1) == "stale" and lab.store.load(SLOT) == lab.initial,
            "reused prompt after reload")
    before = lab.snapshot
    last = reply(prompt(), 4)
    require(reply(last, 1) == "replayed", "replay failed")
    lab.reload()
    after = lab.snapshot
    require(encode_local_runtime_save(before) == lab.initial and before.occupancy == after.occupancy
            and replace(before.session, player_state=after.session.player_state) == after.session
            and before.session.player_state.character == after.session.player_state.character,
            "unrelated state changed")
    expected = {slot - 5: item for slot, item in
                zip(sample.outcome.inserted, sample.outcome.requested, strict=True)}
    require({k.value: v.template_id.value for k, v in after.session.player_state.inventory.items()}
            == expected and reply(last, 1) == "stale" and prompt() == "stale",
            "unexpected post-state or duplicate request")
    return "replayed"


if __name__ == "__main__":
    cases = list(sample_index().values())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=int, choices=range(1, len(cases)+1))
    n = parser.parse_args().case
    if n:
        case = cases[n - 1]
        print(json.dumps(dict(scope=CONTRACT, site=case.site.key, section=case.outcome.ordinal,
                              units=len(case.ids), status=replay(case))))
    else:
        print(json.dumps(dict(scope=CONTRACT, site_samples=dict(Counter(map(replay, cases))))))
