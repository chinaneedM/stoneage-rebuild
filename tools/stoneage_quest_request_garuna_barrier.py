"""Static evidence for the occupied 31204 cell on the two Garuna prefixes.

Only the source of the time field and the presence of coordinate keys are
examined in the argument. No messages or combat operands are interpreted.
"""
import argparse
import json
from pathlib import Path

from tools import stoneage_quest_exchange_pending_birth as birth
from tools import stoneage_quest_request_crossing as crossing
from tools import stoneage_quest_request_garuna_walk as walk
from tools import stoneage_quest_request_gate as gate
from tools.stoneage_quest_courier_reference import PINS
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load

TEMPLATE = ("300/sb_hag.template", 0)
ARG = "300/sb_hag.arg"
ARG_FIELDS = (b"entype", b"askbattlemsg1", b"askbattlemsg2", b"start msg", b"dieact",
              b"end msg", b"enemyno", b"deniedmsg", b"time")
RECEIPTS = {
    "VISUAL": ("STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json", 51304429523, 158487386762),
    "INTERACTIONS": ("STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json", 51306734181, 158495206185),
}


def _receipt(key):
    name, run, job = RECEIPTS[key]
    doc = _load(name, PINS[name])
    require((doc["run_id"], doc["job_id"]) == (run, job), "Garuna generation receipt")
    return doc["result"]


def _identity(npc, graphics):
    rows = gate.indexed(npc["create_rows"])
    row = rows[walk.GUARD]
    template = gate.indexed(npc["template_rows"])[TEMPLATE]
    files = {r[0]: r for r in npc["source_files"]}
    shared = {key for key, r in rows.items() if list(TEMPLATE) in r[13]}
    owners = [key for key, r in rows.items() if any(ref[0] == ARG for ref in r[15])]
    require(npc["original_rar_sha256"] == graphics["original_private_RAR_sha256"] == gate.CARRIER
            and row[5:11] == [31204, 100329, None, [44, 27, 1, 1], 1, 2]
            and row[11:14] == ["sb_hag", "SAME_DIRECTORY_EXACT_TOKEN", [list(TEMPLATE)]]
            and template[3:5] == [row[11], "NPCEnemy"]
            and gate.indexed(graphics["create_source_rows"])[walk.GUARD][2:] == ["NPCEnemy", row[6], [303]]
            and shared == {walk.GUARD} | {("100/sb_mimi.create", i) for i in range(12)}
            and owners == [walk.GUARD] and row[15] == [[ARG, "EXACT_SAME_NPC_SUBTREE_PATH", files[ARG][2]]],
            "template or local argument owner")
    return dict(block_sha256=row[4], template_block_sha256=template[2], template_owners=len(shared),
                argument_sha256=files[ARG][2], argument_bytes=files[ARG][1], argument_owners=len(owners))


def _parameters(raw):
    lines = raw.splitlines()
    require(len(lines) == len(ARG_FIELDS) + 1 and not lines[-1], "argument extent")
    fields = gate._fields(lines[:-1], b":", ARG_FIELDS)
    return dict(colon_time=gate._number(fields[b"time"]), field_count=len(fields),
                plain_coordinates=sum(k in fields for k in crossing.COORDS),
                hash_prefixed_coordinates=sum(b"#" + k in fields for k in crossing.COORDS))


