"""One finite, verified event 3/5 chain in disposable local saves.

The two adjacent positions are synthetic fixture changes, never a route.
Only measured transitions are available. Decline, close, abandon and deliver
are distinct actions. No abandon or repeat-award operation is exposed.
"""
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_exchange_lab as occupancy
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, decode_local_runtime_save, encode_local_runtime_save,
    restore_local_runtime_occupancy_registry,
)
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import NPC, Site, bindings, frozen_catalogue, indexed, read, require
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

CONTRACT = "quest-request-lab-r1"
PROFILE = "isolated-event-3-5"
SLOT = "request"
REQUEST, ACCEPT = (0, 12, 234), (0, 12, 235)
RECEIPT, CONFIRM = (0, 1, 231), (0, 1, 430)


@dataclass(frozen=True, slots=True)
class _State:
    ids: tuple[int, ...]
    now: tuple[int, ...]
    end: tuple[int, ...]


# Guard the four observed starts and their complete post-images. The save
# records BOTH independent flag sets. The step index is never a save field.
STATES = (
    _State((), (), ()),
    _State((2416,), (3,), ()),
    _State((), (), (3,)),
    _State((2423,), (5,), (3,)),
    _State((2448,), (), (3, 5)),
)


@dataclass(frozen=True, slots=True)
class _Step:
    site: Site
    event: int
    ordinal: int
    before: _State
    after: _State

    @property
    def header(self):
        return REQUEST if self.ordinal == 1 else ACCEPT


def _bind(rows, references):
    require(type(rows) is tuple and len(rows) == 4, "incomplete chain")
    npc = read(NPC)
    sites, _, _ = bindings(frozen_catalogue(), npc)
    creates = indexed(npc["create_rows"])
    steps = []
    arrays = ("before", "now", "end", "after", "post_now", "post_end")
    for i, (row, ref) in enumerate(zip(rows, references, strict=True)):
        require(type(row) is dict and row.keys() == {"path", "event", "ordinal", *arrays}
                and all(type(row[k]) is tuple and all(type(n) is int for n in row[k]) for k in arrays)
                and type(row["path"]) is str and type(row["event"]) is type(row["ordinal"]) is int,
                "request evidence shape")
        path = row["path"]
        site, = sites[path]
        require(row["event"] == (3, 3, 5, 5)[i] and row["ordinal"] == (1, 0, 1, 0)[i]
                and path == ref["path"] == "sainasu/event/event03_" + ("2", "1", "1", "2")[i]
                and ref["qualification"] == "fixed_reference" and tuple(ref["key"]) == site.key
                and type(ref["key"][1]) is int and ref["create_sha256"] == site.file_sha
                and ref["script_sha256"] == creates[site.key][15][0][2]
                and (ref["floor"], ref["x"], ref["y"], ref["block_sha256"])
                == (site.floor, site.x, site.y, site.block_sha), "request identity")
        before = _State(row["before"], row["now"], row["end"])
        after = _State(row["after"], row["post_now"], row["post_end"])
        require((before, after) == STATES[i:i+2], "unverified item or event transition")
        steps.append(_Step(site, row["event"], row["ordinal"], before, after))
    return tuple(steps)


@cache
def _chain():
    from tools.stoneage_quest_request_chain import replay_steps
    from tools.stoneage_quest_request_sites import paired_sites

    return _bind(replay_steps(), (*paired_sites(3), *paired_sites(5)))


@cache
def _population():
    return occupancy._population({s.site for s in _chain()})


def _flags(state):
    return frozenset({"fixture:keep"} | {f"{CONTRACT}:{name}:{event}"
                     for name, numbers in (("NOWEV", state.now), ("ENDEV", state.end))
                     for event in numbers})


def _adjacent(site):
    return MapPosition(site.floor, site.x + 1, site.y)


def _fixture(state, site):
    bag = {InventorySlot(i): InventoryItem(InventorySlot(i), ItemTemplateId(item), {"fixture": CONTRACT})
           for i, item in enumerate(state.ids)}
    player = PersistentPlayerState(character=PlayerState({"level": 1, "gold": 99}), inventory=bag)
    session = LocalRuntimeSessionState(CONTRACT, PROFILE, 1, _adjacent(site), player, _flags(state))
    return LocalRuntimeSaveSnapshot(session, _population())


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=CONTRACT, expected_world_profile=PROFILE)


