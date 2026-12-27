"""Check disposable 10202 landing snapshots against isolated numeric receipts.

The actor object is a test marker in an otherwise synthetic registry. No
returned character, journey, NPC, transaction, or live save participates.
Only a single occupant going to an empty target has a codec control.
"""
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tools import stoneage_quest_request_gate_landing as landing
from tools import stoneage_quest_request_gate_recheck as check
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_local_runtime_save import restore_local_runtime_occupancy_registry
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

SLOT = "gate-control"
ACTOR = "marker-1"
GOLD = 1000000
IDS = (*check.service.PRESENT, 2427, 2422)


@dataclass(frozen=True, slots=True)
class _Control:
    birth: int
    gate: int
    mode: str
    start: tuple
    target: tuple
    facing: int

    @property
    def profile(self):
        return f"isolated-gate-{self.gate}-{self.birth}-{self.mode}"


def _same(a, b):
    if type(a) is not type(b):
        return False
    if type(b) is dict:
        return a.keys() == b.keys() and all(_same(a[k], v) for k, v in b.items())
    if type(b) is list:
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _bind(dialogue, results):
    gates = dialogue["gates"]
    require(digest(gates) == check.OBS and not any(dialogue["limits"].values())
            and check.HELD == tuple(enumerate(IDS, 5)), "unverified dialogue")
    expected = landing._expected()
    require(digest(expected) == landing.OBS and _same(results, expected["rows"]), "changed landing scope")
    bound = {}
    for row in results:
        origin, k, mode = (row[key] for key in ("birth", "gate", "mode"))
        site = gates[k]
        contact, = [r for r in site["rows"] if r["birth"] == origin]
        start, end = tuple(contact["position"]), tuple(contact["requested_target"])
        require(contact["case"] == "unchanged" and contact["status"] == "consistent_control"
                and (contact["button"], contact["distance"], contact["pass_check"], contact["slot_reads"])
                == (4, 1, 1, len(IDS)) and contact["facing"] == 2
                and tuple(site["source"]) == (start[0], start[1]+1, start[2])
                and row["start"] == list(start) and row["target"] == site["target"] == list(end)
                and start != end and (origin, k, mode) not in bound, "dialogue mismatch")
        bound[origin, k, mode] = _Control(origin, k, mode, start, end, contact["facing"])
    require(set(bound) == {(i, k, m) for i in (3, 4) for k in (0, 1) for m in landing.LISTS}
            and len(bound) == 28, "missing landing control")
    return bound


def _delta(registry):
    return seq.build_local_runtime_occupancy_delta(registry=registry, initial_occupancy=None)


def _registry(snapshot):
    return restore_local_runtime_occupancy_registry(delta=snapshot.occupancy, initial_occupancy=None)


def _fixture(control, *, landed=False):
    require(not landed or control.mode == "single", "no independent landing codec")
    snapshot = seq._fixture(control.profile, seq.Start(IDS, field17=60), check.HELD, gold=GOLD)
    player = snapshot.session.player_state
    player.character = seq.PlayerState({**player.character.fields, "facing": control.facing})
    session = replace(snapshot.session, hometown_ordinal=control.birth,
                      player_position=seq.MapPosition(*(control.target if landed else control.start)))
    registry = seq.RuntimeDynamicOccupancyRegistry()
    chains = ([], [1]) if landed else landing.LISTS[control.mode]
    for point, ids in zip((control.start, control.target), chains, strict=True):
        for n in ids:
            registry.register_character(object_id=f"marker-{n}", position=seq.MapPosition(*point),
                                        overable=False, provenance=control.profile)
    return replace(snapshot, session=session, occupancy=_delta(registry))


def _stage(snapshot, row):
    registry = _registry(snapshot)
    registry.move(ACTOR, seq.MapPosition(*row["obj"]))
    player = seq.clone_transaction_state(snapshot.session.player_state)
    session = replace(snapshot.session, player_position=seq.MapPosition(*row["actor"]), player_state=player)
    return replace(snapshot, session=session, occupancy=_delta(registry))


def _try(store, control, row):
    original = seq.encode_local_runtime_save(_fixture(control))
    try:
        raw = store.load(SLOT)
        if raw != original:
            return "stale"
        snapshot = seq._decode(control.profile, raw)
    except (OSError, ValueError):
        return "read_failed"
    registry = _registry(snapshot)
    source = registry.query(seq.MapPosition(*control.start)).object_ids
    target = registry.query(seq.MapPosition(*control.target)).object_ids
    if ACTOR not in source:
        return "source_missing"
    if target:
        return "occupied"
    if source != (ACTOR,) or control.mode != "single":
        return "other_layout"
    goal = list(control.target)
    expected = dict(birth=control.birth, gate=control.gate, mode="single", start=list(control.start),
                    target=goal, actor=goal, obj=goal, warp=1, moved=1, flag12=1,
                    source_chain=[], target_chain=[1])
    if not _same(row, expected):
        return "unverified"
    try:
        payload = seq.encode_local_runtime_save(_stage(snapshot, row))
        end = _fixture(control, landed=True)
        if (seq.encode_local_runtime_save(snapshot) != original or payload != seq.encode_local_runtime_save(end)
                or seq._decode(control.profile, payload) != end):
            return "draft_mismatch"
        if store.load(SLOT) != original:
            return "stale"
    except (OSError, ValueError):
        return "read_failed"
    try:
        save_verified(store, SLOT, payload)
    except OSError:
        return "write_failed"
    return "control_saved"


