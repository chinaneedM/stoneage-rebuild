"""Disposable transaction checks for pinned grant failures and debit conflicts.

This tests a local all-or-nothing policy. The observed callbacks themselves
can leave debits or a partial result. No script, NPC, position or award is
enabled by these checks. Only a separate synthetic control may be committed.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_exchange_handoff as handoff
from tools import stoneage_quest_exchange_remaining as remaining
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, build_local_runtime_occupancy_delta,
    decode_local_runtime_save, encode_local_runtime_save,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_debit_sources import source_report
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

CONTRACT = "quest-exchange-failure-guard-r1"
PROFILE = "disposable-grant-failures"
SLOT = "guard"


@dataclass(frozen=True, slots=True)
class _DebitPlan:
    cleared: tuple[int, ...]
    post: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class _Case:
    source: str
    path: str
    tag: str
    ids: tuple[int, ...]
    cleared: tuple[int, ...]
    requested: tuple[int, ...]
    inserted: tuple[int, ...]
    post: tuple[tuple[int, int], ...]
    failure: str | None
    # Older inventory-only observations use a constant test wallet.
    level: int = 1
    gold: int = 99
    charge: int = 0
    post_gold: int = 99
    ordinal: int | None = None
    plan: _DebitPlan | None = None


def _failures():
    data = remaining.load_report()
    remaining.verify(data)
    for window in data["windows"]:
        path = window["path"]
        for inp, raw in zip(remaining.vectors(path), window["rows"], strict=True):
            row = remaining._fields(raw)
            if row["grant"] != 0:
                continue
            require(row["outer"] == row["check"] == 1 and row["tag"] == inp.tag
                    and inp.changed is None and not inp.late_word, "unsupported remaining input")
            fee = row["prices"][0] if row["writes"] else 0
            yield _Case("remaining", path, inp.tag, inp.ids, tuple(row["cleared"]),
                        tuple(row["requested"]), tuple(row["inserted"]), tuple(map(tuple, row["post"])),
                        inp.failure or "capacity", inp.level, inp.gold, fee, row["gold"])

    # The pinned original vectors exclude the altered delimiter and handoff
    # controls. Count each observed input once, independent of CREATE count.
    data = handoff.load_report()
    require(data["columns"] == handoff.COLUMNS, "handoff columns")
    for case, window in zip(handoff.cases(), data["windows"], strict=True):
        require((case.path, case.ordinal) == (window["path"], window["ordinal"]), "handoff binding")
        vectors = {tag: rest for tag, *rest in handoff.vectors(case) if tag != "control"}
        for raw in window["original"]:
            row = handoff._fields(raw)
            if row["grant"] != 0:
                continue
            ids, change, failure = vectors[row["tag"]]
            require(row["outer"] == 1 and change is None, "unsupported handoff input")
            yield _Case("handoff", case.path, row["tag"], ids, tuple(row["cleared"]),
                        tuple(row["requested"]), tuple(row["inserted"]), tuple(map(tuple, row["post"])),
                        failure or "capacity")

    # The oldest receipt pins slot effects, without a separate post-image.
    # Reconstruct only the successful prefix, never the failed final request.
    for n, ((path, ids), row) in enumerate(load_outcomes().items()):
        if row.grant != 0:
            continue
        require(row.kind == "accepted" and row.outer == 1 and not row.cleared, "unexpected window")
        post = tuple(enumerate(ids, 5)) + tuple(zip(row.inserted, row.requested[:-1], strict=True))
        yield _Case("windows", path, str(n), ids, (), row.requested, row.inserted, post, "capacity",
                    ordinal=row.ordinal)


def _debit_plan(row):
    """Independent test expectation from explicit quantities and ordered rewards.

    Preserve condition-only units in place. First-free placement is a fixture
    convention. Neither the observed insertion list nor its prefix sets this plan.
    """
    bag = dict(enumerate(row["ids"], 5))
    cleared = []
    for item, quantity in row["DelItem"]:
        slots = [n for n, unit in bag.items() if unit == item]
        require(type(quantity) is int and 0 < quantity <= len(slots), "invalid explicit quantity")
        for slot in slots[:quantity]:
            del bag[slot]
            cleared.append(slot)
    require(cleared and sorted(set(bag.values())) == row["condition_only"], "condition-only mismatch")
    for item, count in row["GetItem"]:
        for _ in range(1 if count is None else count):
            require(len(bag) < 15, "configured award exceeds test capacity")
            bag[min(set(range(5, 20)) - bag.keys())] = item
    return _DebitPlan(tuple(cleared), tuple(sorted(bag.items())))


def _bind_debits(failed):
    cases = list(failed)
    for row in source_report()["sections"]:
        plan = _debit_plan(row)
        path, ordinal, ids = row["path"], row["ordinal"], tuple(row["ids"])
        requested, inserted = tuple(row["requested"]), tuple(row["inserted"])
        require(row["outer"] == 1 and not row["cleared"], "unexpected debit evidence")
        if row["grant"] == 0:
            # Three Q08 partial rows already have a capacity-failure trial.
            i, = [n for n, c in enumerate(failed) if c.source == "windows"
                  and (c.path, c.ordinal, c.ids) == (path, ordinal, ids)]
            case = cases[i]
            require(case.plan is None and case.inserted and case.requested == requested
                    and case.inserted == inserted and not case.cleared, "partial overlap drift")
            cases[i] = replace(case, plan=plan)
        else:
            require(row["grant"] == 1 and inserted, "missing complete award")
            post = tuple(enumerate(ids, 5)) + tuple(zip(inserted, requested, strict=True))
            cases.append(_Case("debit", path, str(ordinal), ids, (), requested, inserted, post,
                               None, ordinal=ordinal, plan=plan))
    conflicts = [c for c in cases if c.plan is not None]
    require(len(conflicts) == len({(c.path, c.ordinal) for c in conflicts}) == 21
            and len(cases) == len(failed) + 18, "debit conflict scope drift")
    return tuple(cases)


def _controls():
    # All five plans share one independent authorized post-image. Four
    # complete the grant after making an incorrect debit on the draft.
    base = _Case("synthetic", "fixture", "success", (900001, 900002, 900003), (5,), (900004,),
                 (5,), ((5, 900004), (6, 900002), (7, 900003)), None, charge=7, post_gold=92)
    return (replace(base, tag="missing", cleared=()), replace(base, tag="extra", cleared=(5, 6)),
            replace(base, tag="wrong_slot", cleared=(6,)), replace(base, tag="overcharge", charge=8),
            base)


@cache
def _cases():
    rows = tuple(_failures())
    require(Counter(r.source for r in rows) == {"remaining": 47, "windows": 40, "handoff": 15}
            and len({(r.source, r.path, r.tag) for r in rows}) == len(rows)
            and all(r.failure in {"factory", "insert", "capacity"}
                    and len(r.requested) == len(r.inserted) + 1 for r in rows), "failure scope drift")
    return _bind_debits(rows) + _controls()


def _reward(slot, item):
    return InventoryItem(slot, ItemTemplateId(item), {"fixture": CONTRACT})


def _snapshot(level, gold, carried):
    inventory = {}
    for physical, item in carried:
        slot = InventorySlot(physical - 5)
        require(0 <= slot.value < 15 and slot not in inventory, "bad fixture slot")
        inventory[slot] = InventoryItem(slot, ItemTemplateId(item), {"fixture": CONTRACT})
    player = PersistentPlayerState(character=PlayerState({"level": level, "gold": gold}), inventory=inventory)
    session = LocalRuntimeSessionState(CONTRACT, PROFILE, 1, MapPosition(1, 1, 1), player,
                                       frozenset({"fixture:keep"}))
    occupancy = build_local_runtime_occupancy_delta(registry=RuntimeDynamicOccupancyRegistry(),
                                                     initial_occupancy=None)
    return LocalRuntimeSaveSnapshot(session, occupancy)


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=CONTRACT, expected_world_profile=PROFILE)


def _stage(snapshot, case):
    """Apply the debit, then actually try each request on a detached player."""
    player = clone_transaction_state(snapshot.session.player_state)
    if case.charge:
        fields = dict(player.character.fields)
        fields["gold"] -= case.charge
        player.character = PlayerState(fields)
    for physical in case.cleared:
        slot = InventorySlot(physical - 5)
        require(player.inventory[slot].template_id.value == case.ids[slot.value], "unexpected debit")
        del player.inventory[slot]
    inserted, failure = [], None
    for n, item in enumerate(case.requested):
        final = n == len(case.requested) - 1
        if final and case.failure == "factory":
            failure = "factory"
            break
        slot = next((InventorySlot(i) for i in range(15) if InventorySlot(i) not in player.inventory), None)
        if slot is None:
            failure = "capacity"
            break
        unit = _reward(slot, item)
        if final and case.failure == "insert":
            failure = "insert"
            break
        player.inventory[slot] = unit
        inserted.append(slot.value + 5)
    draft = replace(snapshot, session=replace(snapshot.session, player_state=player))
    return draft, tuple(inserted), failure


class _Trial:
    """One numbered case and one single-use confirmation per attempt."""
    __slots__ = ("__case", "__directory", "__store", "__initial", "__snapshot", "__pending")

    def __init__(self, index):
        require(type(index) is int and 0 <= index < len(_cases()), "invalid failure case")
        case = self.__case = _cases()[index]
        start = _snapshot(case.level, case.gold, enumerate(case.ids, 5))
        self.__initial = encode_local_runtime_save(start)
        self.__directory = TemporaryDirectory(prefix="quest-grant-check-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__directory.name))
            require(self.store.load(SLOT) is None, "occupied fixture slot")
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

    def open(self):
        self.__pending = None
        if self.unchanged():
            self.__pending = object()
        return self.__pending

    def confirm(self, token):
        current, self.__pending = self.__pending, None
        if current is None or current is not token or not self.unchanged():
            return "stale"
        case = self.__case
        expected = _snapshot(case.level, case.post_gold, case.post)
        draft, inserted, failure = _stage(self.snapshot, case)
        payload = encode_local_runtime_save(draft)
        exact = inserted == case.inserted and payload == encode_local_runtime_save(expected)
        authorized = exact
        if case.plan is not None:
            require(exact, "debit-conflict draft differs from recorded effect")
            planned = _snapshot(case.level, case.gold, case.plan.post)
            authorized = payload == encode_local_runtime_save(planned)
            require(case.cleared != case.plan.cleared and not authorized, "missing observed debit conflict")
        if not self.unchanged():
            return "stale"
        if failure:
            require(exact and case.failure == failure, "failed draft differs from recorded effect")
            return "aborted"
        if not authorized or case.failure is not None or len(inserted) != len(case.requested):
            return "rejected"
        restored = _decode(payload)
        require(restored == expected and case.source == "synthetic", "unapproved commit")
        if not self.unchanged():
            return "stale"
        self.store.save(SLOT, payload)
        self.__snapshot = restored
        return "committed"


def _exercise(index, expected):
    with _Trial(index) as trial:
        token = trial.open()
        trial.reload()
        require(trial.confirm(token) == "stale" and trial.unchanged(), "reload accepted old prompt")
        for _ in range(2 if expected != "committed" else 1):
            before = trial.snapshot
            token = trial.open()
            require(token is not None and trial.confirm(token) == expected
                    and trial.confirm(token) == "stale", "unexpected transaction result")
            if expected != "committed":
                require(trial.snapshot is before and trial.unchanged(), "abort published state")
                trial.reload()
                require(trial.unchanged(), "abort changed save")
            else:
                saved = trial.snapshot
                trial.reload()
                require(saved != before and trial.snapshot == saved and trial.open() is None,
                        "synthetic save failed")


def run():
    """Each blocked observation is retried after reload. The three Q08 rows overlap."""
    cases = _cases()
    synthetic = Counter()
    for i, case in enumerate(cases):
        expected = "aborted" if case.failure else ("committed" if case.tag == "success" else "rejected")
        _exercise(i, expected)
        if case.source == "synthetic":
            synthetic[expected] += 1
    by_source = {}
    for name in ("remaining", "handoff", "windows"):
        rows = [c for c in cases if c.source == name]
        by_source[name] = dict(aborted=len(rows), failed_after_debit=sum(bool(c.cleared) for c in rows),
                               failed_after_charge=sum(bool(c.charge) for c in rows),
                               partial=sum(bool(c.inserted) for c in rows),
                               causes=dict(Counter(c.failure for c in rows)))
    count = sum(r["aborted"] for r in by_source.values())
    conflicts = [c for c in cases if c.plan is not None]
    partial = sum(c.failure is not None for c in conflicts)
    extra = len(conflicts) - partial
    return dict(schema="stoneage.quest.exchange.failure-guard.r1", aborted=count, retried=count,
                by_source=by_source, synthetic=dict(synthetic),
                unique_blocked=count + extra, debit_conflicts=dict(
                    sections=len(conflicts), rejected_after_grant=extra,
                    partial_in_aborted=partial, retried=len(conflicts)),
                limits=dict(player_write=False, promoted_sections=False, native_rollback_verified=False))


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=1))
