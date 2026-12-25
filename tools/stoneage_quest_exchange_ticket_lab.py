"""Exercise pinned paid ticket observations in disposable PC saves.

Only an observation number can select a transaction. The four CREATE locations
are synthetic presences. All-or-nothing publication, stale prompt rejection
and the two failure injections are local checks, not native guarantees.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, decode_local_runtime_save, encode_local_runtime_save,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import Site, require
from tools.stoneage_quest_exchange_lab import _population
from tools.stoneage_quest_exchange_sites import audit_sites
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

CONTRACT = "quest-exchange-ticket-lab-r1"
PROFILE = "isolated-paid-ticket-samples"
SLOT = "ticket"
OFFICES = {f"chatroom/ticket{i}000": 2596 + i for i in range(1, 5)}
TICKETS = frozenset(range(2521, 2525)) | frozenset(range(2597, 2603))


@dataclass(frozen=True, slots=True)
class _Case:
    path: str
    site: Site
    level: int
    gold: int
    before: tuple[int, ...]
    after: tuple[int, ...]
    price: int
    item: int


def _inputs():
    # The lab admits the exact nine witnessed starts per office. In particular,
    # knowing the fee does not authorize an arbitrary wallet or combination.
    for path, item in OFFICES.items():
        for level, gold in ((11, 33), (11, 34), (11, 66), (12, 36), (12, 37)):
            yield path, level, gold, (2521,)
        for ids in ((), (2521,) * 2, (2521,) * 15, tuple(sorted(TICKETS - {item}))):
            yield path, 11, 33, ids


def _bind(rows):
    require(type(rows) is tuple and rows, "missing ticket evidence")
    sites = audit_sites()
    cases, seen = [], set()
    fields = ("level", "gold", "price", "item", "map", "x", "y")
    for row in rows:
        require(type(row) is dict and row.keys() == {*fields, "path", "before", "after"}
                and type(row["path"]) is str and row["path"] in OFFICES
                and all(type(row[f]) is int for f in fields)
                and all(type(row[f]) is tuple and all(type(v) is int for v in row[f])
                        for f in ("before", "after")), "ticket evidence shape")
        path = row["path"]
        site, = sites[path, 2]
        case = _Case(path, site, row["level"], row["gold"], row["before"],
                     row["after"], row["price"], row["item"])
        key = path, case.level, case.gold, case.before
        require((row["map"], row["x"], row["y"]) == (site.floor, site.x, site.y)
                and key not in seen and case.level in (11, 12)
                and case.gold >= case.price == 3 * case.level
                and len(case.before) <= 15 and set(case.before) <= TICKETS - {case.item}
                and case.after == (case.item,) and case.item == OFFICES[path], "ticket binding")
        cases.append(case)
        seen.add(key)
    require(seen == set(_inputs()), "ticket sample coverage")
    return tuple(cases), _population({c.site for c in cases})


@cache
def _catalogue():
    from tools.stoneage_quest_exchange_ticket import replay_candidates

    return _bind(replay_candidates())


def _unit(i, item):
    return InventoryItem(InventorySlot(i), ItemTemplateId(item), {"fixture": CONTRACT})


def _fixture(case, gold, ids):
    inventory = {InventorySlot(i): _unit(i, item) for i, item in enumerate(ids)}
    player = PersistentPlayerState(character=PlayerState({"level": case.level, "gold": gold}),
                                   inventory=inventory)
    site = case.site
    adjacent = MapPosition(site.floor, site.x + 1, site.y)
    session = LocalRuntimeSessionState(CONTRACT, PROFILE, 1, adjacent, player, frozenset({"fixture:keep"}))
    return LocalRuntimeSaveSnapshot(session, _catalogue()[1])


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=CONTRACT, expected_world_profile=PROFILE)


def _reward(item):
    # Independent of fixture construction so an incorrect factory is detectable.
    return InventoryItem(InventorySlot(0), ItemTemplateId(item), {"fixture": CONTRACT})


def _stage(snapshot, case, fault):
    """Debit a detached copy before the factory and placement boundaries."""
    player = clone_transaction_state(snapshot.session.player_state)
    fields = dict(player.character.fields)
    require(fields["level"] * 3 == case.price <= fields["gold"], "invalid ticket charge")
    fields["gold"] -= case.price
    player.character = PlayerState(fields)
    for i, item in enumerate(case.before):
        require(player.inventory.pop(InventorySlot(i)) == _unit(i, item), "wrong old ticket")
    require(not player.inventory, "unexpected carried items")
    if fault != "factory":
        reward = _reward(case.item)
        if fault != "insert":
            player.inventory[reward.slot] = reward
    return replace(snapshot, session=replace(snapshot.session, player_state=player))


@dataclass(frozen=True, eq=False, slots=True)
class _Prompt:
    phase: str
    price: int
    item: int


class _Trial:
    """A single in-memory prompt chain, backed by its own temporary slot."""
    __slots__ = ("__directory", "__store", "__case", "__initial", "__snapshot", "__pending", "__committed")

    def __init__(self, index, *, control=None):
        cases, _ = _catalogue()
        require(type(index) is int and 0 <= index < len(cases), "invalid ticket index")
        case = self.__case = cases[index]
        gold, ids = case.gold, case.before
        if control is not None:
            require(type(control) is str and control in ("own", "short")
                    and (case.level, gold, ids) == (11, 33, (2521,)), "invalid ticket control")
            if control == "own":
                ids = case.after
            else:
                gold -= 1
        self.__initial = encode_local_runtime_save(_fixture(case, gold, ids))
        self.__committed = None
        self.__directory = TemporaryDirectory(prefix="quest-ticket-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__directory.name))
            require(self.store.load(SLOT) is None, "occupied ticket slot")
            self.store.save(SLOT, self.__initial)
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
    def snapshot(self):
        return self.__snapshot

    def reload(self):
        self.__pending = None
        self.__snapshot = _decode(self.store.load(SLOT))

    def unchanged(self):
        return encode_local_runtime_save(self.snapshot) == self.__initial == self.store.load(SLOT)

    def _matches(self, key):
        # After publication only our own exact post-image can be reopened.
        expected = self.__committed or self.__initial
        return (type(key) is tuple and len(key) == 2 and type(key[0]) is str and type(key[1]) is int
                and key == self.__case.site.key
                and encode_local_runtime_save(self.snapshot) == expected == self.store.load(SLOT))

    def open(self, key):
        self.__pending = None
        if not self._matches(key):
            return "stale"
        case = self.__case
        bag = self.snapshot.session.player_state.inventory
        if any(unit.template_id.value == case.item for unit in bag.values()):
            return "already_held"
        if self.__committed is not None:
            return "stale"
        self.__pending = _Prompt("quote", case.price, case.item)
        return self.__pending

    def respond(self, key, prompt, button, *, fault=None):
        pending, self.__pending = self.__pending, None
        case = self.__case
        if (pending is None or pending is not prompt or type(button) is not int or not self._matches(key)
                or (pending.price, pending.item) != (case.price, case.item)):
            return "stale"
        if pending.phase == "quote":
            if button == 8:
                return "cancelled"
            if button != 4:
                return "invalid_response"
            self.__pending = _Prompt("confirm", case.price, case.item)
            return self.__pending
        if pending.phase != "confirm" or button != 1:
            return "invalid_response"
        if self.snapshot.session.player_state.character.fields["gold"] < case.price:
            return "insufficient"
        require(fault is None or (type(fault) is str and fault in ("factory", "insert")), "invalid fault")
        draft = _stage(self.snapshot, case, fault)
        payload = encode_local_runtime_save(draft)
        expected = _fixture(case, case.gold - case.price, () if fault else case.after)
        restored = _decode(payload)
        if not self._matches(key):
            return "stale"
        if restored != expected or payload != encode_local_runtime_save(expected):
            return "rejected"
        if fault:
            return "aborted"
        self.store.save(SLOT, payload)
        self.__committed = payload
        self.__snapshot = restored
        return "committed"


def _confirm(trial, case):
    key = case.site.key
    quote = trial.open(key)
    require(isinstance(quote, _Prompt) and (quote.phase, quote.price, quote.item)
            == ("quote", case.price, case.item), "wrong quote")
    last = trial.respond(key, quote, 4)
    require(isinstance(last, _Prompt) and last.phase == "confirm", "missing confirmation")
    return last


def _guards(trial, case):
    key = case.site.key
    other = next(c.site.key for c in _catalogue()[0] if c.path != case.path)
    require(trial.open(other) == "stale" and trial.respond(other, _confirm(trial, case), 1) == "stale",
            "cross-office prompt")
    require(trial.respond(key, trial.open(key), 8) == "cancelled" and trial.unchanged(), "unsafe cancel")
    last = _confirm(trial, case)
    trial.reload()
    require(trial.respond(key, last, 1) == "stale" and trial.unchanged(), "stale confirmation")
    for field, button in product(("level", "gold", "inventory"), (4, 1)):
        prompt = trial.open(key) if button == 4 else _confirm(trial, case)
        player = trial.snapshot.session.player_state
        if field == "inventory":
            player.inventory[InventorySlot(0)] = _unit(0, case.item)
        else:
            changed_value = {11: 12, 12: 11}[case.level] if field == "level" else case.gold - 1
            player.character = PlayerState({**player.character.fields, field: changed_value})
        changed = encode_local_runtime_save(trial.snapshot)
        require(trial.respond(key, prompt, button) == "stale"
                and encode_local_runtime_save(trial.snapshot) == changed, "changed ticket terms")
        trial.reload()
        require(trial.unchanged(), "published changed terms")


def _exercise(index, case, fault):
    key = case.site.key
    with _Trial(index) as trial:
        if fault is None:
            _guards(trial, case)
        else:
            last = _confirm(trial, case)
            require(trial.respond(key, last, 1, fault=fault) == "aborted" and trial.unchanged()
                    and trial.respond(key, last, 1) == "stale", "failed ticket published")
            trial.reload()
            require(trial.unchanged(), "ticket failure persisted")
        before = trial.snapshot
        last = _confirm(trial, case)
        require(trial.respond(key, last, 1) == "committed" and trial.respond(key, last, 1) == "stale",
                "ticket commit or duplicate")
        expected = _fixture(case, case.gold - case.price, case.after)
        require(trial.snapshot == expected and before == _fixture(case, case.gold, case.before),
                "unexpected ticket state")
        trial.reload()
        require(trial.snapshot == expected and trial.respond(key, last, 1) == "stale"
                and trial.open(key) == "already_held" and trial.respond(key, last, 1) == "stale"
                and trial.store.load(SLOT) == encode_local_runtime_save(expected),
                "ticket reopen or duplicate")


def lab_report():
    cases, _ = _catalogue()
    controls = Counter()
    for i, case in enumerate(cases):
        for fault in (None, "factory", "insert"):
            _exercise(i, case, fault)
        if (case.level, case.gold, case.before) == (11, 33, (2521,)):
            for mode, status in (("own", "already_held"), ("short", "insufficient")):
                with _Trial(i, control=mode) as trial:
                    key = case.site.key
                    for _ in range(2):
                        result = (trial.open(key) if mode == "own"
                                  else trial.respond(key, _confirm(trial, case), 1))
                        require(result == status and trial.unchanged(), "invalid ticket control")
                        trial.reload()
                    controls[status] += 1
    n = len(cases)
    return dict(schema="stoneage.quest.exchange.ticket-lab.r1", samples=n,
                by_path=dict(Counter(c.path for c in cases)), cancelled=n, stale_after_reload=n,
                cross_office=n, changed_terms=6 * n, controls=dict(controls),
                rolled_back=dict(factory=n, insert=n), retried_successfully=2 * n,
                committed_and_reopened=3 * n, funded_twice=sum(c.gold >= 2 * c.price for c in cases),
                limits=dict(player_write=False, native_rollback_verified=False, promoted_sections=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
