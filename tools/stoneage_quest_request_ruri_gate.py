"""Q21 floor 21015 has three ordinary exits and a separate coordinate reference.

Keep the NPC's coordinate fields, the nine NpcWarp operands on floor 200,
and the ordered warp graph separate. No transfer or callback is attempted.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_access as access
from tools import stoneage_quest_request_gate as gate
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_index import _report

CREATE = ("200/sb_ruri.create", 1)
TEMPLATE = ("200/sb_ruri.template", 1)
ARG = "200/sb_dbt.arg"
EVENT = "jaruga/event/ruri.create"
SCRIPT = "jaruga/event/ruri03"
EXIT = "genout/deadroad.create"
TARGET = (21015, 9, 17)
EXITS = [(1575+i, (21015, 8+i, 17), (21014, 13+i, 17)) for i in range(3)]


def _geometry(edges):
    exits = sorted((e.ref, e.source, e.destination) for e in edges if e.source[0] == 21015)
    require(len(edges) == 2828 and exits == EXITS and not any(e.destination[0] == 21015 for e in edges)
            and all(not e.condition for e in edges if e.source[0] == 21015), "ordered floor links")
    # Check even the non-selected competitors in the classic placement file.
    text = access._text(access.GEOMETRY_REPORT_REF, gate.WARP_BLOB)
    records = [access._fields(line, "MATERIALIZABLE_WARP") for line in text.splitlines()
               if line.startswith("MATERIALIZABLE_WARP|")]
    require(len(records) == 2826 and all(access._point(access._position(r["destination"]))[0] != 21015
                                         for r in records), "classic competing arrival")
    return dict(classic_records=len(records), ordered_edges=len(edges), inbound=0,
                exits=[[ref, list(src), list(dst)] for ref, src, dst in exits])


def _identity(npc, graphics):
    rows = gate.indexed(npc["create_rows"])
    row, template = rows[CREATE], gate.indexed(npc["template_rows"])[TEMPLATE]
    files = {r[0]: r for r in npc["source_files"]}
    require(npc["original_rar_sha256"] == graphics["original_private_RAR_sha256"] == gate.CARRIER
            and row[5:11] == [21014, 100351, None, [14, 14, 1, 1], 1, 4]
            and row[11:14] == ["sb_dbt", "SAME_DIRECTORY_EXACT_TOKEN", [list(TEMPLATE)]]
            and template[3:5] == [row[11], "NPCEnemy"]
            and gate.indexed(graphics["create_source_rows"])[CREATE][2:] == ["NPCEnemy", row[6], [321]]
            and [k for k, r in rows.items() if list(TEMPLATE) in r[13]] == [CREATE]
            and [k for k, r in rows.items() if any(a[0] == ARG for a in r[15])] == [CREATE]
            and row[15] == [[ARG, "EXACT_SAME_NPC_SUBTREE_PATH", files[ARG][2]]], "gate ownership")
    owners = {k for k, r in rows.items() if r[5] == 21015}
    require(owners == {(EVENT, n) for n in (0, 3, 4, 5)} | {(EXIT, n) for n in (25, 26, 27)}
            and all(rows[k][7] and rows[k][7][:2] == rows[k][7][2:] and rows[k][9] == 1 for k in owners)
            and all(rows[k][11] == ("npcgen_warp" if k[0] == EXIT else "changeevent") for k in owners)
            and [k for k in owners if rows[k][7][:2] == list(TARGET[1:])] == [(EXIT, 26)]
            and all(rows[EXIT, 25+i][7][:2] == list(src[1:]) for i, (_, src, _) in enumerate(EXITS)),
            "exit or target occupancy")
    return dict(source=[row[5], *row[8][:2]], block_sha256=row[4], template_block_sha256=template[2],
                argument_sha256=files[ARG][2], function=template[4], population_cap=row[9], direction=row[10],
                graphic=row[6], create_time=60000, makeatnobody=1, makeatnosee=1,
                movecenter=[20, 20, 100, 100], coordinate_fields=list(TARGET),
                coincident_exit=1576, target_floor_references=len(owners))


def _relocation(q, rows, blocks):
    data = q["son_relocation"]
    script, = [s for s in q["source_scripts"] if s["path"] == SCRIPT]
    ref, = [c for c in q["source_creates"] if c["script_ref"] == SCRIPT]
    event = script["events"][1]
    block, = [b for b in blocks if b["script_path"] == SCRIPT and "NpcWarp" in b["source_operations"]]
    row = rows[EVENT, 2]
    require(q["private_archive_verification"]["parent_RAR_sha256"] == gate.CARRIER
            and data["source_script"] == SCRIPT and data["source_CREATE_is_one_configuration"]
            and ref["ordinal"] == 2 and ref["floor"] == row[5] == 200
            and ref["borncorner"] == row[7] == [158, 1005, 158, 1005] and row[11] == "changeevent"
            and row[15] == [[SCRIPT, "EXACT_SAME_NPC_SUBTREE_PATH", script["sha256"]]]
            and block["source_file_sha"] == script["sha256"] and block["source_operations"]["NpcWarp"] == 1
            and block["script_block_ordinal"] == event["ordinal"] == 1
            and block["raw_type"] == event["type"] == "ACCEPT"
            and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == event["section_sha256"],
            "Q21 relocation owner")
    literal, = event["commands"]["NpcWarp"]
    targets = [list(map(int, p.split("."))) for p in literal.split(",")]
    require(sha256(literal.encode("ascii")).hexdigest() == data["raw_NpcWarp_argument_sha256"]
            and targets == data["source_target_occurrences"] and len(targets) == 9
            and all(len(p) == 3 and p[0] == 200 for p in targets)
            and len(set(map(tuple, targets))) == data["different_target_count"] == 8
            and targets.count([200, 115, 1011]) == 2 and targets[-1] == [200, *row[7][:2]]
            and data["actual_random_weighting"] is None, "Q21 numeric targets")
    return dict(source=targets[-1], ordinal=event["ordinal"], section_sha256=event["section_sha256"],
                argument_sha256=data["raw_NpcWarp_argument_sha256"], targets=targets, distinct=8,
                target_floor_21015=0)


def source_scope():
    npc = gate.read(gate.NPC)
    ordinary, clock = access._classic()
    return dict(schema="stoneage.quest.request-ruri-gate.r1", quest_blob=REPORTS["21"],
                geometry=_geometry(ordinary + access._extension() + clock),
                gate=_identity(npc, gate.read(gate.GRAPHICS)),
                relocation=_relocation(_report("21"), gate.indexed(npc["create_rows"]),
                                       frozen_catalogue()["source_event_blocks"]),
                destination=None, noncombat_ingress="UNVERIFIED",
                limits=dict(live_presence=False, time_unit_verified=False, transfer_executed=False,
                            actor_moved=False, weighting_verified=False, service_used=False,
                            combat=False, edge_added=False, player_write=False))


def _coordinates(raw):
    fields = gate._fields(raw.splitlines(), b":", gate.ARG_FIELDS)
    return [gate._number(fields[k]) for k in (b"warpfl", b"warpx", b"warpy")]


def private_check(root):
    root = Path(root).resolve()
    doc = source_scope()
    npc = gate.read(gate.NPC)
    pins = {r[0]: (r[1], r[2]) for r in npc["source_files"]}
    raw = {p: checked(root, "data/npc/" + p, pins[p]) for p in (CREATE[0], TEMPLATE[0], ARG, EXIT, EVENT, SCRIPT)}
    rows = gate.indexed(npc["create_rows"])
    templates = gate.indexed(npc["template_rows"])
    create = gate._blocks(raw[CREATE[0]], {i: rows[CREATE[0], i][4] for i in range(2)}, gate.CREATE_FIELDS)[1]
    profile = gate._blocks(raw[TEMPLATE[0]], {i: templates[TEMPLATE[0], i][2] for i in range(2)}, gate.TEMPLATE_FIELDS)[1]
    ref = doc["gate"]
    require(create[b"enemy"] == profile[b"templatename"] + b"|file:" + ARG.encode()
            and profile[b"functionset"] == ref["function"].encode()
            and int(create[b"graphicname"]) == int(profile[b"type"]) == ref["graphic"]
            and [int(create[b"floorid"]), *map(int, create[b"borncenter"].split(b","))] == ref["source"] + [1, 1]
            and list(map(int, create[b"movecenter"].split(b","))) == ref["movecenter"]
            and [int(create[k]) for k in (b"createnum", b"dir", b"time")] ==
            [ref["population_cap"], ref["direction"], ref["create_time"]]
            and all(int(profile[k.encode()]) == ref[k] for k in ("makeatnobody", "makeatnosee"))
            and _coordinates(raw[ARG]) == ref["coordinate_fields"], "gate numeric fields")
    blocks = list(iter_blocks(root / "data/npc" / EXIT))
    for i, (_, src, dst) in enumerate(EXITS):
        v = dict(blocks[25+i])
        require(int(v[b"floorid"]) == src[0] and list(map(int, v[b"borncorner"].split(b","))) == list(src[1:])*2
                and v[b"enemy"] == b"npcgen_warp|" + b"|".join(str(n).encode() for n in dst)
                and v[b"time"] == b"0" and v[b"createnum"] == b"1", "return placement")
    line, = [v for v in raw[SCRIPT].splitlines() if v.startswith(b"NpcWarp:")]
    row = rows[EVENT, 2]
    block = raw[EVENT][row[2]:row[3]]
    old, = [c for c in _report("21")["source_creates"] if c["script_ref"] == SCRIPT]
    require(block.endswith(b"\n") and sha256(block).hexdigest() == row[4]
            and sha256(block[:-1]).hexdigest() == old["source_block_sha256"]
            and sha256(line.partition(b":")[2]).hexdigest() == doc["relocation"]["argument_sha256"],
            "Q21 relocation evidence")
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(json.dumps(private_check(args.root) if args.root else source_scope(), sort_keys=True))
