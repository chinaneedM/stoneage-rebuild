"""Audit the two Poru centre projections, using only pinned public records.

A numeric window effect, visual reuse and a live interaction are separate
observations. Fabricated actors exist only in disposable save fixtures.
The sole positive control is a previously admitted, unrelated lab sample.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_exchange_lab as lab
from tools import stoneage_quest_exchange_remaining as prior
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_local_runtime_save import (
    build_local_runtime_occupancy_delta, encode_local_runtime_save, restore_local_runtime_occupancy_registry,
)
from tools.stoneage_map_collision_model import CHARACTER
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_outcomes import Outcome
from tools.stoneage_quest_exchange_sites import GENERATION, _load, audit_sites
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import InventorySlot, MapPosition

PINS = {
    "DEFAULT": "64208b9021a7c73d5f242a4e65d659385e38ff95",
    "REUSE": "c18392f8b546aafe109137b964a8807af3cfb503",
    "INTERACTIONS": "1cda642e8413ed5d3b0b7a635514aa1827e26ab9",
}
VISUAL = {prior.BOY: "QUALIFIED_TEMPORARY_ADDITION", prior.MARY: "REUSED_EXISTING_SEED"}
STABLE = {(prior.BOY, 0): 9, (prior.MARY, 0): 4, (prior.MARY, 1): 2}


@dataclass(frozen=True, slots=True)
class _Projection:
    """A centre inferred for a test. It never enters the fixed Site list."""
    key: tuple[str, int]
    file_sha: str
    block_sha: str
    floor: int
    x: int
    y: int
    raw_ordinal: int


@dataclass(frozen=True, slots=True)
class _Preview:
    path: str
    tag: str
    site: _Projection
    ids: tuple[int, ...]
    outcome: Outcome
    post: tuple[tuple[int, int], ...]


def _records():
    return {k: _load(f"STONEAGE-CHARACTER-NPC-GENERATION-{k}-CI-20261223.json", pin)["result"]
            for k, pin in PINS.items()}


def _centres(sections, generation, receipts):
    default, reuse, interactions = (receipts[k] for k in ("DEFAULT", "REUSE", "INTERACTIONS"))
    require(not default["native_default_proven"] and not default["native_loader_path_proven"]
            and not generation["native_loader_default_verified"] and not reuse["native_generation_verified"]
            and default["new_runtime_admissions"] == generation["new_runtime_admissions"]
            == reuse["production_admissions"] == interactions["new_live_interactions"] == 0,
            "generation evidence changed")
    result = {}
    for section in sections:
        path, ref = section["path"], section["center_only"]
        key = ref["key"]
        src, = [r for r in generation["source_rows"] if r["key"] == key]
        shown, = [r for r in reuse["rows"] if r["key"] == key]
        params, = [r for r in interactions["rows"] if r["key"] == key]
        point = ref["borncenter"][:2]
        require(not section["sites"] and ref["reason"] == "BORN_CENTER_ONLY_NO_BORNCORNER"
                and ref["borncenter"] == point + [1, 1] and src["birth_rect"] == point * 2
                and src["move_rect"] is None and ref["population_cap"] == src["population_cap"] == 1
                and ref["time"] is src["time_value"] is src["retained_time_projection"] is None
                and not src["time_field_occurrences"] and src["time_status"] == "MISSING"
                and src["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"], "generation fields")
        require(ref["block_sha256"] == src["block_sha256"] == params["block_sha256"]
                and src["role"] == params["role"] == shown["role"] == "ExChangeMan"
                and ref["floor"] == src["floor"] == params["floor"] == shown["floor"]
                and ref["graphic"] == src["graphic"] and ref["direction"] == src["direction"]
                and shown["point"] == point and shown["status"] == VISUAL[path]
                and params["argument_ref"] == path and params["argument_sha256"] == section["script_sha256"]
                and not params["callback_execution_verified"], "generation identity")
        centre = _Projection(tuple(key), ref["file_sha256"], ref["block_sha256"],
                             ref["floor"], *point, ref["raw_brace_ordinal"])
        require(result.setdefault(path, centre) == centre, "split centre")
    # The raw brace ordinal of mary12 must not index the normalized CREATE table.
    mary = result[prior.MARY]
    other = indexed(read(NPC)["create_rows"])[mary.key[0], mary.raw_ordinal]
    require(mary.key == ("poru/poru02.create", 15) and mary.raw_ordinal == 16
            and other[15][0][0] == "poru/mary13" and other[4] != mary.block_sha
            and (other[5], other[8]) == (5532, [30, 32, 1, 1]), "Mary ordinal alias")
    return result


@cache
def _sites():
    return audit_sites()


@cache
def _observations():
    data = prior.load_report()
    pairs = prior.verify(data)
    sources = prior.source_report()
    sections = [r for r in sources["sections"] if r["path"] in VISUAL]
    centres = _centres(sections, _load(GENERATION)["result"], _records())
    require(not any(s.path in VISUAL for s, _ in pairs), "unexpected Poru replay")
    for r in data["sections"]:
        if r["path"] in VISUAL:
            key = r["path"], r["ordinal"]
            require(not _sites()[key] and not r["sites"] and r["decision"] == "centre_only"
                    and r["replay_inputs"] == 0 and r["inserted_same_selection"] == STABLE[key],
                    "centre decision changed")
    observations, counts = [], Counter()
    for window in data["windows"]:
        path = window["path"]
        if path not in VISUAL:
            continue
        for inp, raw in zip(prior.vectors(path), window["rows"], strict=True):
            row = prior._fields(raw)
            ordinal, branch = row["selection"][0]
            if ordinal == -1:
                counts["no_match"] += 1
            elif inp.changed is not None:
                counts["selection_changed"] += 1
            elif row["grant"] == 0:
                counts["insert_failed"] += 1
            elif row["grant"] is None:
                counts["space_check"] += 1
            else:
                require(row["selection"] == [[ordinal, branch]] * 3 and row["grant"] == row["outer"] == 1
                        and not row["writes"] and row["gold"] == inp.gold == 99, "unstable preview")
                effect = Outcome(ordinal, branch, "accepted", tuple(row["cleared"]), tuple(row["requested"]),
                                 tuple(row["inserted"]), row["grant"], row["outer"])
                observations.append(_Preview(path, inp.tag, centres[path], inp.ids, effect,
                                             tuple(map(tuple, row["post"]))))
                counts["stable"] += 1
    require(Counter((o.path, o.outcome.ordinal) for o in observations) == STABLE
            and counts == dict(stable=15, no_match=2, selection_changed=2, insert_failed=3, space_check=1),
            "Poru observation coverage")
    return tuple(observations), tuple(sorted(counts.items()))


def _project(snapshot, case):
    """Reconstruct the numeric result on a detached bag, including untouched slots."""
    player = clone_transaction_state(snapshot.session.player_state)
    for physical in case.outcome.cleared:
        slot = InventorySlot(physical - 5)
        require(player.inventory.pop(slot).template_id.value == case.ids[slot.value], "wrong preview debit")
    for physical, item in zip(case.outcome.inserted, case.outcome.requested, strict=True):
        slot = InventorySlot(physical - 5)
        require(slot not in player.inventory and 0 <= slot.value < 15, "wrong preview credit")
        player.inventory[slot] = lab._unit(slot, item)
    post = tuple(sorted((slot.value + 5, item.template_id.value) for slot, item in player.inventory.items()))
    require(post == case.post, "numeric preview changed")
    return post


def _check(snapshot, case, key, ordinal):
    """Only an existing canonical sample can reach the positive fixture control."""
    site = case.site
    if (type(key) is not tuple or len(key) != 2 or type(key[0]) is not str or type(key[1]) is not int
            or key != site.key or type(ordinal) is not int or ordinal != case.outcome.ordinal):
        return "wrong_configuration"
    registry = restore_local_runtime_occupancy_registry(delta=snapshot.occupancy, initial_occupancy=None)
    actor = registry.objects.get(lab._object_id(site))
    if actor is None:
        return "absent"
    if actor.kind != CHARACTER or actor.provenance != site.block_sha:
        return "wrong_actor"
    if actor.position != lab._position(site):
        return "wrong_point"
    if registry.query(actor.position).objects != (actor,):
        return "overlap"
    if lab._inventory_ids(snapshot, site) != case.ids:
        return "wrong_context"
    if not any(s.key == key and s.file_sha == site.file_sha and s.block_sha == actor.provenance
               and lab._position(s) == actor.position for s in _sites().get((case.path, ordinal), ())):
        return "centre_only"
    if not any(case is sample and word == 0 for sample, word in prior.replay_candidates()):
        return "unverified_sample"
    return "isolated_control"


SCENARIOS = dict(empty="absent", copied_centre="centre_only", wrong_point="wrong_point",
                 wrong_floor="wrong_point", wrong_source="wrong_actor", item="wrong_actor",
                 overlap="overlap", remote="wrong_context", wrong_section="wrong_configuration",
                 other_config="wrong_configuration", vanished="absent")


def _snapshot(case, scenario):
    site = case.site
    key, ordinal = site.key, case.outcome.ordinal
    registry = RuntimeDynamicOccupancyRegistry()
    obj_id, point = lab._object_id(site), lab._position(site)
    other = next(o.site for o in _observations()[0] if o.path != case.path)
    if scenario != "empty":
        add = registry.register_item if scenario == "item" else registry.register_character
        add(object_id=obj_id, position=point, overable=False,
            provenance=other.block_sha if scenario == "wrong_source" else site.block_sha)

    def snapshot():
        delta = build_local_runtime_occupancy_delta(registry=registry, initial_occupancy=None)
        return lab._fixture(case, delta)

    if scenario == "wrong_point":
        registry.move(obj_id, MapPosition(site.floor, site.x, site.y + 1))
    elif scenario == "wrong_floor":
        registry.move(obj_id, MapPosition(other.floor, site.x, site.y))
    elif scenario == "overlap":
        registry.register_character(object_id="second", position=point, overable=False, provenance=other.block_sha)
    elif scenario == "wrong_section":
        ordinal = 1 - ordinal
    elif scenario == "other_config":
        key = other.key
    elif scenario == "raw_ordinal":
        key = (key[0], site.raw_ordinal)
    elif scenario == "vanished":
        require(_check(snapshot(), case, key, ordinal) == "centre_only", "premature eligibility")
        registry.remove(obj_id)
    state = snapshot()
    if scenario == "remote":
        pos = MapPosition(site.floor, site.x + 2, site.y)
        state = replace(state, session=replace(state.session, player_position=pos))
    return state, key, ordinal


def _reject(case, scenario, reason):
    state, key, ordinal = _snapshot(case, scenario)
    payload = encode_local_runtime_save(state)
    with TemporaryDirectory(prefix="quest-presence-") as folder:
        store = LocalFilesystemPersistenceStore(Path(folder))
        require(store.load(lab.SLOT) is None, "occupied fixture slot")
        store.save(lab.SLOT, payload)
        for _ in range(2):
            store = LocalFilesystemPersistenceStore(Path(folder))
            restored = lab._decode(store.load(lab.SLOT))
            require(_check(restored, case, key, ordinal) == reason, "unexpected presence decision")
            _project(restored, case)
            require(encode_local_runtime_save(restored) == payload == store.load(lab.SLOT),
                    "preview mutated fixture")


def _control():
    index, case = next((i, s) for i, (s, word) in enumerate(prior.replay_candidates())
                       if not word and s.path == "jaruga/event/20700_1" and s.ids == (2479,))
    key, ordinal = case.site.key, case.outcome.ordinal
    with lab.Trial.for_remaining(index) as trial:
        require(_check(trial.snapshot, case, key, ordinal) == "isolated_control", "missing positive control")
        last = trial.respond(key, trial.open(key), 4)
        require(isinstance(last, lab.Step) and last.phase == "last", "missing live prompt")
        missing = replace(trial.snapshot, occupancy=replace(trial.snapshot.occupancy, upserts=tuple(
            obj for obj in trial.snapshot.occupancy.upserts if obj.object_id != lab._object_id(case.site))))
        payload = encode_local_runtime_save(missing)
        trial.store.save(lab.SLOT, payload)
        require(trial.respond(key, last, 1) == "stale", "vanished actor accepted")
        trial.reload()
        require(_check(trial.snapshot, case, key, ordinal) == "absent" and trial.open(key) == "stale"
                and trial.store.load(lab.SLOT) == payload, "missing actor restored")
    with lab.Trial.for_remaining(index) as trial:
        require(lab._exercise(trial) == "replayed", "unrelated positive control failed")


def lab_report():
    observations, counts = _observations()
    trials = Counter()
    for case in observations:
        scenarios = dict(SCENARIOS)
        if case.site.key[1] != case.site.raw_ordinal:
            scenarios["raw_ordinal"] = "wrong_configuration"
        for scenario, reason in scenarios.items():
            _reject(case, scenario, reason)
            trials[scenario] += 1
    _control()
    return dict(schema="stoneage.quest.exchange.presence-lab.r1", previous_blob=prior.BLOB,
                visual=dict(VISUAL), time_status="MISSING", sections=len(STABLE), windows=dict(counts),
                rejected=trials.total(), rejected_after_reopen=trials.total(), by_scenario=dict(trials),
                unrelated_control=dict(vanished_rejected=1, replayed=1),
                limits=dict(native_generation_verified=False, live_presence_verified=False,
                            fixed_centres=False, poru_commits=0, promoted_sections=0, player_write=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True, indent=1))