def _present(snapshot, site):
    registry = restore_local_runtime_occupancy_registry(delta=snapshot.occupancy, initial_occupancy=None)
    occupants = registry.query(occupancy._position(site)).objects
    return (snapshot.session.player_position == _adjacent(site) and len(occupants) == 1
            and occupants[0].object_id == occupancy._object_id(site)
            and occupants[0].kind == CHARACTER and occupants[0].provenance == site.block_sha)


def _reward(item):
    return InventoryItem(InventorySlot(0), ItemTemplateId(item), {"fixture": CONTRACT})


def _stage(snapshot, step, fault):
    """Stress rollback after the local draft has already changed flags and debited the input."""
    player = clone_transaction_state(snapshot.session.player_state)
    if step.before.ids:
        carried = player.inventory.pop(InventorySlot(0))
        require((carried.template_id.value,) == step.before.ids, "wrong delivery")
    require(not player.inventory, "unexpected inventory")
    session = replace(snapshot.session, player_state=player, world_flags=_flags(step.after))
    if step.after.ids and fault != "factory":
        reward = _reward(step.after.ids[0])
        if fault != "insert":
            player.inventory[reward.slot] = reward
    return replace(snapshot, session=session)


@dataclass(frozen=True, slots=True, eq=False)
class _Prompt:
    step: _Step
    header: tuple[int, int, int]


def _lookup(key):
    if type(key) is tuple and len(key) == 2 and type(key[0]) is str and type(key[1]) is int:
        return next((s.site for s in _chain() if s.site.key == key), None)


