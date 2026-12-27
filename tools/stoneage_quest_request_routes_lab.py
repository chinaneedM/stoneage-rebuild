"""Disposable save checks for two finite, independently seeded observations.

The fixtures supply item 2414 or completion 4. Adjacency and presence are
synthetic. Field 17 is an opaque integer. Discarding a failed draft is local
policy, including where a failed grant was observed to advance a completion.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_interlock as interlock
from tools import stoneage_quest_request_lab as base
from tools import stoneage_quest_request_transfer as transfer
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, decode_local_runtime_save, encode_local_runtime_save,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import NPC, Site, bindings, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_lab import _population
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_singleplayer_domain import InventorySlot, PersistentPlayerState, PlayerState

SLOT = "isolated-request"
STATES = {"transfer": transfer.STATES, "interlock": (*interlock.STARTS, interlock.DONE)}
ASK, GIVE = (base.REQUEST, base.RECEIPT), (base.ACCEPT, base.CONFIRM)
# Path, event, section and two pages. The middle transfer
# collects an intermediate item without completing event 7.
PLAN = {
    "transfer": tuple((transfer.PATHS[n], event, ordinal, pages) for n, event, ordinal, pages in (
        (1, 7, 1, ASK), (3, 7, 0, GIVE), (2, 7, 0, GIVE), (2, 8, 1, ASK), (1, 8, 0, GIVE))),
    "interlock": ((interlock.FIRST, 41, 3, ASK), (interlock.SECOND, 42, 1, ASK),
                  (interlock.THIRD, 41, 3, GIVE), (interlock.FIRST, 42, 0, GIVE)),
}


@dataclass(frozen=True, slots=True)
class _Leg:
    route: str
    site: Site
    event: int
    ordinal: int
    before: Start
    after: Start
    pages: tuple
    commit_index: int
    retained: int

    @property
    def grants(self):
        return self.after.ids[self.retained:]


def _identical(actual, expected):
    # bool and integer equality must not collapse a site index, button or flag.
    if type(actual) is not type(expected):
        return False
    if type(expected) is tuple:
        return len(actual) == len(expected) and all(_identical(x, y) for x, y in zip(actual, expected))
    return actual == expected


def _bind(route, rows):
    require(type(route) is str and route in PLAN and type(rows) is tuple
            and len(rows) == len(PLAN[route]), "route extent")
    sites, _, _ = bindings(frozen_catalogue(), read(NPC))
    states = STATES[route]
    legs = []
    for i, (path, event, ordinal, pages) in enumerate(PLAN[route]):
        site, = sites[path]
        pre, post = states[i:i + 2]
        point = (site.floor, site.x, site.y)
        commit = int(pages == GIVE)
        expected = dict(path=path, key=site.key, site=point, event=event, ordinal=ordinal,
                        before=pre.ids, after=post.ids, now=pre.now, end=pre.end,
                        post_now=post.now, post_end=post.end, field17=pre.field17,
                        post_field17=post.field17, headers=tuple(p[1:] for p in pages),
                        replies=(4, 1), commit_index=commit)
        row = rows[i]
        require(type(row) is dict and row.keys() == expected.keys()
                and all(_identical(row[k], v) for k, v in expected.items()), "route evidence mismatch")
        retained = (1, 2, 1, 1, 1)[i] if route == "transfer" else 0
        require(pre.ids[:retained] == post.ids[:retained] and retained <= len(pre.ids)
                and len(post.ids) - retained in (0, 1), "unreviewed item delta")
        legs.append(_Leg(route, site, event, ordinal, pre, post, pages, commit, retained))
    return tuple(legs)


@cache
def _legs(route):
    from tools.stoneage_quest_request_routes import replay_steps
    return _bind(route, replay_steps(route))


@cache
def _actors(route):
    return _population({leg.site for leg in _legs(route)})


def _lookup(route, key):
    return next((s.site for s in _legs(route) if _identical(key, s.site.key)), None)


def _fixture(route, state, site):
    inventory = {InventorySlot(i): replace(base._reward(n), slot=InventorySlot(i))
                 for i, n in enumerate(state.ids)}
    player = PersistentPlayerState(PlayerState({"level": state.level, "gold": 99, "field17": state.field17}),
                                   inventory)
    session = LocalRuntimeSessionState(base.CONTRACT, "isolated-request-" + route, 1,
                                       base._adjacent(site), player, base._flags(state))
    return LocalRuntimeSaveSnapshot(session, _actors(route))


def _decode(route, payload):
    return decode_local_runtime_save(payload, expected_contract_id=base.CONTRACT,
                                     expected_world_profile="isolated-request-" + route)


def _stage(snapshot, leg, fault):
    """Debit and issue on a detached copy, keeping unrelated inventory slots intact."""
    require(snapshot == _fixture(leg.route, leg.before, leg.site) and base._present(snapshot, leg.site),
            "route state or actor")
    player = clone_transaction_state(snapshot.session.player_state)
    for i in range(leg.retained, len(leg.before.ids)):
        debit = player.inventory.pop(InventorySlot(i))
        require(debit.template_id.value == leg.before.ids[i], "route debit")
    if leg.grants and fault != "factory":
        slot = InventorySlot(leg.retained)
        require(slot.value < 15 and slot not in player.inventory, "no route slot")
        unit = replace(base._reward(leg.grants[0]), slot=slot)
        if fault != "insert":
            player.inventory[slot] = unit
    # Only failed item-bearing REQUESTs retained their old activation state.
    target = leg.before if fault in ("factory", "insert") and leg.pages == ASK else leg.after
    player.character = PlayerState({**player.character.fields, "field17": target.field17})
    return replace(snapshot, session=replace(snapshot.session, player_state=player, world_flags=base._flags(target)))


@dataclass(frozen=True, slots=True, eq=False)
class _Page:
    leg: _Leg
    index: int

    @property
    def header(self):
        return self.leg.pages[self.index]


def _controls(route):
    for leg in _legs(route):
        s = leg.before
        if route == "transfer":
            yield "missing_2414", replace(s, ids=s.ids[1:]), leg.site
        else:
            yield "missing_end4", replace(s, end=s.end[1:]), leg.site
        for flag in s.now:
            yield "missing_active", replace(s, now=tuple(n for n in s.now if n != flag)), leg.site
        if s.ids:
            yield "extra_unit", replace(s, ids=s.ids + s.ids[-1:]), leg.site
        yield "field17_drift", replace(s, field17=s.field17 + 1), leg.site
        if leg.grants and leg.retained == len(s.ids):
            yield "full", replace(s, ids=s.ids + (2479,) * (15 - len(s.ids))), leg.site
    if route == "interlock":
        yield "priority_12", replace(interlock.STARTS[2], now=(9, 10, 11, 41, 42)), _legs(route)[2].site
        yield "missing_2736", interlock.LOST, _legs(route)[3].site


class _Trial:
    """One temporary slot, no imported actor, inventory, save path or arbitrary flags."""
    __slots__ = ("__route", "__dir", "__store", "__last", "__snapshot", "__page")

    def __init__(self, route, *, control=None):
        require(type(route) is str and route in PLAN, "unknown route")
        self.__route = route
        first = _legs(route)[0]
        state, site = first.before, first.site
        if control is not None:
            choices = tuple(_controls(route))
            require(type(control) is int and 0 <= control < len(choices), "unknown route control")
            _, state, site = choices[control]
        self.__last = encode_local_runtime_save(_fixture(route, state, site))
        self.__dir = TemporaryDirectory(prefix="quest-routes-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__dir.name))
            require(self.store.load(SLOT) is None, "occupied temporary slot")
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

    def clean(self):
        return encode_local_runtime_save(self.snapshot) == self.__last == self.store.load(SLOT)

    def reload(self):
        self.__page = None
        payload = self.store.load(SLOT)
        require(payload == self.__last, "foreign route save")
        self.__snapshot = _decode(self.__route, payload)

    def __publish(self, draft, expected):
        payload = encode_local_runtime_save(draft)
        restored = _decode(self.__route, payload)
        if restored != expected or payload != encode_local_runtime_save(expected) or not self.clean():
            return False
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial route write")
            return False
        self.__last, self.__snapshot = payload, restored
        return True

    def approach(self, key):
        self.__page = None
        site = _lookup(self.__route, key)
        if not site or not self.clean():
            return False
        if base._present(self.snapshot, site):
            return True
        moved = replace(self.snapshot, session=replace(self.snapshot.session, player_position=base._adjacent(site)))
        return base._present(moved, site) and self.__publish(moved, moved)

    def open(self, key):
        self.__page = None
        site = _lookup(self.__route, key)
        if not site or not self.clean() or not base._present(self.snapshot, site):
            return "stale"
        for leg in _legs(self.__route):
            if leg.site == site and self.snapshot == _fixture(self.__route, leg.before, site):
                self.__page = _Page(leg, 0)
                return self.__page
        return "complete" if self.snapshot == _fixture(self.__route, STATES[self.__route][-1], site) else "held"

    def respond(self, key, token, button, *, fault=None):
        page, self.__page = self.__page, None
        if (page is None or page is not token or type(button) is not int
                or _lookup(self.__route, key) != page.leg.site or not self.clean()):
            return "stale"
        leg, i = page.leg, page.index
        state = leg.before if i <= leg.commit_index else leg.after
        if self.snapshot != _fixture(self.__route, state, leg.site) or not base._present(self.snapshot, leg.site):
            return "stale"
        if button == 8 and i == 0:
            return "cancelled"
        if button != (4, 1)[i]:
            return "invalid_response"
        require(fault is None or (i == leg.commit_index and type(fault) is str and
                (fault == "prepublish" or (leg.grants and fault in ("factory", "insert")))), "route fault")
        if i == leg.commit_index:
            draft = _stage(self.snapshot, leg, fault)
            if fault:
                target = leg.after
                if fault != "prepublish":
                    target = leg.before if leg.pages == ASK else replace(leg.after, ids=leg.after.ids[:-1])
                require(draft == _fixture(self.__route, target, leg.site), "unexpected failed draft")
                return "aborted" if self.clean() else "stale"
            if not self.__publish(draft, _fixture(self.__route, leg.after, leg.site)):
                return "rejected"
        if i == 1:
            return "closed" if leg.pages == ASK else "committed"
        self.__page = _Page(leg, 1)
        return self.__page


def _ready(trial, leg):
    key = leg.site.key
    page = trial.open(key)
    for i in range(leg.commit_index + 1):
        require(isinstance(page, _Page) and page.leg is leg and page.index == i and page.header == leg.pages[i]
                and trial.snapshot == _fixture(leg.route, leg.before, leg.site) and trial.clean(),
                "route offer or confirmation drift")
        if i < leg.commit_index:
            page = trial.respond(key, page, 4)
    return page, (4, 1)[leg.commit_index]


def _run(route):
    legs = _legs(route)
    other = _legs("transfer" if route == "interlock" else "interlock")[0].site.key
    results, rollbacks = Counter(), Counter()
    with _Trial(route) as trial:
        for leg in legs:
            key = leg.site.key
            require(trial.approach(key), "route fixture location")
            saved = trial.store.load(SLOT)
            offer = trial.open(key)
            require(trial.respond(key, offer, 8) == "cancelled" and trial.respond(key, offer, 4) == "stale"
                    and trial.clean(), "unsafe route refusal")
            results["cancelled"] += 1
            page, button = _ready(trial, leg)
            require(trial.respond(other, page, button) == "stale" and not trial.approach(other)
                    and trial.open(other) == "stale", "foreign route accepted")
            results["cross_route_rejected"] += 1
            page, button = _ready(trial, leg)
            trial.reload()
            require(trial.respond(key, page, button) == "stale", "pending page survived reload")
            results["stale_after_reload"] += 1
            page, button = _ready(trial, leg)
            bag = trial.snapshot.session.player_state.inventory
            if bag:
                bag.pop(InventorySlot(len(bag) - 1))
            else:
                bag[InventorySlot(0)] = base._reward(2479)
            require(trial.respond(key, page, button) == "stale", "changed inventory accepted")
            trial.reload()
            require(trial.store.load(SLOT) == saved and trial.clean(), "premature route write")
            results["changed_bag"] += 1
            faults = ("factory", "insert", "prepublish") if leg.grants else ("prepublish",)
            for fault in faults:
                page, button = _ready(trial, leg)
                require(trial.respond(key, page, button, fault=fault) == "aborted"
                        and trial.respond(key, page, button) == "stale" and trial.clean()
                        and trial.store.load(SLOT) == saved, "route rollback escaped")
                trial.reload()
                rollbacks[fault] += 1
            page, button = _ready(trial, leg)
            result = trial.respond(key, page, button)
            expected = _fixture(route, leg.after, leg.site)
            require(trial.snapshot == expected and trial.clean(), "route commit timing")
            if leg.pages == ASK:
                require(isinstance(result, _Page) and result.header == base.RECEIPT
                        and trial.respond(key, result, 1) == "closed", "missing route receipt")
            else:
                require(result == "committed", "missing route commit")
            require(trial.respond(key, page, button) == "stale" and trial.clean(), "repeated route commit")
            results["duplicates_rejected"] += 1
            trial.reload()
            require(trial.snapshot == expected and trial.clean(), "route save mismatch")
            results["committed_and_reopened"] += 1
        for site in dict.fromkeys(leg.site for leg in legs):
            require(trial.approach(site.key) and trial.open(site.key) == "complete"
                    and trial.snapshot == _fixture(route, legs[-1].after, site) and trial.clean(), "repeated reward")
            results["terminal_locations"] += 1
    controls = Counter()
    for i, (name, state, site) in enumerate(_controls(route)):
        with _Trial(route, control=i) as trial:
            for _ in range(2):
                require(trial.open(site.key) == "held" and trial.snapshot == _fixture(route, state, site)
                        and trial.clean(), "route control admitted")
                trial.reload()
            controls[name] += 1
    done = legs[-1].after
    return dict(results, held_controls=dict(controls), rollback_retried=dict(rollbacks),
                field17=[legs[0].before.field17] + [leg.after.field17 for leg in legs],
                terminal=dict(items=list(done.ids), now=list(done.now), end=list(done.end), field17=done.field17))


def lab_report():
    return dict(schema="stoneage.quest.request.routes-lab.r1",
                external_inputs=dict(transfer=dict(items=[2414]), interlock=dict(end=[4])),
                transfer=_run("transfer"), interlock=_run("interlock"),
                limits=dict(item_2414_acquisition=False, event_4_completion=False, field17_meaning=False,
                            native_rollback_verified=False, live_route=False, native_presence=False,
                            player_write=False, quest_enabled=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
