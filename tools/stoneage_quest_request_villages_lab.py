"""Local event 3/5 saves using two directed static movement receipts.

The default slot starts at a measured adjacent cell. Separate hometown slots
stop on floor 100. No per-tile runtime, live presence, abandonment or player save.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_lab as base
from tools import stoneage_quest_request_walk_lab as walk
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
from tools.stoneage_local_runtime_save import (
    LocalRuntimeSaveSnapshot, decode_local_runtime_save, encode_local_runtime_save as encode,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import Site, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_routes_lab import _identical
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

PROFILE = "isolated-villages-3-5"
SLOT = "villages"
PLACEMENTS = ((911, 892), (900, 908))
ROUTE_SHA = "ac1ef9d459c592bb81096e44b39a73e2f1987ba0a6ecafc89352117ea569d543"


@dataclass(frozen=True, slots=True)
class _Stop:
    site: Site
    stand: MapPosition
    facing: int
    digest: str | None = None
    steps: int = 0
    placements: tuple = ()


def _bind(rows):
    require(type(rows) is list and len(rows) == 2 and digest(rows) == ROUTE_SHA, "village evidence")
    first, delivery, next_request, last = base._chain()
    require(first.site == last.site and delivery.site == next_request.site
            and delivery.after == next_request.before, "different actor or event seam")
    current = _Stop(first.site, MapPosition(*rows[0]["start"]), rows[0]["facing_start"])
    stops = [current]
    for row, ids, step in zip(rows, PLACEMENTS, (delivery, last), strict=True):
        target = _Stop(step.site, MapPosition(*row["stand"]), row["facing"], row["walk_sha256"],
                       row["steps"], tuple(row["placements"]))
        require(MapPosition(*row["start"]) == current.stand and row["facing_start"] == current.facing
                and walk._faces(current.stand, current.facing, current.site)
                and walk._faces(target.stand, target.facing, target.site)
                and current.facing == target.facing == 6 and target.placements == ids
                and target.steps == 409 and target.digest != current.digest,
                "wrong village direction")
        stops.append(target)
        current = target
    require(stops[0].stand == stops[2].stand, "unmatched village return")
    return stops[0], stops[1], stops[1], stops[2]


@cache
def _stops():
    from tools.stoneage_quest_request_villages import source_scope
    return _bind(source_scope()["routes"])


def _image(state, stop):
    bag = {InventorySlot(i): InventoryItem(InventorySlot(i), ItemTemplateId(item), {"fixture": base.CONTRACT})
           for i, item in enumerate(state.ids)}
    fields = dict(level=1, gold=99, field17=20, facing=stop.facing)
    if stop.digest is not None:
        fields["walk_sha256"] = stop.digest
    player = PersistentPlayerState(PlayerState(fields), bag)
    session = LocalRuntimeSessionState(base.CONTRACT, PROFILE, 1, stop.stand, player, base._flags(state))
    return LocalRuntimeSaveSnapshot(session, base._population())


def _decode(data):
    return decode_local_runtime_save(data, expected_contract_id=base.CONTRACT, expected_world_profile=PROFILE)


@dataclass(frozen=True, slots=True)
class _Approach:
    birth: int
    start: MapPosition
    landing: MapPosition
    steps: int
    placements: tuple
    proof: str

    @property
    def profile(self):
        return f"{PROFILE}-birth-{self.birth}"


APPROACH_SHA = "97ea213c3da7187cd7b77e7b5295bc91b792f1679ab375317114ce8b206d8f75"


def _bind_approaches(rows):
    fields = ("birth", "start", "landing", "steps", "placements", "walk_sha256", "reached_station")
    require(type(rows) is list and len(rows) == 2 and all(type(r) is dict for r in rows)
            and digest([[r.get(k) for k in fields] for r in rows]) == APPROACH_SHA, "hometown evidence")
    expected = {1: ([1006, 15, 22], [100, 706, 488], 74, [4054, 861]),
                2: ([2006, 20, 16], [100, 79, 614], 35, [4184, 870])}
    result = {}
    for row in rows:
        birth = row["birth"]
        start, end, steps, ids = expected[birth]
        require(row["reached_station"] is False and row["start"] == start and row["landing"] == end
                and row["steps"] == steps and row["placements"] == ids, "unwitnessed hometown extension")
        result[birth] = _Approach(birth, MapPosition(*start), MapPosition(*end), steps,
                                  tuple(ids), row["walk_sha256"])
    require(result.keys() == expected.keys() and result[1].proof != result[2].proof, "duplicate arrival")
    return result


@cache
def _approaches():
    from tools.stoneage_quest_request_hometown import source_scope
    return _bind_approaches(source_scope()["approaches"])


def _birth_image(route, *, landed=False):
    fields = dict(level=1, gold=99, field17=20)
    if landed:
        fields["walk_sha256"] = route.proof
    player = PersistentPlayerState(PlayerState(fields), {})
    session = LocalRuntimeSessionState(base.CONTRACT, route.profile, route.birth,
                                       route.landing if landed else route.start, player, base._flags(base.STATES[0]))
    return LocalRuntimeSaveSnapshot(session, base._population())


class _Trial:
    def __init__(self, *, birth=None):
        require(birth is None or (type(birth) is int and birth in (1, 2)), "unsupported hometown")
        self._route = None if birth is None else _approaches()[birth]
        self._last = encode(_image(base.STATES[0], _stops()[0]) if self._route is None else _birth_image(self._route))
        self._dir = TemporaryDirectory(prefix="quest-villages-")
        try:
            self.store = LocalFilesystemPersistenceStore(Path(self._dir.name))
            require(self.store.load(SLOT) is None, "occupied village slot")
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

    def _restore(self, payload):
        route = self._route
        if route is None:
            return _decode(payload)
        restored = decode_local_runtime_save(payload, expected_contract_id=base.CONTRACT,
                                             expected_world_profile=route.profile)
        require(restored.session.hometown_ordinal == route.birth and
                payload in (encode(_birth_image(route)), encode(_birth_image(route, landed=True))),
                "outside measured hometown states")
        return restored

    def reload(self):
        self._pending = None
        self.snapshot = self._restore(self.store.load(SLOT))

    def clean(self):
        return encode(self.snapshot) == self._last == self.store.load(SLOT)

    def _publish(self, draft, expected):
        payload = encode(draft)
        if payload != encode(expected) or not self.clean():
            return False
        restored = self._restore(payload)
        try:
            save_verified(self.store, SLOT, payload)
        except OSError:
            require(self.clean(), "partial village write")
            return False
        self.snapshot, self._last = restored, payload
        return True

    def arrive(self, birth, placements, proof):
        self._pending = None
        route = self._route
        if (route is None or not _identical((birth, placements, proof), (route.birth, route.placements, route.proof))
                or not self.clean() or self.snapshot != _birth_image(route)):
            return False
        session = self.snapshot.session
        player = clone_transaction_state(session.player_state)
        player.character = PlayerState({**player.character.fields, "walk_sha256": proof})
        moved = replace(session, player_state=player, player_position=route.landing)
        return self._publish(replace(self.snapshot, session=moved), _birth_image(route, landed=True))

    def travel(self, key, placements, proof):
        self._pending = None
        if self._route is not None or type(proof) is not str or not self.clean():
            return False
        for i in (1, 3):
            source, target = _stops()[i-1:i+1]
            if not _identical((key, placements, proof), (target.site.key, target.placements, target.digest)):
                continue
            state = base._chain()[i].before
            if self.snapshot != _image(state, source) or not walk._local(self.snapshot, source):
                return False
            moved = walk._travel(self.snapshot, target)
            return walk._local(moved, target) and self._publish(moved, _image(state, target))
        return False

    def open(self, key):
        self._pending = None
        site = base._lookup(key)
        if site is None or not self.clean():
            return "stale"
        if self._route is not None:
            return "held"
        for step, stop in zip(base._chain(), _stops(), strict=True):
            if site == step.site and walk._local(self.snapshot, stop) and self.snapshot == _image(step.before, stop):
                self._pending = base._Prompt(step, step.header)
                return self._pending
        last = _stops()[-1]
        if site == last.site and self.snapshot == _image(base.STATES[-1], last):
            return "complete"
        return "held"

    def respond(self, key, token, button, *, fault=None):
        prompt, self._pending = self._pending, None
        if (prompt is None or token is not prompt or type(button) is not int
                or base._lookup(key) != prompt.step.site or not self.clean()):
            return "stale"
        step = prompt.step
        stop = _stops()[base._chain().index(step)]
        expected = step.after if prompt.header == base.RECEIPT else step.before
        if not walk._local(self.snapshot, stop) or self.snapshot != _image(expected, stop):
            return "stale"
        if prompt.header == base.RECEIPT:
            return "closed" if button == 1 else "invalid_response"
        if prompt.header == step.header and button == 8:
            return "cancelled"
        if button != (1 if prompt.header == base.CONFIRM else 4):
            return "invalid_response"
        if prompt.header == base.ACCEPT:
            self._pending = base._Prompt(step, base.CONFIRM)
            return self._pending
        require(fault is None or (step.after.ids and type(fault) is str and fault in ("factory", "insert")),
                "invalid village fault")
        draft = base._stage(self.snapshot, step, fault)
        if fault:
            require(draft == _image(replace(step.after, ids=()), stop), "wrong failed draft")
            return "aborted" if self.clean() else "stale"
        if not self._publish(draft, _image(step.after, stop)):
            return "rejected"
        if step.header == base.REQUEST:
            self._pending = base._Prompt(step, base.RECEIPT)
            return self._pending
        return "committed"


def _ready(trial, step):
    token = base._first(trial, step)
    if step.header == base.REQUEST:
        return token, 4
    before = trial.store.load(SLOT)
    confirm = trial.respond(step.site.key, token, 4)
    require(isinstance(confirm, base._Prompt) and confirm.header == base.CONFIRM and trial.clean()
            and trial.store.load(SLOT) == before, "premature delivery")
    return confirm, 1


def _trip(stop):
    return stop.site.key, stop.placements, stop.digest


def lab_report():
    stops, failures = _stops(), Counter()
    with _Trial() as trial:
        for i, (step, stop) in enumerate(zip(base._chain(), stops, strict=True)):
            key = step.site.key
            if i in (1, 3):
                require(trial.open(key) == "held" and not trial.travel(*_trip(stops[4-i]))
                        and trial.travel(*_trip(stop)), "village direction")
                trial.reload()
                require(not trial.travel(*_trip(stop)) and trial.clean(), "reused village receipt")
            require(trial.snapshot == _image(step.before, stop), "arrival state")
            require(trial.respond(key, base._first(trial, step), 8) == "cancelled", "unsafe cancel")
            page, button = _ready(trial, step)
            trial.reload()
            require(trial.respond(key, page, button) == "stale", "old prompt")
            if step.after.ids:
                for fault in ("factory", "insert"):
                    page, button = _ready(trial, step)
                    require(trial.respond(key, page, button, fault=fault) == "aborted"
                            and trial.respond(key, page, button) == "stale", "unsafe grant failure")
                    trial.reload()
                    require(trial.clean() and trial.snapshot == _image(step.before, stop), "failed rollback")
                    failures[fault] += 1
            page, button = _ready(trial, step)
            result = trial.respond(key, page, button)
            if step.header == base.REQUEST:
                result = trial.respond(key, result, 1)
            require(result == ("closed" if step.header == base.REQUEST else "committed")
                    and trial.respond(key, page, button) == "stale", "repeated callback")
            trial.reload()
            require(trial.clean() and trial.snapshot == _image(step.after, stop), "failed village reload")
            if step.header == base.REQUEST:
                require(trial.open(key) == "held", "repeat request or abandon")
        require(trial.open(stops[-1].site.key) == "complete", "missing completion")
        player = trial.snapshot.session.player_state
        fields = player.character.fields
        terminal = dict(level=fields["level"], gold=fields["gold"], field17=fields["field17"],
                        now=list(step.after.now), end=list(step.after.end),
                        slots=[[s.value + 5, item.template_id.value] for s, item in sorted(player.inventory.items())])
    return dict(schema="stoneage.quest.request.villages-lab.r1", steps=sum(stops[i].steps for i in (1, 3)),
                journeys_reopened=2, same_stand_reopens=1, dialogues_reopened=4, cancelled=4,
                stale_after_reload=4, rollback_retried=dict(failures),
                terminal=terminal,
                limits=dict(aggregate_moves=True, actual_presence=False, live_route=False,
                            native_rollback=False, abandon_enabled=False, player_write=False))


def hometown_report():
    """No link from the two floor-100 landings to the adjacent village fixture."""
    cases = []
    station = _stops()[0]
    for birth, route in _approaches().items():
        other = _approaches()[3 - birth]
        with _Trial(birth=birth) as trial:
            args = birth, route.placements, route.proof
            require(trial.open(station.site.key) == "held" and
                    not trial.arrive(birth, route.placements, other.proof) and trial.arrive(*args), "arrival")
            trial.reload()
            saved = trial.store.load(SLOT)
            require(trial.snapshot == _birth_image(route, landed=True) and not trial.arrive(*args)
                    and not trial.travel(station.site.key, route.placements + (908,), route.proof)
                    and trial.open(station.site.key) == "held", "unverified station access")
            trial.reload()
            require(trial.clean() and trial.store.load(SLOT) == saved, "modified blocked arrival")
            cases.append(dict(birth=birth, steps=route.steps, placements=list(route.placements),
                              landing=[route.landing.floor_id, route.landing.x, route.landing.y],
                              reached_station=False, items=[], now=[], end=[]))
    return dict(schema="stoneage.quest.request.hometown-lab.r1", cases=cases,
                arrivals_reopened=len(cases), station_held=len(cases), dialogues_committed=0,
                limits=dict(supplied_start=True, aggregate_moves=True, actual_presence=False,
                            live_route=False, player_write=False, official_spawn=False))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hometown", action="store_true", help="verify two held hometown arrivals only")
    run = hometown_report if parser.parse_args().hometown else lab_report
    print(json.dumps(run(), sort_keys=True, indent=1))