class _Trial:
    """No imported save, free-form event selector, arbitrary bag or external path."""
    __slots__ = ("__directory", "__store", "__last", "__snapshot", "__pending")

    def __init__(self):
        self.__last = encode_local_runtime_save(_fixture(STATES[0], _chain()[0].site))
        self.__directory = TemporaryDirectory(prefix="quest-request-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__directory.name))
            require(self.store.load(SLOT) is None, "occupied request fixture")
            self.store.save(SLOT, self.__last)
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
    def snapshot(self):
        return self.__snapshot

    @property
    def store(self):
        return self.__store

    def reload(self):
        self.__pending = None
        self.__snapshot = _decode(self.store.load(SLOT))

    def unchanged(self):
        return encode_local_runtime_save(self.snapshot) == self.__last == self.store.load(SLOT)

    def __publish(self, draft, expected):
        payload = encode_local_runtime_save(draft)
        restored = _decode(payload)
        if restored != expected or payload != encode_local_runtime_save(expected):
            return "rejected"
        if not self.unchanged():
            return "stale"
        save_verified(self.store, SLOT, payload)
        self.__snapshot, self.__last = restored, payload
        return "committed"

    def approach(self, key):
        # Controlled fixture setup. Move only the test position, independently
        # of any award or event mutation, and invalidate an earlier prompt.
        self.__pending = None
        site = _lookup(key)
        if site is None or not self.unchanged():
            return "stale"
        if _present(self.snapshot, site):
            return "adjacent"
        session = replace(self.snapshot.session, player_position=_adjacent(site))
        moved = replace(self.snapshot, session=session)
        if not _present(moved, site):
            return "absent"
        result = self.__publish(moved, moved)
        return "adjacent" if result == "committed" else result

    def open(self, key):
        self.__pending = None
        site = _lookup(key)
        if site is None or not self.unchanged() or not _present(self.snapshot, site):
            return "stale"
        if self.snapshot == _fixture(STATES[-1], site):
            return "complete"
        for step in _chain():
            if step.site == site and self.snapshot == _fixture(step.before, site):
                self.__pending = _Prompt(step, step.header)
                return self.__pending
        # In-progress return visits can lead to a separate abandon prompt.
        return "held"

    def respond(self, key, prompt, button, *, fault=None):
        active, self.__pending = self.__pending, None
        if (active is None or active is not prompt or type(button) is not int
                or _lookup(key) != active.step.site or not self.unchanged()
                or not _present(self.snapshot, active.step.site)):
            return "stale"
        step = active.step
        if active.header == RECEIPT:
            return "closed" if button == 1 else "invalid_response"
        if self.snapshot != _fixture(step.before, step.site):
            return "stale"
        if active.header in (REQUEST, ACCEPT):
            if button == 8:
                return "cancelled"
            if button != 4:
                return "invalid_response"
            if active.header == ACCEPT:
                self.__pending = _Prompt(step, CONFIRM)
                return self.__pending
        elif active.header != CONFIRM or button != 1:
            return "invalid_response"
        require(fault is None or (type(fault) is str and fault in ("factory", "insert") and step.after.ids),
                "invalid delivery fault")
        draft = _stage(self.snapshot, step, fault)
        if fault:
            require(draft == _fixture(replace(step.after, ids=()), step.site), "unexpected failed draft")
            return "aborted" if self.unchanged() else "stale"
        result = self.__publish(draft, _fixture(step.after, step.site))
        if result != "committed" or step.header == ACCEPT:
            return result
        # REQUEST already committed on button 4. The receipt never grants again.
        self.__pending = _Prompt(step, RECEIPT)
        return self.__pending


def _first(trial, step):
    token = trial.open(step.site.key)
    require(isinstance(token, _Prompt) and token.step is step and token.header == step.header,
            "unexpected request selection")
    return token


def _pending(trial, step):
    key = step.site.key
    first = _first(trial, step)
    if step.header == REQUEST:
        return first, 4
    last = trial.respond(key, first, 4)
    require(isinstance(last, _Prompt) and last.header == CONFIRM
            and trial.snapshot == _fixture(step.before, step.site) and trial.unchanged(), "premature delivery")
    return last, 1


def _guards(trial, step):
    key = step.site.key
    initial = trial.store.load(SLOT)
    require(trial.respond(key, _first(trial, step), 8) == "cancelled" and trial.unchanged(), "unsafe decline")
    last, button = _pending(trial, step)
    trial.reload()
    require(trial.respond(key, last, button) == "stale", "confirmation survived reload")
    # Match the observed bag substitutions. A request can fill up before
    # button 4. A delivery can lose or duplicate its item before either click.
    changes = [(4, (2479,) * 15)] if step.header == REQUEST else [
        (button, ids) for button in (4, 1) for ids in ((), step.before.ids * 2)]
    for button, ids in changes:
        prompt = _first(trial, step) if button == 4 else _pending(trial, step)[0]
        altered = _fixture(replace(step.before, ids=ids), step.site)
        expected = encode_local_runtime_save(altered)
        trial.snapshot.session.player_state.inventory = altered.session.player_state.inventory
        require(trial.respond(key, prompt, button) == "stale"
                and encode_local_runtime_save(trial.snapshot) == expected
                and trial.store.load(SLOT) == initial, "changed bag accepted")
        trial.reload()
        require(trial.unchanged(), "guard changed save")
    return len(changes)


def _run(fault):
    with _Trial() as trial:
        failures = changed = 0
        for step in _chain():
            key = step.site.key
            require(trial.approach(key) == "adjacent", "missing fixture site")
            if fault is None:
                changed += _guards(trial, step)
            elif step.after.ids:
                last, button = _pending(trial, step)
                require(trial.respond(key, last, button, fault=fault) == "aborted"
                        and trial.respond(key, last, button) == "stale" and trial.unchanged(), "unsafe failure")
                trial.reload()
                require(trial.snapshot == _fixture(step.before, step.site), "persisted failed delivery")
                failures += 1
            token, button = _pending(trial, step)
            result = trial.respond(key, token, button)
            expected = _fixture(step.after, step.site)
            require(trial.snapshot == expected and trial.unchanged(), "wrong commit point")
            if step.header == REQUEST:
                require(isinstance(result, _Prompt) and result.header == RECEIPT
                        and trial.respond(key, result, 1) == "closed" and trial.snapshot == expected,
                        "request receipt effect")
            else:
                require(result == "committed", "uncommitted delivery")
            require(trial.respond(key, token, button) == "stale", "duplicate commit")
            trial.reload()
            require(trial.snapshot == expected and trial.unchanged(), "request reload mismatch")
            if step.header == REQUEST:
                require(trial.open(key) == "held", "offered duplicate or abandon action")
        for site in (_chain()[0].site, _chain()[1].site):
            require(trial.approach(site.key) == "adjacent" and trial.open(site.key) == "complete",
                    "terminal replay")
        return failures, changed


def lab_report():
    failures = {f: _run(f)[0] for f in ("factory", "insert")}
    normal, changed = _run(None)
    require((normal, changed) == (0, 10) and failures == {"factory": 3, "insert": 3}, "chain failure coverage")
    return dict(schema="stoneage.quest.request.lab.r1", observations=4, synthetic_sites=2, runs=3,
                cancelled=4, changed_bag=changed, stale_after_reload=4, duplicate_rejected=12,
                committed_and_reopened=12, receipt_only=6, rollback_retried=failures,
                terminal=dict(now=[], end=[3, 5], items=[2448]),
                limits=dict(abandon_enabled=False, route_verified=False, native_rollback_verified=False,
                            player_write=False, quest_enabled=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
