"""Replay the five verified arrival summaries and their event 7/8 windows.

The test starts at the measured entry with a supplied 2414. Each movement
write checks an entire segment receipt. This is not a tile-by-tile movement
engine. The temporary occupancy contains only the three reference actors.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from tools import stoneage_quest_exchange_lab as occupancy
from tools import stoneage_quest_request_lab as base
from tools import stoneage_quest_request_routes_lab as routes
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import (
    decode_local_runtime_save, encode_local_runtime_save, restore_local_runtime_occupancy_registry,
)
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import Site, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState

PROFILE = "isolated-request-walk-7-8"
SLOT = "walk"
DIRECTIONS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
EXTRA = {"start", "stand", "facing", "steps", "warps", "walk_sha256"}
# Bind this save profile to one ordered chain, including the entry and the zero-step receipt.
PRIMARY_SHA = "80a2724f14dcd7d48de449b0d2a1277b5c8244b1e14ea621e72a37e36bc07dea"


@dataclass(frozen=True, slots=True)
class _Visit:
    index: int
    site: Site
    effect: seq._Leg
    start: MapPosition
    stand: MapPosition
    facing: int
    steps: int
    warps: tuple[int, ...]
    digest: str


def _faces(stand, facing, site):
    return (type(facing) is int and 0 <= facing < 8 and stand.floor_id == site.floor
            and (site.x - stand.x, site.y - stand.y) == DIRECTIONS[facing])


def _bind(rows):
    require(type(rows) is tuple and len(rows) == 5 and all(type(r) is dict and EXTRA <= r.keys() for r in rows),
            "walk coverage")
    dialogue = tuple({k: v for k, v in r.items() if k not in EXTRA} for r in rows)
    legs = routes._bind("transfer", dialogue)
    visits = []
    for i, (leg, row) in enumerate(zip(legs, rows, strict=True)):
        require(all(type(row[k]) is tuple and len(row[k]) == 3
                    and all(type(v) is int and v >= 0 for v in row[k]) for k in ("start", "stand"))
                and type(row["steps"]) is int and type(row["warps"]) is tuple
                and all(type(n) is int and n >= 0 for n in row["warps"])
                and type(row["walk_sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["walk_sha256"]),
                "walk metadata")
        start, stand = MapPosition(*row["start"]), MapPosition(*row["stand"])
        require(_faces(stand, row["facing"], leg.site) and row["facing"] == (1, 1, 3, 3, 0)[i]
                and row["steps"] == (50, 160, 89, 0, 237)[i] and len(row["warps"]) == (0, 3, 2, 0, 5)[i]
                and (not i or start == visits[-1].stand) and (start == stand) == (i == 3),
                "walk discontinuity")
        effect = seq._Leg(row["path"], leg.event, leg.ordinal, leg.before, leg.after,
                          tuple(enumerate(leg.before.ids, 5)), tuple(enumerate(leg.after.ids, 5)),
                          row["headers"], row["replies"], leg.commit_index)
        visits.append(_Visit(i, leg.site, effect, start, stand, row["facing"], row["steps"],
                             row["warps"], row["walk_sha256"]))
    require(len({v.digest for v in visits}) == 5 and len({w for v in visits for w in v.warps}) == 10
            and visits[0].start.floor_id == visits[0].site.floor and visits[2].site == visits[3].site
            and visits[0].site == visits[-1].site and visits[0].stand != visits[-1].stand, "walk scope")
    require(digest(rows) == PRIMARY_SHA, "unverified walk chain")
    return tuple(visits)


@cache
def _visits():
    from tools.stoneage_quest_request_walk import replay_walk
    return _bind(replay_walk())


def _image(state, slots, arrival):
    # The initial entry has neither a witnessed facing nor an arrival receipt.
    draft = seq._fixture("walk", state, slots)
    session = draft.session
    point = _visits()[0].start
    if arrival is not None:
        point = arrival.stand
        player = session.player_state
        player.character = PlayerState({**player.character.fields,
                                        "facing": arrival.facing, "walk_sha256": arrival.digest})
    session = replace(session, world_profile=PROFILE, player_position=point)
    return replace(draft, session=session, occupancy=routes._actors("transfer"))


def _start(visit):
    previous = _visits()[visit.index-1] if visit.index else None
    return _image(visit.effect.before, visit.effect.slots, previous)


def _at(visit, *, done=False):
    effect = visit.effect
    return (_image(effect.after, effect.post_slots, visit) if done
            else _image(effect.before, effect.slots, visit))


def _local(snapshot, visit):
    session = snapshot.session
    position = session.player_position
    fields = session.player_state.character.fields
    if (position != visit.stand or fields.get("walk_sha256") != visit.digest
            or fields.get("facing") != visit.facing or not _faces(position, fields.get("facing"), visit.site)):
        return False
    registry = restore_local_runtime_occupancy_registry(delta=snapshot.occupancy, initial_occupancy=None)
    targets = registry.query(occupancy._position(visit.site)).objects
    return (not registry.query(position).objects and len(targets) == 1 and targets[0].kind == CHARACTER
            and targets[0].object_id == occupancy._object_id(visit.site) and targets[0].provenance == visit.site.block_sha)


def _decode(payload):
    return decode_local_runtime_save(payload, expected_contract_id=base.CONTRACT, expected_world_profile=PROFILE)


def _travel(snapshot, visit):
    player = clone_transaction_state(snapshot.session.player_state)
    player.character = PlayerState({**player.character.fields, "walk_sha256": visit.digest, "facing": visit.facing})
    return replace(snapshot, session=replace(snapshot.session, player_position=visit.stand, player_state=player))


class _Trial:
    """A movement receipt and a dialogue are committed separately, even at the same tile."""
    __slots__ = ("__dir", "__store", "__last", "__snapshot", "__page")

    def __init__(self):
        self.__last = encode_local_runtime_save(_start(_visits()[0]))
        self.__dir = TemporaryDirectory(prefix="quest-walk-")
        try:
            self.__store = LocalFilesystemPersistenceStore(Path(self.__dir.name))
            require(self.store.load(SLOT) is None, "occupied walk slot")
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
        self.__snapshot = _decode(self.store.load(SLOT))

    def clean(self):
        return encode_local_runtime_save(self.snapshot) == self.__last == self.store.load(SLOT)

    def __publish(self, candidate, expected):
        payload = encode_local_runtime_save(candidate)
        restored = _decode(payload)
        if restored != expected or payload != encode_local_runtime_save(expected) or not self.clean():
            return False
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial walk write")
            return False
        self.__snapshot, self.__last = restored, payload
        return True

    def walk(self, key, digest):
        self.__page = None
        if type(digest) is not str or not self.clean():
            return False
        visit = next((v for v in _visits() if routes._identical(key, v.site.key) and digest == v.digest), None)
        if (visit is None or self.snapshot.session.player_position != visit.start
                or self.snapshot != _start(visit)):
            return False
        draft = _travel(self.snapshot, visit)
        return _local(draft, visit) and self.__publish(draft, _at(visit))

    def open(self, key):
        self.__page = None
        if not self.clean():
            return "stale"
        for visit in _visits():
            if routes._identical(key, visit.site.key) and _local(self.snapshot, visit):
                if self.snapshot == _at(visit):
                    self.__page = seq._Page(visit.effect, 0)
                    return self.__page
                if visit is _visits()[-1] and self.snapshot == _at(visit, done=True):
                    return "complete"
        return "held"

    def respond(self, key, token, button, *, fault=None):
        page, self.__page = self.__page, None
        if page is None or token is not page or type(button) is not int or not self.clean():
            return "stale"
        visit = next(v for v in _visits() if v.effect is page.leg)
        leg, i = page.leg, page.index
        if (not routes._identical(key, visit.site.key) or not _local(self.snapshot, visit)
                or self.snapshot != _at(visit, done=i > leg.commit_index)):
            return "stale"
        if i == 0 and button == 8:
            return "cancelled"
        if button != leg.replies[i]:
            return "invalid_response"
        if i == leg.commit_index:
            require(fault is None or (type(fault) is str and (fault == "prepublish"
                    or (leg.incoming and fault in ("factory", "insert")))), "walk fault")
            draft = seq._stage(self.snapshot, leg, fault)
            if fault:
                slots = tuple(pair for pair in leg.post_slots if fault == "prepublish" or pair not in leg.incoming)
                state = replace(leg.after, ids=tuple(n for _, n in slots))
                require(draft == _image(state, slots, visit), "wrong failed walk draft")
                return "aborted" if self.clean() else "stale"
            if not self.__publish(draft, _at(visit, done=True)):
                return "rejected"
        if i == 0:
            self.__page = seq._Page(leg, 1)
            return self.__page
        return "committed" if leg.commit_index == 1 else "closed"


def _ready(trial, visit):
    key, leg = visit.site.key, visit.effect
    page = trial.open(key)
    require(isinstance(page, seq._Page) and page.leg is leg, "wrong interaction")
    if leg.commit_index:
        page = trial.respond(key, page, 4)
        require(isinstance(page, seq._Page) and page.index == 1 and trial.snapshot == _at(visit)
                and trial.clean(), "premature delivery")
    return page, leg.replies[leg.commit_index]


def _exercise(trial, visit, failures):
    key, proof = visit.site.key, visit.digest
    changed = ("0" if proof[0] != "0" else "1") + proof[1:]
    require(trial.snapshot == _start(visit) and trial.open(key) == "held"
            and not trial.walk(key, changed) and trial.clean(), "premature arrival")
    require(trial.walk(key, proof), "walk rejected")
    trial.reload()
    require(trial.snapshot == _at(visit) and _local(trial.snapshot, visit) and not trial.walk(key, proof),
            "arrival reload or duplicate")
    old = replace(trial.snapshot.session, player_position=base._adjacent(visit.site))
    require(not _local(replace(trial.snapshot, session=old), visit), "accepted previous east fixture")
    arrived = trial.store.load(SLOT)
    require(trial.respond(key, trial.open(key), 8) == "cancelled" and trial.clean(), "unsafe decline")
    page, button = _ready(trial, visit)
    trial.reload()
    require(trial.respond(key, page, button) == "stale", "old page after reload")
    for field in ("walk_sha256", "facing"):
        page, button = _ready(trial, visit)
        player = trial.snapshot.session.player_state
        wrong = changed if field == "walk_sha256" else (visit.facing + 1) % 8
        player.character = PlayerState({**player.character.fields, field: wrong})
        require(trial.respond(key, page, button) == "stale", "modified arrival")
        trial.reload()
        require(trial.store.load(SLOT) == arrived, "lost arrival")
    for fault in (("factory", "insert", "prepublish") if visit.effect.incoming else ("prepublish",)):
        page, button = _ready(trial, visit)
        require(trial.respond(key, page, button, fault=fault) == "aborted" and trial.clean()
                and trial.respond(key, page, button) == "stale", "unsafe walk failure")
        trial.reload()
        require(trial.snapshot == _at(visit) and trial.store.load(SLOT) == arrived, "walk rollback")
        failures[fault] += 1
    page, button = _ready(trial, visit)
    result = trial.respond(key, page, button)
    require(trial.snapshot == _at(visit, done=True) and trial.clean(), "wrong commit point")
    if visit.effect.commit_index == 0:
        require(isinstance(result, seq._Page) and trial.respond(key, result, 1) == "closed", "receipt effect")
    else:
        require(result == "committed", "missing delivery")
    require(trial.respond(key, page, button) == "stale", "duplicate interaction")
    trial.reload()
    require(trial.snapshot == _at(visit, done=True) and trial.clean(), "failed interaction reload")


def lab_report():
    visits, failures = _visits(), Counter()
    with _Trial() as trial:
        for visit in visits:
            _exercise(trial, visit, failures)
        require(trial.open(visits[-1].site.key) == "complete"
                and not any(trial.walk(v.site.key, v.digest) for v in visits), "repeated route")
    n = len(visits)
    return dict(schema="stoneage.quest.request.walk-lab.r1", steps=sum(v.steps for v in visits),
                warps=sum(len(v.warps) for v in visits), distinct_stands=len({v.stand for v in visits}),
                zero_step=sum(v.steps == 0 for v in visits), arrivals_reopened=n, dialogues_reopened=n,
                cancelled=n, east_fixtures_rejected=n, modified_receipts_rejected=2*n, rollback_retried=dict(failures),
                limits=dict(input_2414_supplied=True, aggregate_position_updates=True,
                            live_actor_verified=False, per_tile_runtime=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
