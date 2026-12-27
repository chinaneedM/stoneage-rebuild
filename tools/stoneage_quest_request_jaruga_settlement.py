"""Check the integrity of each observed Q16 settlement in an isolated temp slot."""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_jaruga_material as material
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import encode_local_runtime_save as encode
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_singleplayer_domain import PlayerState

SLOT = "material"


@dataclass(frozen=True)
class _Sample:
    name: str
    before: tuple
    after: tuple
    gold: int
    cleared: tuple
    grant: bool
    responses: tuple

    @property
    def profile(self):
        return "jaruga-material-" + self.name

    def image(self, post=False):
        slots = self.after if post else self.before
        start = Start(tuple(n for _, n in slots), (), (18, 19), 15)
        snapshot = seq._fixture(self.profile, start, slots)
        player = snapshot.session.player_state
        player.character = PlayerState({**player.character.fields, "gold": self.gold if post else 99})
        return snapshot


@cache
def _samples():
    report = material.load_report()
    material.verify(report)
    samples = {}
    for key, ids in report["inputs"].items():
        row = report["observations"][key]
        before = tuple(enumerate(ids, 5))
        after = tuple(map(tuple, row["post"][0]))
        grant = row["requested"] == [2481]
        if 2478 in ids:
            require(row["headers"] == [[12,235],[1,430]] and row["replies"] == [4,1]
                    and row["decline"] is True and row["inserted"] == ([5] if grant else []),
                    "unverified settlement window")
        else:
            require(before == after and row["gold"] == 99 and not row["changes"], "unverified opening")
        samples[key] = _Sample(key, before, after, row["gold"], tuple(row["cleared"]), grant,
                               tuple(row["replies"]) if 2478 in ids else ())
    return samples


class _Trial:
    def __init__(self, name, store):
        require(type(name) is str and name in _samples(), "unknown settlement case")
        self.case = _samples()[name]
        self.store = store
        self.prompt = None
        self.reload()

    def reload(self):
        self.prompt = None
        payload = self.store.load(SLOT)
        require(payload in (encode(self.case.image()), encode(self.case.image(True))), "foreign or damaged slot")
        self.snapshot = seq._decode(self.case.profile, payload)

    def _ready(self):
        return encode(self.snapshot) == encode(self.case.image()) == self.store.load(SLOT)

    def open(self):
        self.prompt = None
        if not self._ready() or not self.case.responses:
            return "held"
        self.prompt = object(), 0
        return self.prompt[0]

    def _stage(self, fault):
        c = self.case
        require(fault is None or (type(fault) is str and (fault in ("after_debit", "no_credit") or
                c.grant and fault in ("factory", "insert"))), "unreviewed settlement fault")
        player = seq.clone_transaction_state(self.snapshot.session.player_state)
        for k in c.cleared:
            slot = seq._slot(k)
            require(player.inventory.pop(slot).template_id.value == dict(c.before)[k], "wrong item removed")
        if fault not in ("after_debit", "no_credit"):
            player.character = PlayerState({**player.character.fields, "gold": c.gold})
        if c.grant and fault not in ("after_debit", "factory"):
            slot = seq._slot(5)
            unit = replace(seq.base._reward(2481), slot=slot)
            require(slot not in player.inventory, "reward collision")
            if fault != "insert":
                player.inventory[slot] = unit
        return replace(self.snapshot, session=replace(self.snapshot.session, player_state=player))

    def answer(self, token, button, *, fault=None):
        prompt, self.prompt = self.prompt, None
        if prompt is None or token is not prompt[0] or type(button) is not int or not self._ready():
            return "stale"
        if not prompt[1] and button == 8:
            return "cancelled"
        if button != self.case.responses[prompt[1]]:
            return "wrong"
        if prompt[1] == 0:
            self.prompt = object(), 1
            return self.prompt[0]
        draft = self._stage(fault)
        payload = encode(draft)
        if fault or payload != encode(self.case.image(True)) or not self._ready():
            return "aborted"
        restored = seq._decode(self.case.profile, payload)
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self._ready(), "incomplete settlement write")
            return "rejected"
        self.snapshot = restored
        return "committed"


def _exercise(case):
    with TemporaryDirectory(prefix="quest-material-") as root:
        store = LocalFilesystemPersistenceStore(Path(root))
        initial = encode(case.image())
        store.save(SLOT, initial)
        trial = _Trial(case.name, store)
        if not case.responses:
            require(trial.open() == "held" and store.load(SLOT) == initial, "unexpected settlement")
            return "held", 0
        require(trial.answer(trial.open(), 8) == "cancelled", "decline")
        faults = ["after_debit"]
        if case.gold != 99:
            faults.append("no_credit")
        if case.grant:
            faults.extend(("factory", "insert"))
        for fault in faults:
            token = trial.answer(trial.open(), 4)
            require(trial.answer(token, 1, fault=fault) == "aborted" and trial.answer(token, 1) == "stale",
                    "unsafe partial settlement")
            trial.reload()
            require(store.load(SLOT) == initial, "settlement drift")
        confirm = trial.answer(trial.open(), 4)
        require(store.load(SLOT) == initial and trial.answer(confirm, 1) == "committed"
                and trial.answer(confirm, 1) == "stale", "unsafe credit")
        reopened = _Trial(case.name, LocalFilesystemPersistenceStore(Path(root)))
        require(encode(reopened.snapshot) == encode(case.image(True)) and reopened.open() == "held",
                "settlement repeated after reopen")
        return ("paid" if case.gold != 99 else "token_only"), len(faults)


def lab_report():
    counts = Counter()
    aborts = 0
    for case in _samples().values():
        outcome, n = _exercise(case)
        counts[outcome] += 1
        aborts += n
    return dict(schema="stoneage.quest.request-jaruga-settlement.r1", source_blob=material.BLOB,
                outcomes=dict(counts), aborted=aborts, profiles=len(_samples()),
                limits=dict(earned_material=False, real_balance=False, repeated_payment=False,
                            natural_progress=False, player_write=False, native_rollback=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
