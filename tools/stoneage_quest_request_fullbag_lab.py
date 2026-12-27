"""Local publication guard for the observed fixed event-4 full-bag failure.

CREATE keys identify the scripts only. No travel, live placement, native
rollback or successful delivery is inferred. Only disposable saves are used.
"""
from dataclasses import dataclass
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_entrance as entry
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_sequence_lab as lab
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import encode_local_runtime_save as encode
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_probe import Start
from tools.stoneage_quest_request_routes_lab import _identical

SLOT = "fixed-four"
PROFILE = "fixed-four-fullbag"


@dataclass(frozen=True, slots=True)
class _Window:
    key: tuple
    leg: lab._Leg
    debit: tuple
    grant: tuple
    cleared: tuple
    inserted: tuple

    def complete(self):
        old, new = dict(self.leg.slots), dict(self.leg.post_slots)
        return (tuple(old[i] for i in self.cleared) == self.debit
                and tuple(new[i] for i in self.inserted) == self.grant)


def _items(commands):
    return tuple(item for item, count in commands for _ in range(1 if count is None else count))


def _bind(report):
    sequence.verify(report)
    chains = report["observation"]["entrance"]["chains"]
    rows = chains["full_relay"][:3]
    require(digest(rows) == digest(chains["full_interlock"][:3]), "different fixed branches")
    scope = entry.source_scope()
    sites = {s["path"]: tuple(s["key"]) for s in scope["sites"] if s["qualification"] == "fixed_reference"}
    sections = {(s["path"], s["ordinal"]): s for s in scope["sections"]}
    states = (Start(), Start(now=(4,)), Start(entry.BAG, (4,)), Start(entry.BAG, end=(4,)))
    windows = []
    for i, (path, ordinal, row) in enumerate(zip(entry.FIXED, (1, 0, 0), rows, strict=True)):
        section = sections[path, ordinal]
        before, after = states[i:i+2]
        prior = tuple(enumerate(before.ids, 5))
        slots = tuple(enumerate(after.ids, 5))
        debit, grant = (_items(section[k]) for k in ("DelItem", "GetItem"))
        (commit, _), = row["changes"]
        require(section["event_number"] == 4 and row["selected"][0] == [ordinal, 1]
                and tuple(row["requested"]) == grant and row["replies"] == [4, 1] and row["decline"]
                and commit == (1 if section["type"] == "REQUEST" else 2)
                and digest(row["post"]) == digest([slots, after.now, after.end, 1, 20]), "fixed window drift")
        leg = lab._Leg(path, 4, ordinal, before, after, prior, slots, tuple(map(tuple, row["headers"])),
                       tuple(row["replies"]), commit - 1)
        window = _Window(sites[path], leg, debit, grant, tuple(row["cleared"]), tuple(row["inserted"]))
        if i < 2:
            sequence._advance([prior, before.now, before.end, 1, 20], row, 4)
            require(window.complete(), "incomplete prefix")
        else:
            returns = row["attempts"][0][-1]
            require(debit == entry.BAG and grant == (2418,) and not window.cleared and not window.inserted
                    and returns["AcceptDel"] == [1] and returns["EventAddItem"] == [0]
                    and not window.complete(), "unreviewed delivery outcome")
        windows.append(window)
    return tuple(windows)


@cache
def _windows():
    return _bind(sequence.load_report())


def _image(leg, done=False):
    state, slots = (leg.after, leg.post_slots) if done else (leg.before, leg.slots)
    return lab._fixture(PROFILE, state, slots)


class _Trial:
    """Reopening consumes any prompt. A rejected draft never advances the slot."""
    def __init__(self):
        self._pending = None
        self._last = encode(_image(_windows()[0].leg))
        self._dir = TemporaryDirectory(prefix="quest-fullbag-")
        try:
            self.store = LocalFilesystemPersistenceStore(Path(self._dir.name))
            require(self.store.load(SLOT) is None, "occupied slot")
            self.store.save(SLOT, self._last)
            self.reload()
        except Exception:
            self._dir.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._pending = None
        self._dir.cleanup()

    def reload(self):
        self._pending = None
        self.snapshot = lab._decode(PROFILE, self.store.load(SLOT))

    def clean(self):
        return encode(self.snapshot) == self._last == self.store.load(SLOT)

    def open(self, key):
        self._pending = None
        if not self.clean():
            return "stale"
        for w in _windows():
            if _identical(key, w.key) and self.snapshot == _image(w.leg):
                self._pending = lab._Page(w.leg, 0)
                return self._pending
        return "held"

    def _commit(self, w):
        if (not any(w is known for known in _windows()) or not self.clean()
                or self.snapshot != _image(w.leg)):
            return "rejected"
        # Stage the recorded delta, including the anomalous completion flag.
        # Admission requires the actual cleared and inserted slots as well.
        draft = lab._stage(self.snapshot, w.leg, None)
        if not self.clean() or draft != _image(w.leg, True):
            return "rejected"
        if not w.complete():
            return "incomplete_delivery"
        payload = encode(draft)
        restored = lab._decode(PROFILE, payload)
        if restored != draft or payload != encode(_image(w.leg, True)) or not self.clean():
            return "rejected"
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial fixed event write")
            return "rejected"
        self.snapshot, self._last = restored, payload
        return "committed"

    def respond(self, key, token, button):
        page, self._pending = self._pending, None
        if page is None or token is not page or type(button) is not int or not self.clean():
            return "stale"
        leg, i = page.leg, page.index
        window = next(w for w in _windows() if w.leg is leg)
        if not _identical(key, window.key) or self.snapshot != _image(leg, i > leg.commit_index):
            return "stale"
        if i == 0 and button == 8:
            return "cancelled"
        if button != leg.replies[i]:
            return "invalid_response"
        if i == leg.commit_index:
            result = self._commit(window)
            if result != "committed":
                return result
        if i == 0:
            self._pending = lab._Page(leg, 1)
            return self._pending
        return "closed" if leg.commit_index == 0 else "committed"


def _play(trial, window):
    key = window.key
    page = trial.open(key)
    for answer in window.leg.replies:
        require(isinstance(page, lab._Page) and page.leg is window.leg, "wrong fixed section")
        page = trial.respond(key, page, answer)
    return page


def lab_report():
    first, load, finish = _windows()
    with _Trial() as trial:
        for window, result in ((first, "closed"), (load, "committed")):
            require(_play(trial, window) == result, "fixed prefix failed")
            trial.reload()
            require(trial.clean() and trial.snapshot == _image(window.leg, True), "invalid prefix reload")
        full = trial.store.load(SLOT)
        for _ in range(2):
            require(_play(trial, finish) == "incomplete_delivery", "incomplete delivery accepted")
            trial.reload()
            require(trial.clean() and trial.store.load(SLOT) == full and trial.snapshot == _image(finish.leg),
                    "last complete state lost")
        remaining = sum(unit.template_id.value == 2417 for unit in trial.snapshot.session.player_state.inventory.values())
    return dict(schema="stoneage.quest.request.fullbag-lab.r1", sequence_blob=sequence.BLOB,
                committed_and_reopened=2, rejected_deliveries=2,
                observed=dict(cleared=len(finish.cleared), requested=list(finish.grant),
                              inserted=len(finish.inserted), end=list(finish.leg.after.end)),
                retained=dict(items_2417=remaining, now=list(finish.leg.before.now), end=list(finish.leg.before.end)),
                limits=dict(native_rollback=False, delivery_verified=False, player_write=False,
                            route_verified=False, runtime_changed=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
