"""Replay only the 40 pinned Q11 cost observations on disposable save profiles.

A debit without the matching item is discarded locally. This does not change
the observed callback, establish a source of funds, or replay the later exchange.
The position is an inert codec placeholder and the occupancy registry is empty.
"""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_garuna_cost as cost
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import encode_local_runtime_save as encode
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_singleplayer_domain import PlayerState

SLOT = "isolated-cost"
FAILURES = ("factory", "insert")


@dataclass(frozen=True, slots=True)
class _Case:
    site: int
    tag: str
    gold: int
    state: Start
    price: int
    item: int
    status: str

    @property
    def profile(self):
        return f"garuna-cost-{self.site}-{self.tag}"


@cache
def _cases():
    data = cost.load_report()
    cost.verify(data)
    cases = []
    rows = data["observation"]["trials"]
    for (site, tag, gold, ids, end), row in zip(data["inputs"], rows, strict=True):
        price, item = cost.PRICES[site]
        if row["inserted"]:
            require(row["inserted"] == [5 + len(ids)] and row["requested"] == [item]
                    and row["writes"] == [gold - price], "cost projection")
            status = "duplicate_item" if item in ids else "committed"
        elif row["writes"]:
            require(tag in FAILURES and row["writes"] == [0] and row["requested"] == [item]
                    and row["post"][0] == [list(pair) for pair in enumerate(ids, 5)], "unpaired cost")
            status = "discarded"
        elif row["reads9"]:
            require(gold < price, "unexpected shortfall")
            status = "insufficient"
        else:
            status = {"held": "already_held", "early": "ineligible", "full": "full"}[tag]
        cases.append(_Case(site, tag, gold, Start(tuple(ids), (), tuple(end), 31), price, item, status))
    return tuple(cases)


def _case(site, tag):
    require(type(site) is int and type(tag) is str, "cost key")
    case, = (c for c in _cases() if (site, tag) == (c.site, c.tag))
    return case


def _fixture(case, *, paid=False):
    state = case.state
    if paid:
        state = replace(state, ids=(*state.ids, case.item))
    image = seq._fixture(case.profile, state, tuple(enumerate(state.ids, 5)))
    player = image.session.player_state
    balance = case.gold - case.price if paid else case.gold
    player.character = PlayerState({**player.character.fields, "gold": balance})
    return image


def _draft(snapshot, record):
    """Reproduce the observed debit on a clone, even for an incomplete grant."""
    player = clone_transaction_state(snapshot.session.player_state)
    fields = dict(player.character.fields)
    fields["gold"] -= record.price
    player.character = PlayerState(fields)
    if record.tag != "factory":
        slot = seq._slot(5 + len(record.state.ids))
        require(slot not in player.inventory, "occupied destination")
        item = replace(seq.base._reward(record.item), slot=slot)
        if record.tag != "insert":
            player.inventory[slot] = item
    return replace(snapshot, session=replace(snapshot.session, player_state=player))


class _Run:
    """A single-use confirmation. Reopening rechecks the saved image from disk."""

    def __init__(self, case, store):
        self.case, self.store = case, store
        self.snapshot = seq._decode(case.profile, store.load(SLOT))
        self._pending = None

    def _ready(self):
        return encode(self.snapshot) == self.store.load(SLOT) == encode(_fixture(self.case))

    def quote(self):
        self._pending = object() if self._ready() else None
        return self._pending

    def reopen(self):
        self._pending = None
        return _Run(self.case, LocalFilesystemPersistenceStore(self.store.root))

    def confirm(self, token, *, retry=False):
        pending, self._pending = self._pending, None
        if pending is None or token is not pending or type(retry) is not bool or not self._ready():
            return "stale"
        record = self.case
        if retry:
            if record.tag not in FAILURES:
                return "stale"
            record = _case(record.site, "exact")
            require(record.state == self.case.state and record.gold == self.case.gold
                    and record.price == self.case.price and record.item == self.case.item, "retry input")
        if record.status in ("insufficient", "ineligible", "full", "already_held"):
            return record.status
        draft = _draft(self.snapshot, record)
        payload = encode(draft)
        restored = seq._decode(self.case.profile, payload)
        if not self._ready():
            return "stale"
        # The published image must independently match both legs of the purchase.
        if record.status == "discarded" or payload != encode(_fixture(self.case, paid=True)):
            return "discarded"
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self._ready(), "partial cost write")
            return "storage_failed"
        self.snapshot = restored
        return record.status


@contextmanager
def _trial(site, tag):
    case = _case(site, tag)
    with TemporaryDirectory(prefix="quest-cost-") as folder:
        store = LocalFilesystemPersistenceStore(Path(folder))
        require(store.load(SLOT) is None, "occupied cost slot")
        store.save(SLOT, encode(_fixture(case)))
        yield _Run(case, store)


def _exercise(case):
    with _trial(case.site, case.tag) as run:
        token = run.quote()
        check = run.reopen()
        require(run.confirm(token) == "stale", "old confirmation")
        token = check.quote()
        status = check.confirm(token)
        require(status == case.status and check.confirm(token) == "stale", "cost or replay mismatch")
        reopened = check.reopen()
        paid = status in ("committed", "duplicate_item")
        require(encode(reopened.snapshot) == encode(_fixture(case, paid=paid)), "cost reload")
        if status == "discarded":
            token = reopened.quote()
            require(reopened.confirm(token, retry=True) == "committed"
                    and reopened.confirm(token, retry=True) == "stale", "failed retry")
            reopened = reopened.reopen()
            require(encode(reopened.snapshot) == encode(_fixture(case, paid=True)), "retry reload")
            paid = True
        if paid:
            require(reopened.quote() is None, "double debit")
        return status


def lab_report():
    results = Counter(_exercise(c) for c in _cases())
    return dict(schema="stoneage.quest.request.garuna-receipts.r1", cost_blob=cost.BLOB,
                trials=results.total(), first_attempts=dict(results), retried=results["discarded"],
                limits=dict(earned_funds=False, travel=False, player_write=False, native_rollback=False,
                            live_presence=False, downstream_exchange=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
