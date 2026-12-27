"""Cold recovery of fixed, disposable delivery profiles, with a single writer.

The full saved image is the cursor. There is no sidecar, client-supplied
progress, player slot or native rollback. An unacknowledged write is settled
by reading the one committed file, never by promoting a temporary draft.
"""
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir

from tools import stoneage_quest_request_delivery_evidence as evidence
from tools import stoneage_quest_request_lab as base
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import encode_local_runtime_save as encode
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_singleplayer_domain import PlayerState

SLOT = "delivery-restart-r1"
_PREFIX = "quest-delivery-"


def _origin(physical, step):
    # Local test identity, including the grant replacing the old slot 5.
    return {"fixture": base.CONTRACT, "origin": {"source_slot": physical, "step": step}}


def _check_flags(state):
    # Reject contradictory input before the fixture turns flags into a set.
    flags = (*state.now, *state.end)
    require(all(type(n) is int for n in flags) and len(flags) == len(set(flags)),
            "duplicate or conflicting delivery flags")


def _image(name, state, slots, origins):
    _check_flags(state)
    snapshot = seq._fixture(name, state, slots)
    inventory = snapshot.session.player_state.inventory
    for physical, _ in slots:
        slot = seq._slot(physical)
        inventory[slot] = replace(inventory[slot], view=_origin(physical, origins.get(physical, 0)))
    payload = encode(snapshot)
    require(encode(seq._decode(name, payload)) == payload, "delivery codec mismatch")
    return payload


def _name(site):
    return f"delivery-17-{site}-r1"


@cache
def _images(site):
    ask, hand = evidence.route(site)
    name = _name(site)
    images = (_image(name, ask.before, ask.slots, {}),
              _image(name, ask.after, ask.post_slots, {8: 1}),
              _image(name, hand.after, hand.post_slots, {5: 2}))
    require(len(set(images)) == len(images), "ambiguous delivery checkpoint")
    return images


def _stage(snapshot, step, number):
    """Apply ordered removals and actual insertions on an isolated draft."""
    _check_flags(step.before)
    _check_flags(step.after)
    player = clone_transaction_state(snapshot.session.player_state)
    inventory = player.inventory
    before = dict(step.slots)
    for physical in step.cleared:
        slot = seq._slot(physical)
        require(slot in inventory and inventory[slot].template_id.value == before[physical],
                "unverified delivery debit")
        del inventory[slot]
    for physical, template in step.grants:
        slot = seq._slot(physical)
        require(slot not in inventory, "occupied delivery grant")
        inventory[slot] = replace(base._reward(template), slot=slot, view=_origin(physical, number))
    player.character = PlayerState({**player.character.fields, "field17": step.after.field17})
    flags = (snapshot.session.world_flags - base._flags(step.before)) | base._flags(step.after)
    return replace(snapshot, session=replace(snapshot.session, player_state=player, world_flags=flags))


@dataclass(frozen=True, slots=True, eq=False)
class _Page:
    index: int
    offset: int
    header: tuple[int, int]


class _Trial:
    def __init__(self, site):
        self._steps = evidence.route(site)
        self._site = site
        self._busy = False
        self._temp = TemporaryDirectory(prefix=_PREFIX)
        try:
            self._store = LocalFilesystemPersistenceStore(Path(self._temp.name))
            require(self.store.load(SLOT) is None, "occupied delivery slot")
            self.store.save(SLOT, _images(site)[0])
            self.reload()
        except Exception:
            self._temp.cleanup()
            raise

    @classmethod
    def _resume(cls, site, root):
        """For the crash-test child. Only reopen an existing disposable slot."""
        steps = evidence.route(site)
        root = Path(root)
        require(root.is_dir() and not root.is_symlink() and root.name.startswith(_PREFIX)
                and root.resolve().parent == Path(gettempdir()).resolve(), "unknown test root")
        trial = cls.__new__(cls)
        trial._steps, trial._site, trial._temp = steps, site, None
        trial._busy = False
        trial._store = LocalFilesystemPersistenceStore(root)
        trial.reload()
        return trial

    @property
    def store(self):
        # Identical site images in distinct temporary directories have different owners.
        require(self._store is not None, "closed delivery trial")
        return self._store

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._page = None
        self._store = None
        if self._temp is not None:
            self._temp.cleanup()

    @property
    def index(self):
        payload = self.store.load(SLOT)
        images = _images(self._site)
        require(payload in images, "unknown delivery checkpoint")
        return images.index(payload)

    def reload(self):
        require(not self._busy, "busy delivery trial")
        self._page = None
        return self.index

    def open(self, index):
        require(not self._busy, "busy delivery trial")
        require(type(index) is int and 0 <= index < len(self._steps)
                and self._page is None and self.index == index, "stale delivery step")
        self._page = _Page(index, 0, self._steps[index].headers[0])
        return self._page

    def respond(self, page, button):
        require(type(page) is _Page and self._page is page, "foreign or spent delivery page")
        self._page = None
        i, j = page.index, page.offset
        step = self._steps[i]
        require(type(button) is int and button == step.replies[j] and page.header == step.headers[j],
                "wrong delivery reply")
        expected = i + int(j > step.commit_index)
        require(self.index == expected, "stale delivery page")
        if j == step.commit_index:
            self._busy = True
            try:
                pre, post = _images(self._site)[i:i+2]
                draft = _stage(seq._decode(_name(self._site), pre), step, i+1)
                payload = encode(draft)
                require(payload == post and self.store.load(SLOT) == pre, "incomplete or stale delivery draft")
                self.store.save(SLOT, payload)
                require(self.index == i+1, "missing delivery checkpoint")
            finally:
                self._busy = False
        if j+1 < len(step.replies):
            self._page = _Page(i, j+1, step.headers[j+1])
        return self._page

    def commit(self, index):
        page = self.open(index)
        for button in self._steps[index].replies:
            page = self.respond(page, button)
        require(page is None and self.index == index+1, "incomplete delivery")


def summary():
    for site in evidence.SITES:
        with _Trial(site) as trial:
            for index in (0, 1):
                trial.commit(index)
                trial = _Trial._resume(site, trial.store.root)
                require(trial.index == index+1, "lost delivery progress")
    return dict(schema="stoneage.quest.request-delivery-restart.r1", sites=evidence.SITES,
                cold_reads=2*len(evidence.SITES), cursor="unique_whole_save",
                limits=dict(movement=False, native_rollback=False, multi_writer=False,
                            power_loss=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