def _collect(routes, identity, source, default, visual, interactions):
    guard = routes["barrier"]
    prefixes = [r for r in routes["routes"] if not r["complete"]]
    require(guard["key"] == list(walk.GUARD) and guard["site"] == [31204, 44, 27]
            and guard["blocked_exit"] == 2065 and guard["ordinary_entry"] == 2055
            and [(r["from_site"], r["to_site"]) for r in prefixes] == list(walk.PREFIXES)
            and all(r["stand"] == [31204, 43, 27] and r["facing"] == 2
                    and r["placements"][-4:] == [2055, 2059, 2061, 2063]
                    and not {2057, 2065, 2070}.intersection(r["placements"])
                    for r in prefixes) and not any(routes["limits"].values()), "stopped Garuna prefixes")
    gen, seed, arg = [birth._row(rows, walk.GUARD) for rows in
                      (source["source_rows"], visual["rows"], interactions["rows"])]
    require(all(r["floor"] == 31204 and r["role"] == "NPCEnemy" for r in (gen, seed, arg))
            and guard["block_sha256"] == identity["block_sha256"] == gen["block_sha256"] == arg["block_sha256"]
            and guard["graphic"] == gen["graphic"] == 100329 and guard["direction"] == gen["direction"] == 2
            and gen["birth_rect"] == seed["point"] * 2 == [44, 27, 44, 27]
            and seed["status"] == "REUSED_EXISTING_SEED" and gen["move_rect"] == [-30, -30, 70, 70]
            and gen["population_cap"] == gen["retained_cap_projection"] == 1, "generation or visual identity")
    require(not guard["explicit_time"] and gen["time_status"] == "MISSING" and gen["time_value"] is None
            and gen["time_field_occurrences"] == [] and gen["retained_time_projection"] is None
            and gen["issues"] == ["RESPAWN_UNRESOLVED_OR_DISABLED"]
            and not any((source["new_runtime_admissions"], default["new_runtime_admissions"],
                         source["native_loader_default_verified"], default["native_default_proven"],
                         default["native_loader_path_proven"], visual["native_generation_verified"],
                         visual["production_admissions"], interactions["new_live_interactions"]))
            and all(not r["combat_enabled"] and not r["quest_unlocked"]
                    for r in (source, default, visual, interactions)), "generation remains unverified")
    require(arg["argument_kind"] == "EXACT_FILE" and arg["argument_ref"] == guard["parameter"] == ARG
            and identity["argument_sha256"] == guard["parameter_sha256"] == arg["argument_sha256"]
            and identity["argument_bytes"] == arg["argument_bytes"] == 191
            and arg["field_keys"] == {k.decode(): 1 for k in ARG_FIELDS if b" " not in k}
            and arg["opaque_tokens"] == 2 and arg["disposition"] == "CP950_STRICT"
            and not arg["callback_execution_verified"], "argument evidence")
    return dict(schema="stoneage.quest.request-garuna-barrier.r1", walk_blob=walk.BLOB,
                generation_blobs={**{k: birth.RECEIPTS[k][0] for k in ("SOURCE", "DEFAULT")},
                                  **{k: PINS[v[0]] for k, v in RECEIPTS.items()}},
                identity=identity, source=guard["site"], stand=prefixes[0]["stand"], visual_status=seed["status"],
                population_cap=gen["population_cap"], create_time=gen["time_status"], delay_ms=None,
                parameters=dict(colon_time=180, field_count=9, plain_coordinates=0, hash_prefixed_coordinates=0),
                destination=None, live_presence="UNVERIFIED", noncombat_passage="UNVERIFIED",
                limits=dict(native_generation=False, time_unit_verified=False, callback_executed=False,
                            battle_run=False, clearance_verified=False, edge_added=False, guard_crossed=False))


def source_scope():
    identity = _identity(gate.read(gate.NPC), gate.read(gate.GRAPHICS))
    return _collect(walk.source_scope(), identity, birth._receipt("SOURCE"), birth._receipt("DEFAULT"),
                    _receipt("VISUAL"), _receipt("INTERACTIONS"))


def private_check(root):
    root = Path(root).resolve()
    pins = {r[0]: (r[1], r[2]) for r in gate.read(gate.NPC)["source_files"]}
    raw = {p: checked(root, "data/npc/" + p, pins[p]) for p in (walk.GUARD[0], TEMPLATE[0], ARG)}
    doc = source_scope()
    identity = doc["identity"]
    create, = gate._blocks(raw[walk.GUARD[0]], {0: identity["block_sha256"]}, crossing.CREATE_FIELDS)
    template, = gate._blocks(raw[TEMPLATE[0]], {0: identity["template_block_sha256"]}, gate.TEMPLATE_FIELDS)
    require(create[b"enemy"] == template[b"templatename"] + b"|file:" + ARG.encode()
            and template[b"functionset"] == b"NPCEnemy" and create[b"graphicname"] == template[b"type"] == b"100329"
            and create[b"floorid"] == b"31204" and create[b"borncenter"] == b"44,27,1,1"
            and create[b"dir"] == b"2" and create[b"createnum"] == b"1"
            and create[b"movecenter"] == b"20,20,100,100"
            and _parameters(raw[ARG]) == doc["parameters"], "Garuna field mismatch")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
