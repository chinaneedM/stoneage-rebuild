"""Check the floor 100 crossing against retained generation evidence.

The sample covers held CREATE records. A visual trial or a successful
synthetic timer check cannot decide whether the crossing is occupied.
"""
import json

from tools import stoneage_quest_exchange_pending_birth as birth
from tools import stoneage_quest_request_crossing as crossing
from tools import stoneage_quest_request_hometown as hometown
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest


CONTROLS = {("100/sb_dpd.create", i): [344, 355 + i] for i in range(3)}
POINTS = {crossing.CREATE: [472, 297], **CONTROLS}
PAIRED = {crossing.CREATE, ("100/sb_dpd.create", 0)}


def _local(rows, keys):
    selected = [r for r in rows if r["floor"] == 100 and r["role"] == "NPCEnemy"]
    require(len(selected) == len(keys) and {tuple(r["key"]) for r in selected} == keys,
            "floor 100 sample coverage")
    return {key: birth._row(rows, key) for key in keys}


def _references(source, reuse, interactions):
    enemies = [r for r in source["source_rows"] if r["role"] == "NPCEnemy"]
    require(len(enemies) == source["role_counts"]["NPCEnemy"] == 28
            and all(r["time_status"] == "MISSING" and r["time_value"] is None
                    and r["retained_time_projection"] is None and not r["time_field_occurrences"]
                    for r in enemies), "held enemy CREATE time")
    local = _local(source["source_rows"], POINTS.keys())
    visuals = _local(reuse["rows"], PAIRED)
    args = _local(interactions["rows"], PAIRED)
    for key, point in POINTS.items():
        row = local[key]
        require(row["birth_rect"] == point * 2 and row["move_rect"] == [-30, -30, 70, 70]
                and row["population_cap"] == row["retained_cap_projection"] == 1
                and row["cap_status"] == "POSITIVE" and len(row["cap_field_occurrences"]) == 1
                and row["cap_field_occurrences"][0]["numeric"] == 1
                and row["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"], "local generation fields")
        # Only one control has both joins in these four receipts.
        if key in PAIRED:
            visual, arg = visuals[key], args[key]
            require(visual["point"] == point and visual["status"] == "QUALIFIED_TEMPORARY_ADDITION"
                    and arg["block_sha256"] == row["block_sha256"]
                    and arg["argument_ref"] == key[0].removesuffix(".create") + ".arg"
                    and arg["disposition"] == "CP950_STRICT" and not arg["callback_execution_verified"],
                    "temporary reference or argument identity")
    return local, visuals, args


def _collect(guard, home, source, default, reuse, interactions):
    gate, _ = birth._gate(source, default, reuse)
    require(not any((source["new_runtime_admissions"], default["new_runtime_admissions"],
                     reuse["production_admissions"], interactions["new_live_interactions"]))
            and all(not r["combat_enabled"] and not r["quest_unlocked"]
                    for r in (source, default, reuse, interactions)), "reference-only receipts")
    local, visuals, args = _references(source, reuse, interactions)
    key = crossing.CREATE
    row, arg, create = local[key], args[key], guard["create"]
    require(create["key"] == row["key"] and create["block_sha256"] == row["block_sha256"]
            and create["borncenter"] == POINTS[key] + [1, 1] and create["time"] is None
            and create["movecenter"] == [20, 20, 100, 100]
            and all(create[k] == row[k] for k in ("graphic", "direction", "population_cap"))
            and guard["template"]["function"] == row["role"]
            and guard["argument"]["path"] == arg["argument_ref"]
            and guard["argument"]["sha256"] == arg["argument_sha256"]
            and guard["parameters"]["equals_time"] == 60
            and guard["parameters"]["plain_warp_fields"] == 0, "crossing configuration")
    neighbor = home["summary"]["neighbor"]
    require(home["crossing_sha256"] == digest(guard) and guard["source"] == [100, *POINTS[key]]
            and neighbor == [100, 472, 298] and guard["destination"] is None
            and not any(guard["limits"].values()) and not any(home["limits"].values())
            and not any(r["reached_station"] for r in home["approaches"]), "crossing boundary")
    return dict(
        schema="stoneage.quest.request-presence.r1", hometown_blob=hometown.BLOB,
        crossing_sha256=home["crossing_sha256"], evidence_blobs={k: v[0] for k, v in birth.RECEIPTS.items()},
        source=guard["source"], key=row["key"], block_sha256=row["block_sha256"],
        argument_sha256=arg["argument_sha256"], argument_equals_time=guard["parameters"]["equals_time"],
        birth_rect=row["birth_rect"], move_rect_projection=row["move_rect"],
        population_cap=row["population_cap"], create_time=row["time_status"], delay_ms=None,
        visual_status=visuals[key]["status"], gate=gate,
        controls=[dict(key=local[k]["key"], point=p, paired_in_receipts=k in visuals)
                  for k, p in CONTROLS.items()],
        summary=dict(held_enemies=source["role_counts"]["NPCEnemy"], local_missing_time=len(local),
                     local_temporary_references=len(visuals), approach_end=neighbor,
                     live_presence="UNVERIFIED", passage="UNVERIFIED"),
        limits=dict(native_default_verified=False, generation_verified=False, callback_executed=False,
                    movement_verified=False, battle_run=False, permanent_block_verified=False,
                    clearance_verified=False, crossing_executed=False, edge_added=False, player_write=False))


def source_scope():
    receipts = (birth._receipt(k) for k in ("SOURCE", "DEFAULT", "REUSE", "INTERACTIONS"))
    return _collect(crossing.source_scope(), hometown.source_scope(), *receipts)


if __name__ == "__main__":
    print(json.dumps(source_scope(), sort_keys=True))
