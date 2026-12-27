"""Replay four pinned, script-only sequences on separate disposable save profiles.

No coordinates are inferred for the completion-4 script. The position required
by the save codec is an inert placeholder and the occupancy registry is empty.
Faults stress local draft isolation, not native rollback or item factories.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_lab as base
from tools import stoneage_quest_request_relay_lab as relay
from tools import stoneage_quest_request_routes_lab as routes
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, build_local_runtime_occupancy_delta,
    decode_local_runtime_save, encode_local_runtime_save,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

SLOT = "sequence"
ORDER = {"interlock_first": ("interlock", "relay"), "relay_first": ("relay", "interlock"),
         "from23": ("transfer",), "from24": ("transfer",)}
EMPTY = build_local_runtime_occupancy_delta(registry=RuntimeDynamicOccupancyRegistry(), initial_occupancy=None)
KEEP = frozenset({"other:unchanged"})


@dataclass(frozen=True, slots=True)
class _Leg:
    path: str
    event: int
    ordinal: int
    before: Start
    after: Start
    slots: tuple
    post_slots: tuple
    headers: tuple
    replies: tuple
    commit_index: int

    @property
    def incoming(self):
        old = dict(self.slots)
        return tuple((k, n) for k, n in self.post_slots if old.get(k) != n)


def _expected(name):
    """Cross-check the new observations against the earlier independent fixtures."""
    if name in ("from23", "from24"):
        n = int(name[-2:])
        path = "giiru/event/garunaev2" if n == 23 else "giiru/event/garunaev5"
        state = Start((2414,), (n,), level=31)
        yield path, n, 3, Start(level=31), state, routes.ASK, (4, 1), 0
    else:
        state = Start(end=(4,), level=30)
        yield "my/chengren/chengren.arg", 4, 0, Start(level=30), state, routes.GIVE, (4, 1), 1
    for group in ORDER[name]:
        multi = group == "relay"
        legs = relay._legs() if multi else routes._legs(group)
        seed = legs[0].before
        # Carry the already acquired prefix, opaque integer and unrelated flags.
        prefix = state.ids[:len(state.ids) - len(seed.ids)]
        active, done = set(state.now) - set(seed.now), set(state.end) - set(seed.end)
        level, field = state.level, state.field17

        def carried(s):
            delta = 0 if multi else s.field17 - seed.field17
            return Start(prefix + s.ids, tuple(sorted(active | set(s.now))),
                         tuple(sorted(done | set(s.end))), level, field + delta)

        for i, leg in enumerate(legs):
            require(state == carried(leg.before), "sequence join")
            if multi:
                path = relay.REQUESTER if leg.pages == relay.ASK else relay.RECEIVER
                pages, replies = zip(*leg.pages)
                commit = leg.commit_page
            else:
                path = routes.PLAN[group][i][0]
                pages, replies, commit = leg.pages, (4, 1), leg.commit_index
            after = carried(leg.after)
            yield path, leg.event, leg.ordinal, state, after, pages, replies, commit
            state = after


def _bind(name, rows):
    require(type(name) is str and name in ORDER and type(rows) is tuple, "invalid sequence")
    legs = []
    for row, expected in zip(rows, _expected(name), strict=True):
        path, number, ordinal, pre, post, pages, replies, commit = expected
        fields = dict(path=path, event=number, ordinal=ordinal, level=pre.level,
                      before=pre.ids, after=post.ids, slots=tuple(enumerate(pre.ids, 5)),
                      post_slots=tuple(enumerate(post.ids, 5)), now=pre.now, end=pre.end,
                      post_now=post.now, post_end=post.end, field17=pre.field17,
                      post_field17=post.field17, headers=tuple(p[1:] for p in pages),
                      replies=replies, commit_index=commit)
        require(type(row) is dict and row.keys() == fields.keys()
                and all(routes._identical(row[k], v) for k, v in fields.items()), "unverified sequence state")
        leg = _Leg(path, number, ordinal, pre, post, row["slots"], row["post_slots"],
                   row["headers"], row["replies"], commit)
        require(len(leg.incoming) <= 1 and (not legs or legs[-1].post_slots == leg.slots),
                "sequence slot continuity")
        legs.append(leg)
    return tuple(legs)


@cache
def _legs(name):
    from tools.stoneage_quest_request_sequence import replay_steps

    return _bind(name, replay_steps(name))


def _profile(name):
    return "isolated-request-sequence-" + name


def _slot(physical):
    require(type(physical) is int and 5 <= physical <= 19, "invalid physical slot")
    return InventorySlot(physical - 5)


def _fixture(name, state, slots, *, gold=99):
    bag = {_slot(k): InventoryItem(_slot(k), ItemTemplateId(n), {"fixture": base.CONTRACT}) for k, n in slots}
    require(len(bag) == len(slots) and tuple(n for _, n in slots) == state.ids, "inventory projection")
    player = PersistentPlayerState(PlayerState({"level": state.level, "gold": gold, "field17": state.field17}), bag)
    session = LocalRuntimeSessionState(base.CONTRACT, _profile(name), 1, MapPosition(0, 0, 0), player,
                                       KEEP | base._flags(state))
    return LocalRuntimeSaveSnapshot(session, EMPTY)


def _decode(name, payload):
    return decode_local_runtime_save(payload, expected_contract_id=base.CONTRACT,
                                     expected_world_profile=_profile(name))


def _stage(snapshot, leg, fault):
    """Only the observed physical slot differences may be applied to a clone."""
    player = clone_transaction_state(snapshot.session.player_state)
    post = dict(leg.post_slots)
    for physical, item in leg.slots:
        if post.get(physical) != item:
            unit = player.inventory.pop(_slot(physical))
            require(unit.template_id.value == item, "wrong debit")
    for physical, item in leg.incoming:
        slot = _slot(physical)
        require(slot not in player.inventory, "occupied sequence slot")
        if fault != "factory":
            unit = replace(base._reward(item), slot=slot)
            if fault != "insert":
                player.inventory[slot] = unit
    # Stress the local abort even after draft flags and field 17 have changed.
    old, new = base._flags(leg.before), base._flags(leg.after)
    flags = (snapshot.session.world_flags - (old - new)) | (new - old)
    player.character = PlayerState({**player.character.fields, "field17": leg.after.field17})
    return replace(snapshot, session=replace(snapshot.session, player_state=player, world_flags=flags))


@dataclass(frozen=True, slots=True, eq=False)
class _Page:
    leg: _Leg
    index: int


class _Trial:
    """Each name selects a fresh, isolated slot. No external save or route inputs."""
    __slots__ = ("__name", "__dir", "__store", "__last", "__snapshot", "__page")

    def __init__(self, name):
        require(type(name) is str and name in ORDER, "unknown sequence")
        self.__name = name
        first = _legs(name)[0]
        self.__last = encode_local_runtime_save(_fixture(name, first.before, first.slots))
        self.__dir = TemporaryDirectory(prefix="quest-sequence-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__dir.name))
            require(self.store.load(SLOT) is None, "occupied sequence slot")
            self.store.save(SLOT, self.__last)
            self.reload()
        except Exception:
            self.__dir.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.__page = None
        self.__dir.cleanup()

    @property
    def store(self):
        return self.__store

    @property
    def snapshot(self):
        return self.__snapshot

    def reload(self):
        self.__page = None
        self.__snapshot = _decode(self.__name, self.store.load(SLOT))

    def clean(self):
        return encode_local_runtime_save(self.snapshot) == self.__last == self.store.load(SLOT)

    def open(self, path):
        self.__page = None
        legs = _legs(self.__name)
        if type(path) is not str or not any(s.path == path for s in legs) or not self.clean():
            return "stale"
        for leg in legs:
            if path == leg.path and self.snapshot == _fixture(self.__name, leg.before, leg.slots):
                self.__page = _Page(leg, 0)
                return self.__page
        last = legs[-1]
        if self.snapshot == _fixture(self.__name, last.after, last.post_slots):
            return "complete"
        return "held"

    def __commit(self, leg, fault):
        require(fault is None or (type(fault) is str and (fault == "prepublish"
                or (leg.incoming and fault in ("factory", "insert")))), "invalid sequence fault")
        draft = _stage(self.snapshot, leg, fault)
        slots, state = leg.post_slots, leg.after
        if fault in ("factory", "insert"):
            slots = tuple(pair for pair in slots if pair not in leg.incoming)
            state = replace(state, ids=tuple(n for _, n in slots))
        expected = _fixture(self.__name, state, slots)
        payload = encode_local_runtime_save(draft)
        restored = _decode(self.__name, payload)
        if restored != expected or payload != encode_local_runtime_save(expected) or not self.clean():
            return "rejected"
        if fault:
            return "aborted"
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial sequence write")
            return "rejected"
        self.__last, self.__snapshot = payload, restored
        return "committed"

    def respond(self, path, token, button, *, fault=None):
        page, self.__page = self.__page, None
        if (page is None or token is not page or type(path) is not str or path != page.leg.path
                or type(button) is not int or not self.clean()):
            return "stale"
        leg, i = page.leg, page.index
        before = i <= leg.commit_index
        state, slots = (leg.before, leg.slots) if before else (leg.after, leg.post_slots)
        if self.snapshot != _fixture(self.__name, state, slots):
            return "stale"
        if button == 8 and leg.headers[i] in ((12, 234), (12, 235)):
            return "cancelled"
        if button != leg.replies[i]:
            return "invalid_response"
        if i == leg.commit_index:
            result = self.__commit(leg, fault)
            if result != "committed":
                return result
        if i + 1 == len(leg.replies):
            return "committed" if i == leg.commit_index else "closed"
        self.__page = _Page(leg, i + 1)
        return self.__page


def _ready(trial, leg, *, decline=False):
    page = trial.open(leg.path)
    for i, reply in enumerate(leg.replies):
        require(isinstance(page, _Page) and page.leg is leg and page.index == i, "wrong sequence page")
        if (decline and leg.headers[i][0] == 12) or i == leg.commit_index:
            return page, reply
        page = trial.respond(leg.path, page, reply)
    raise ValueError("no commit page")


def _run(name):
    legs = _legs(name)
    counts, faults = Counter(), Counter()
    with _Trial(name) as trial:
        for leg in legs:
            path, saved = leg.path, trial.store.load(SLOT)
            page, _ = _ready(trial, leg, decline=True)
            require(trial.respond(path, page, 8) == "cancelled" and trial.clean()
                    and trial.store.load(SLOT) == saved, "unsafe sequence cancel")
            counts["cancelled"] += 1
            page, button = _ready(trial, leg)
            trial.reload()
            require(trial.respond(path, page, button) == "stale", "retained prompt")
            counts["stale_after_reload"] += 1
            for field in ("level", "field17", "bag"):
                page, button = _ready(trial, leg)
                player = trial.snapshot.session.player_state
                if field == "bag":
                    player.inventory[_slot(19)] = replace(base._reward(2479), slot=_slot(19))
                else:
                    fields = player.character.fields
                    player.character = PlayerState({**fields, field: fields[field] + 1})
                require(trial.respond(path, page, button) == "stale", "changed terms")
                trial.reload()
                require(trial.clean() and trial.store.load(SLOT) == saved, "persisted invalid state")
                counts["changed_terms"] += 1
            for fault in (("factory", "insert", "prepublish") if leg.incoming else ("prepublish",)):
                page, button = _ready(trial, leg)
                require(trial.respond(path, page, button, fault=fault) == "aborted"
                        and trial.respond(path, page, button) == "stale" and trial.clean(), "unsafe abort")
                trial.reload()
                require(trial.store.load(SLOT) == saved, "sequence abort persisted")
                faults[fault] += 1
            page, button = _ready(trial, leg)
            result = trial.respond(path, page, button)
            expected = _fixture(name, leg.after, leg.post_slots)
            require(trial.snapshot == expected and trial.clean(), "commit point")
            for reply in leg.replies[leg.commit_index + 1:]:
                result = trial.respond(path, result, reply)
                require(trial.snapshot == expected and trial.clean(), "receipt mutation")
            require(result in ("committed", "closed") and trial.respond(path, page, button) == "stale",
                    "duplicate commit")
            trial.reload()
            require(trial.snapshot == expected and trial.clean(), "sequence reload")
            counts["committed_and_reopened"] += 1
        for path in {s.path for s in legs}:
            require(trial.open(path) == "complete" and trial.clean(), "terminal replay")
    last = legs[-1]
    return dict(counts, failed_attempts=dict(faults), level=last.after.level, field17=last.after.field17,
                slots=[list(pair) for pair in last.post_slots], now=list(last.after.now), end=list(last.after.end))


def lab_report():
    return dict(schema="stoneage.quest.request.sequence-lab.r1",
                sequences={name: _run(name) for name in ORDER},
                limits=dict(script_identifiers_only=True, native_rollback_verified=False, actual_presence=False,
                            route_verified=False, player_write=False, quest_enabled=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
