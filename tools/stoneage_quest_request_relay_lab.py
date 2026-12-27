"""Exercise only the measured 32/33/34 relay, seeded with completed event 4.

One local flag set follows the player between the two alternative CREATE
references. Changing the adjacent test tile does not establish a route.
Requiring an active event at delivery is an additional local guard.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_lab as base
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, decode_local_runtime_save, encode_local_runtime_save,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import NPC, bindings, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_lab import _population
from tools.stoneage_quest_request_sites import site_report
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, PersistentPlayerState, PlayerState,
)

PROFILE = "isolated-request-relay-32-34"
SLOT = "relay"
REQUESTER, RECEIVER = ("seimu/event/event01_" + i for i in ("1", "2"))
AWARDS = (2606, 2605, 2604)
# Each page pairs its observed window with the forward button. REQUEST
# commits on page 1, before BOTH 238 pages. ACCEPT commits only on page 2.
ASK = (((0, 32, 234), 32), (base.REQUEST, 4), ((0, 32, 238), 32), ((0, 1, 238), 1))
GIVE = (((0, 32, 235), 32), (base.ACCEPT, 4), (base.CONFIRM, 1))


@dataclass(frozen=True, slots=True)
class _Leg:
    event: int
    ordinal: int
    sites: tuple
    before: base._State
    after: base._State
    pages: tuple
    commit_page: int


def _bind(rows, report):
    require(type(rows) is tuple and len(rows) == 6, "incomplete relay")
    by_path, _, _ = bindings(frozen_catalogue(), read(NPC))
    desks = {p: tuple(sorted(by_path[p], key=lambda s: s.key)) for p in (REQUESTER, RECEIVER)}
    for path, places in ((REQUESTER, [(2, 6000, 73, 54)]), (RECEIVER, [(0, 41, 34, 25), (1, 42, 34, 25)])):
        require([(s.key[1], s.floor, s.x, s.y) for s in desks[path]] == places, "relay positions")
        for s in desks[path]:
            ref, = [r for r in report["sites"] if tuple(r["key"]) == s.key]
            require(ref["path"] == path and type(ref["key"][1]) is int
                    and ref["qualification"] == "fixed_reference" and not ref["same_cell"]
                    and (ref["floor"], ref["x"], ref["y"], ref["block_sha256"], ref["create_sha256"])
                    == (s.floor, s.x, s.y, s.block_sha, s.file_sha), "relay CREATE")
    legs = []
    for i, number in enumerate((32, 33, 34)):
        pair, = [r for r in report["pairs"] if r["number"] == number]
        require(pair["qualification"] == "multiple_fixed", "relay multiplicity")
        done = (4, *range(32, number))
        start = base._State(AWARDS[:i], (), done)
        active = base._State(start.ids + (2603,), (number,), done)
        completed = base._State(AWARDS[:i+1], (), done + (number,))
        for j, (role, path, before, after, pages) in enumerate((
                ("request", REQUESTER, start, active, ASK), ("accept", RECEIVER, active, completed, GIVE))):
            ref, row = pair[role], rows[2 * i + j]
            require(ref["path"] == path and ref["ordinal"] == 2 + j - i
                    and sorted(map(tuple, ref["keys"])) == [s.key for s in desks[path]], "relay endpoint")
            expected = dict(path=path, event=number, ordinal=ref["ordinal"],
                            before=before.ids, after=after.ids, now=before.now, end=before.end,
                            post_now=after.now, post_end=after.end)
            require(type(row) is dict and row == expected
                    and all(type(row[k]) is type(v) for k, v in expected.items())
                    and all(type(n) is int for v in row.values() if type(v) is tuple for n in v),
                    "relay state drift")
            legs.append(_Leg(number, ref["ordinal"], desks[path], before, after, pages, 1 + j))
    return tuple(legs)


@cache
def _legs():
    from tools.stoneage_quest_request_relay import replay_steps

    return _bind(replay_steps(), site_report())


@cache
def _actors():
    return _population({s for leg in _legs() for s in leg.sites})


def _fixture(state, site):
    bag = {InventorySlot(i): InventoryItem(InventorySlot(i), ItemTemplateId(n), {"fixture": base.CONTRACT})
           for i, n in enumerate(state.ids)}
    player = PersistentPlayerState(character=PlayerState({"level": 1, "gold": 99}), inventory=bag)
    session = LocalRuntimeSessionState(base.CONTRACT, PROFILE, 1, base._adjacent(site), player, base._flags(state))
    return LocalRuntimeSaveSnapshot(session, _actors())


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=base.CONTRACT, expected_world_profile=PROFILE)


def _desk(key):
    if type(key) is tuple and len(key) == 2 and type(key[0]) is str and type(key[1]) is int:
        return next((s for leg in _legs() for s in leg.sites if key == s.key), None)


def _stage(snapshot, leg, fault):
    player = clone_transaction_state(snapshot.session.player_state)
    if leg.pages == GIVE:
        require(leg.before.now == (leg.event,) and snapshot.session.world_flags == base._flags(leg.before),
                "inactive relay")
        item = player.inventory.pop(InventorySlot(len(leg.before.ids) - 1))
        require(item.template_id.value == 2603, "wrong relay item")
    # Earlier rewards stay in their original slots, even when changing desks.
    slot = InventorySlot(len(player.inventory))
    require(slot not in player.inventory and slot.value < 15, "no verified relay slot")
    if fault != "factory":
        unit = replace(base._reward(leg.after.ids[-1]), slot=slot)
        if fault != "insert":
            player.inventory[slot] = unit
    # The observed failed REQUEST has no new active flag. A failed ACCEPT
    # still consumes 2603 and marks completion, but only on this detached copy.
    flags = leg.before if fault and leg.pages == ASK else leg.after
    return replace(snapshot, session=replace(snapshot.session, player_state=player, world_flags=base._flags(flags)))


@dataclass(frozen=True, slots=True, eq=False)
class _Page:
    leg: _Leg
    key: tuple
    index: int

    @property
    def header(self):
        return self.leg.pages[self.index][0]


def _controls():
    # Equal inventory without the active flag must not authorize either desk.
    yield "missing_4", base._State((), (), ()), _legs()[0].sites[0]
    for site in _legs()[1].sites:
        yield "unearned", base._State((2603,), (), ()), site
    for leg in _legs():
        if leg.pages == GIVE:
            for site in leg.sites:
                yield "missing_current", replace(leg.before, now=()), site
                yield "duplicate_item", replace(leg.before, ids=leg.before.ids + (2603,)), site
        else:
            yield "full", replace(leg.before, ids=(2479,) * 15), leg.sites[0]


class _Trial:
    """Single-use page identities, a shared event ledger and a temporary slot."""
    __slots__ = ("__directory", "__store", "__last", "__snapshot", "__page")

    def __init__(self, *, control=None):
        first = _legs()[0]
        state, site = first.before, first.sites[0]
        if control is not None:
            cases = tuple(_controls())
            require(type(control) is int and 0 <= control < len(cases), "invalid relay control")
            _, state, site = cases[control]
        self.__directory = TemporaryDirectory(prefix="quest-relay-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__directory.name))
            self.__last = encode_local_runtime_save(_fixture(state, site))
            require(self.store.load(SLOT) is None, "occupied relay slot")
            self.store.save(SLOT, self.__last)
            self.reload()
        except Exception:
            self.__directory.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.__page = None
        self.__directory.cleanup()

    @property
    def store(self):
        return self.__store

    @property
    def snapshot(self):
        return self.__snapshot

    def reload(self):
        self.__page = None
        self.__snapshot = _decode(self.store.load(SLOT))

    def clean(self):
        return encode_local_runtime_save(self.snapshot) == self.__last == self.store.load(SLOT)

    def __write(self, draft, expected):
        payload = encode_local_runtime_save(draft)
        restored = _decode(payload)
        if restored != expected or payload != encode_local_runtime_save(expected) or not self.clean():
            return False
        save_verified(self.store, SLOT, payload)
        self.__last, self.__snapshot = payload, restored
        return True

    def approach(self, key):
        self.__page = None
        site = _desk(key)
        if site is None or not self.clean():
            return False
        if base._present(self.snapshot, site):
            return True
        session = replace(self.snapshot.session, player_position=base._adjacent(site))
        moved = replace(self.snapshot, session=session)
        return base._present(moved, site) and self.__write(moved, moved)

    def open(self, key):
        self.__page = None
        site = _desk(key)
        if site is None or not self.clean() or not base._present(self.snapshot, site):
            return "stale"
        for leg in _legs():
            if site in leg.sites and self.snapshot == _fixture(leg.before, site):
                self.__page = _Page(leg, key, 0)
                return self.__page
        return "complete" if self.snapshot == _fixture(_legs()[-1].after, site) else "held"

    def respond(self, key, token, button, *, fault=None):
        page, self.__page = self.__page, None
        site = _desk(key)
        if (page is None or token is not page or type(button) is not int or key != page.key
                or site is None or not self.clean() or not base._present(self.snapshot, site)):
            return "stale"
        leg, i = page.leg, page.index
        if self.snapshot != _fixture(leg.before if i <= leg.commit_page else leg.after, site):
            return "stale"
        if i == 1 and button == 8:
            return "cancelled"
        if button != leg.pages[i][1]:
            return "invalid_response"
        if i == leg.commit_page:
            require(fault is None or (type(fault) is str and fault in ("factory", "insert")), "relay fault")
            draft = _stage(self.snapshot, leg, fault)
            if fault:
                expected = leg.before if leg.pages == ASK else replace(leg.after, ids=leg.after.ids[:-1])
                require(draft == _fixture(expected, site), "failed relay draft")
                return "aborted" if self.clean() else "stale"
            if not self.__write(draft, _fixture(leg.after, site)):
                return "rejected"
        if i + 1 == len(leg.pages):
            return "closed" if leg.pages == ASK else "committed"
        self.__page = _Page(leg, key, i + 1)
        return self.__page


def _before_commit(trial, leg, site):
    page = trial.open(site.key)
    for i in range(leg.commit_page + 1):
        require(isinstance(page, _Page) and page.leg is leg and page.index == i
                and page.header == leg.pages[i][0] and trial.snapshot == _fixture(leg.before, site)
                and trial.clean(), "wrong relay page or premature effect")
        if i != leg.commit_page:
            page = trial.respond(site.key, page, leg.pages[i][1])
    return page, leg.pages[leg.commit_page][1]


def _run(choices, fault=None):
    for_leg = iter(choices)
    with _Trial() as trial:
        for leg in _legs():
            delivery = leg.pages == GIVE
            index = next(for_leg) if delivery else 0
            site = leg.sites[index]
            key = site.key
            require(trial.approach(key), "unavailable relay fixture")
            if fault:
                page, button = _before_commit(trial, leg, site)
                require(trial.respond(key, page, button, fault=fault) == "aborted"
                        and trial.respond(key, page, button) == "stale" and trial.clean(), "unsafe relay failure")
                trial.reload()
            else:
                menu = trial.respond(key, trial.open(key), 32)
                require(trial.respond(key, menu, 8) == "cancelled" and trial.clean(), "unsafe relay cancel")
                page, button = _before_commit(trial, leg, site)
                trial.reload()
                require(trial.respond(key, page, button) == "stale", "relay page survived reload")
                page, button = _before_commit(trial, leg, site)
                ids = leg.before.ids[:-1] if delivery else (2479,) * 15
                changed = _fixture(replace(leg.before, ids=ids), site)
                trial.snapshot.session.player_state.inventory = changed.session.player_state.inventory
                require(trial.respond(key, page, button) == "stale", "changed relay bag")
                trial.reload()
                require(trial.clean(), "published changed bag")
                if delivery:
                    other = leg.sites[1 - index].key
                    page, button = _before_commit(trial, leg, site)
                    require(trial.approach(other) and trial.respond(other, page, button) == "stale"
                            and trial.approach(key), "relay page switched desks")
            page, button = _before_commit(trial, leg, site)
            result = trial.respond(key, page, button)
            expected = _fixture(leg.after, site)
            require(trial.snapshot == expected and trial.clean(), "wrong relay commit point")
            if not delivery:
                for header, forward in ASK[2:]:
                    require(isinstance(result, _Page) and result.header == header, "wrong receipt")
                    result = trial.respond(key, result, forward)
                    require(trial.snapshot == expected and trial.clean(), "receipt effect")
            require(result == ("committed" if delivery else "closed")
                    and trial.respond(key, page, button) == "stale", "duplicate relay effect")
            trial.reload()
            require(trial.snapshot == expected and trial.clean(), "relay reload")
            revisit = leg.sites[1 - index].key if delivery else key
            status = "complete" if leg is _legs()[-1] else "held"
            require(trial.approach(revisit) and trial.open(revisit) == status, "replay across locations")


def lab_report():
    controls = Counter()
    for i, (label, state, site) in enumerate(_controls()):
        with _Trial(control=i) as trial:
            for _ in range(2):
                require(trial.snapshot == _fixture(state, site) and trial.open(site.key) == "held"
                        and trial.clean(), "unexpected relay control admission")
                trial.reload()
            controls[label] += 1
    routes = tuple(product(range(2), repeat=3))
    for choices in routes:
        _run(choices)
    _run((0, 1, 0), "factory")
    _run((1, 0, 1), "insert")
    n = len(routes)
    return dict(schema="stoneage.quest.request.relay-lab.r1", locations=3, observations=6,
                site_combinations=n, completed_trials=n + 2, held_controls=dict(controls),
                cancelled=6 * n, stale_after_reload=6 * n, changed_bag=6 * n, switched_desk_rejected=3 * n,
                committed_and_reopened=6 * (n + 2), rollback_retried=dict(factory=6, insert=6),
                terminal=dict(now=[], end=[4, 32, 33, 34], items=list(AWARDS)),
                limits=dict(event4_seed_only=True, route_verified=False, native_rollback_verified=False,
                            player_write=False, quest_enabled=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