def _variants(snapshot, control):
    session = snapshot.session
    yield replace(snapshot, session=replace(session, hometown_ordinal=7-control.birth))
    yield replace(snapshot, session=replace(session, player_position=seq.MapPosition(*control.target)))
    for field, value in (("gold", GOLD-1), ("facing", 6)):
        player = seq.clone_transaction_state(session.player_state)
        player.character = seq.PlayerState({**player.character.fields, field: value})
        yield replace(snapshot, session=replace(session, player_state=player))
    player = seq.clone_transaction_state(session.player_state)
    del player.inventory[seq._slot(12)]
    yield replace(snapshot, session=replace(session, player_state=player))
    registry = _registry(snapshot)
    registry.remove(ACTOR)
    yield replace(snapshot, occupancy=_delta(registry))
    registry = _registry(snapshot)
    registry.register_character(object_id="other", position=seq.MapPosition(*control.target),
                                overable=False, provenance=control.profile)
    yield replace(snapshot, occupancy=_delta(registry))


def _faults(store, control, row, original):
    checks = Counter()
    for label, values in (("first_read", [OSError()]), ("second_read", [original, OSError()]),
                          ("missing", [None]), ("changed_before_save", [original, original+" "])):
        trial = Mock(wraps=store)
        trial.load.side_effect = values
        result = _try(trial, control, row)
        require(result == ("read_failed" if label.endswith("read") else "stale")
                and not trial.save.called and store.load(SLOT) == original, "unsafe load")
        checks[label] += 1
    for changed in _variants(seq._decode(control.profile, original), control):
        payload = seq.encode_local_runtime_save(changed)
        store.save(SLOT, payload)
        require(payload != original and _try(store, control, row) == "stale"
                and store.load(SLOT) == payload, "edited snapshot overwritten")
        checks["changed_snapshot"] += 1
    store.save(SLOT, original)
    failing = Mock(wraps=store)
    failing.save.side_effect = OSError("isolated save fault")
    require(_try(failing, control, row) == "write_failed" and failing.save.call_count == 1
            and store.load(SLOT) == original, "write fault changed control")
    checks["write_failed"] += 1
    for key, value in (("target_chain", []), ("actor", row["start"]), ("obj", row["start"]), ("moved", 0),
                       ("flag12", 0), ("gate", 1-control.gate), ("birth", 7-control.birth)):
        require(_try(store, control, dict(row, **{key: value})) == "unverified"
                and store.load(SLOT) == original, "changed result persisted")
        checks["changed_result"] += 1
    return checks


def _exercise(control, row):
    with TemporaryDirectory(prefix="isolated-gate-") as directory:
        store = seq.LocalFilesystemPersistenceStore(Path(directory))
        original = seq.encode_local_runtime_save(_fixture(control))
        store.save(SLOT, original)
        checks = _faults(store, control, row, original) if control.mode == "single" else Counter()
        result = _try(store, control, row)
        fresh = seq.LocalFilesystemPersistenceStore(Path(directory))
        data = fresh.load(SLOT)
        landed = control.mode == "single"
        require((result == "control_saved") == landed and data == seq.encode_local_runtime_save(
                _fixture(control, landed=landed)), "changed disposable save")
        restored = seq._decode(control.profile, data)
        if landed:
            require(_try(fresh, control, row) == "stale" and fresh.load(SLOT) == data,
                    "repeated control changed position")
            checks["repeat"] += 1
            registry = _registry(restored)
            require(not registry.query(seq.MapPosition(*control.start)).object_ids
                    and registry.query(restored.session.player_position).object_ids == (ACTOR,),
                    "orphaned marker")
        session = restored.session
        player = session.player_state
        require(session.hometown_ordinal == control.birth and session.player_position == seq.MapPosition(
                *(control.target if landed else control.start)) and session.world_flags == seq.KEEP | seq.base._flags(seq.Start())
                and player.character.fields == dict(level=1, field17=60, gold=GOLD, facing=control.facing)
                and len(player.inventory) == len(IDS) and all(player.inventory[seq._slot(k)].template_id.value == n
                                                           for k, n in check.HELD), "role drift")
        return result, checks


def report():
    evidence = landing.report()
    require(not any(evidence["limits"].values()) and evidence["observations_sha256"] == landing.OBS
            and digest({k: evidence[k] for k in ("rows", "pairs", "rejected")}) == landing.OBS
            and evidence["same_actor_bytes_for"] == ["single", "empty_source"], "different codec evidence")
    rows = evidence["rows"]
    bindings = _bind(check.report(), rows)
    counts, faults = Counter(), Counter()
    for row in rows:
        control = bindings[row["birth"], row["gate"], row["mode"]]
        result, checks = _exercise(control, row)
        counts[result] += 1
        faults.update(checks)
    require(counts == dict(control_saved=4, occupied=4, source_missing=8, other_layout=12),
            "unexpected guard decisions")
    return dict(schema="stoneage.quest.request-gate-guard.r1", landing_sha256=landing.OBS,
                dialogue_sha256=check.OBS, disposable_controls=counts, rejected_controls=faults,
                reopened=len(rows), births=[3, 4], tested_gates=2, held=check.HELD, gold=GOLD,
                limits=dict(real_character=False, player_write=False, live_occupancy=False,
                            service_executed=False, actual_journey=False, returned_profile=False,
                            production_access=False, native_rollback=False))


if __name__ == "__main__":
    print(serialize(report()))
