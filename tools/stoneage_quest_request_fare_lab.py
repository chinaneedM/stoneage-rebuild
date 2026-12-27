"""Local, disposable 300-stone charges for two floor-40 return candidates.

The adjacent square, actor presence and balance are controlled separately from
the retained task state. Neither ingress nor destination walkability is tested.
No live wallet, route, native dialogue, map service or player file is used.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import decode_local_runtime_save, encode_local_runtime_save
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import Site, require
from tools.stoneage_quest_exchange_lab import _population
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_lab import CONTRACT, _adjacent
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_routes_lab import _identical
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

SLOT = "fare"
FEE = 300
BALANCES = (99, 299, 300, 301)
# Each origin is a synthetic east-adjacent position. 31301 is outside this test.
FACING = (-1, 0)
ROUTES = ((2, 12, 18, (31501, 32, 2)), (0, 1, 8, (31401, 92, 27)))


@dataclass(frozen=True, slots=True)
class _Case:
    name: str
    state: Start
    slots: tuple
    site: Site
    target: MapPosition

    @property
    def profile(self):
        return f"isolated-fare-{self.name}-{self.state.level}"


def _bind(rows):
    require(type(rows) is list and len(rows) == 2, "fare scope")
    result = []
    for row, (index, x, y, target) in zip(rows, ROUTES, strict=True):
        expected = dict(path=f"genout/wpm_40_{x}_{y}", key=["genout/40npc.create", index],
                        source=[40, x, y], target=list(target), money=FEE, free_empty=True,
                        confirmation_required=True, template=11, time=0)
        require(type(row) is dict and digest({k: row.get(k) for k in expected}) == digest(expected),
                "paid source or terms")
        site = Site(tuple(row["key"]), row["create_sha256"], row["block_sha256"], 40, x, y, row["graphic"])
        result.append((site, MapPosition(*target)))
    return tuple(result)


@cache
def _cases():
    from tools import stoneage_quest_request_corridor as corridor
    from tools import stoneage_quest_request_levels as levels
    from tools import stoneage_quest_request_sequence as sequence
    from tools import stoneage_quest_request_timed as timed

    transfer, relay = _bind(timed.source_scope()["paid"])
    plans = sequence.verify(sequence.load_report())
    extra = levels.verify_private(corridor.load_report()["observation"]["levels"])
    require(extra["levels"] == [69, 70] and extra["other_differences"] == 0, "relay level scope")
    cases = []
    for name, index, destination in (("from23", 0, transfer), ("from24", 0, transfer), ("relay_first", 6, relay)):
        leg = seq._bind(name, plans[name])[index]
        state = leg.after
        if index == 0:
            require(state == Start((2414,), (int(name[-2:]),), level=31), "origin after first request")
        else:
            require(state == Start((2606, 2605, 2604), end=(4, 32, 33, 34), level=30),
                    "relay after third delivery")
        baseline = _Case(name, state, leg.post_slots, *destination)
        cases.append(baseline)
        if index:
            cases.extend(replace(baseline, state=replace(state, level=n)) for n in extra["levels"])
    return tuple(cases)


def _fixture(case, gold, *, landed=False):
    image = seq._fixture(case.name, case.state, case.slots)
    player = image.session.player_state
    player.character = PlayerState({**player.character.fields, "gold": gold})
    position = case.target if landed else _adjacent(case.site)
    session = replace(image.session, world_profile=case.profile, player_position=position)
    return replace(image, session=session, occupancy=_population((case.site,)))


def _decode(case, payload):
    return decode_local_runtime_save(payload, expected_contract_id=CONTRACT, expected_world_profile=case.profile)


def _draft(snapshot, case, *, fail_landing):
    # Debit a detached copy. The debit cannot be published without the correct destination.
    player = clone_transaction_state(snapshot.session.player_state)
    fields = dict(player.character.fields)
    require(type(fields["gold"]) is int and fields["gold"] >= FEE, "invalid local balance")
    fields["gold"] -= FEE
    player.character = PlayerState(fields)
    session = replace(snapshot.session, player_state=player)
    if not fail_landing:
        session = replace(session, player_position=case.target)
    return replace(snapshot, session=session)


@dataclass(frozen=True, slots=True, eq=False)
class _Quote:
    key: tuple
    price: int
    balance: int
    target: MapPosition


class _Trial:
    """One local offer, one temporary slot and one possible joint publication."""
    __slots__ = ("__dir", "__store", "__case", "__gold", "__last", "__pending", "__snapshot", "__done")

    def __init__(self, index, gold):
        require(type(index) is int and 0 <= index < len(_cases()) and type(gold) is int and gold in BALANCES,
                "unsupported fare fixture")
        self.__case, self.__gold, self.__done = _cases()[index], gold, False
        self.__last = encode_local_runtime_save(_fixture(self.__case, gold))
        self.__dir = TemporaryDirectory(prefix="quest-fare-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__dir.name))
            require(self.store.load(SLOT) is None, "occupied fare slot")
            self.store.save(SLOT, self.__last)
            self.reload()
        except Exception:
            self.__dir.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.__pending = None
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
        self.__pending = None
        self.__snapshot = _decode(self.__case, self.store.load(SLOT))

    def _local(self, key, facing):
        case = self.__case
        point = self.snapshot.session.player_position
        offset = case.site.x - point.x, case.site.y - point.y
        return (not self.__done and _identical(key, case.site.key)
                and point.floor_id == case.site.floor and abs(offset[0]) + abs(offset[1]) == 1
                and _identical(facing, offset) and self.clean()
                and self.snapshot == _fixture(case, self.__gold))

    def open(self, key, facing):
        self.__pending = None
        if not self._local(key, facing):
            return "stale"
        self.__pending = _Quote(key, FEE, self.__gold, self.__case.target)
        return self.__pending

    def respond(self, key, facing, quote, confirmed, *, fail_landing=False):
        current, self.__pending = self.__pending, None
        case = self.__case
        if (current is None or quote is not current or type(confirmed) is not bool
                or type(fail_landing) is not bool or not self._local(key, facing)
                or not _identical((quote.key, quote.price, quote.balance), (case.site.key, FEE, self.__gold))
                or quote.target != case.target):
            return "stale"
        if not confirmed:
            return "cancelled"
        if self.__gold < FEE:
            return "insufficient"
        draft = _draft(self.snapshot, case, fail_landing=fail_landing)
        payload = encode_local_runtime_save(draft)
        expected = _fixture(case, self.__gold - FEE, landed=not fail_landing)
        restored = _decode(case, payload)
        if not self._local(key, facing):
            return "stale"
        if restored != expected or payload != encode_local_runtime_save(expected):
            return "rejected"
        if fail_landing:
            return "aborted"
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial fare write")
            return "rejected"
        self.__snapshot, self.__last, self.__done = restored, payload, True
        return "committed"


def _exercise(index, case, gold):
    key = case.site.key
    other = next(c.site.key for c in _cases() if c.site.key != key)
    with _Trial(index, gold) as trial:
        args = key, FACING
        initial = trial.store.load(SLOT)
        quote = trial.open(*args)
        require(isinstance(quote, _Quote) and quote.price == FEE and quote.balance == gold
                and quote.target == case.target and trial.respond(*args, quote, False) == "cancelled"
                and trial.respond(*args, quote, True) == "stale", "quote or cancellation")
        quote = trial.open(*args)
        require(trial.open(other, FACING) == "stale" and trial.respond(*args, quote, True) == "stale",
                "switched destination")
        quote = trial.open(*args)
        trial.reload()
        require(trial.respond(*args, quote, True) == "stale"
                and trial.respond(key, (1, 0), trial.open(*args), True) == "stale", "old or misdirected offer")
        if gold >= FEE:
            quote = trial.open(*args)
            require(trial.respond(*args, quote, True, fail_landing=True) == "aborted"
                    and trial.respond(*args, quote, True) == "stale", "lost debit on failed landing")
        require(trial.clean() and trial.store.load(SLOT) == initial, "premature fare publication")
        trial.reload()
        quote = trial.open(*args)
        status = trial.respond(*args, quote, True)
        require(trial.respond(*args, quote, True) == "stale", "repeat payment")
        trial.reload()
        if gold < FEE:
            require(status == "insufficient" and trial.store.load(SLOT) == initial
                    and trial.snapshot == _fixture(case, gold), "short balance")
        else:
            require(status == "committed" and trial.snapshot == _fixture(case, gold - FEE, landed=True)
                    and trial.open(*args) == "stale", "fare or landing mismatch")
        require(trial.clean(), "fare reload")
        return status


def lab_report():
    cases = _cases()
    counts = Counter(_exercise(i, case, gold) for i, case in enumerate(cases) for gold in BALANCES)
    return dict(schema="stoneage.quest.request.fare-lab.r1", price=FEE, balances=list(BALANCES),
                cases=[[c.name, c.state.level, c.target.floor_id] for c in cases],
                outcomes=dict(counts), cancelled=counts.total(), switched=counts.total(),
                stale_after_reload=counts.total(), landing_failure_retried=counts["committed"],
                limits=dict(synthetic_adjacent=True, supplied_balance=True, live_actor=False, ingress_verified=False,
                            destination_walk_verified=False, native_dialogue=False, player_write=False, edge_added=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
