"""Read-only modern quiz owner and landing qualification on the live world.

Do not add an NPC, modify maps, activate a handler or move a character.
An exact live source contact and local legal collision edge are necessary
for later modern transactions, not proof of a naturally reachable route.
"""
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_local_transaction as tx
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_character_npc_live_source_binding import expected_object
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject, CHARACTER
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_regional_access import collision

DIRECTIONS=((-1,0),(0,-1),(0,1),(1,0))


def xyz(p):
    return [p.floor_id,p.x,p.y]


def neighbors(p):
    return tuple(MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in DIRECTIONS)


def clear_point(topology,registry,p):
    if not topology.is_valid_position(p):
        return "outside_topology"
    if topology.active_warp_at(p) is not None:
        return "active_portal_held"
    if registry.query(p).objects:
        return "occupied_held"
    return "clear"


def cell(topology,registry,p,edge):
    """Require ordinary local access on both sides of a non-portal cell."""
    status=clear_point(topology,registry,p)
    if status!="clear":
        return dict(position=xyz(p),status=status,incoming=[],outgoing=[],bidirectional=[])
    incoming,outgoing=[],[]
    for q in neighbors(p):
        if clear_point(topology,registry,q)!="clear":
            continue
        if edge(q,p):
            incoming.append(xyz(q))
        if edge(p,q):
            outgoing.append(xyz(q))
    both=[q for q in incoming if q in outgoing]
    return dict(position=xyz(p),status="local_cell_verified" if both else "no_bidirectional_edge",
                incoming=incoming,outgoing=outgoing,bidirectional=both)


def source_sites(root):
    root=Path(root).resolve()
    configs,_=entry.sources(root)
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    original=n._load(entry.SOURCE,entry.SOURCE_BLOB)
    refs=[r for r in original["source_creation_references"] if r["family"]=="npcgen_quiz"]
    owners=indexed(read(NPC)["create_rows"])
    require(len(refs)==22 and len({r["original_floorid_numeric"] for r in refs})==22,
            "different original quiz owner count")
    by_floor={r["original_floorid_numeric"]:r for r in refs}
    out={}
    for c in evidence["configurations"]:
        floor=c["floor"]
        r=by_floor[floor]
        key=(r["source_create_path"],r["create_block_ordinal"])
        owner=owners[key]
        path="genout/quz_{}_{}_{}".format(floor,*c["site"])
        require(r["source_parameter_path"]==path and configs[path]["source_sha256"]==
                c["source_sha256"]==r["original_parameter_sha256"]
                and owner[4]==r["original_create_block_sha256"] and owner[5]==floor
                and owner[7]==r["original_spawn_int4"]==c["site"]*2
                and owner[11]=="npcgen_quiz" and owner[15]==[[path,"EXACT_SAME_NPC_SUBTREE_PATH",c["source_sha256"]]],
                "different original quiz source placement")
        out[floor]=dict(key=key,position=MapPosition(floor,*c["site"]),graphic=owner[6],
                        source_sha256=c["source_sha256"],create_sha256=owner[4],
                        warps=tuple(tuple(group[1:]) for group in c["warp_literal_groups"]))
    return MappingProxyType(out)


def visual_service_identity(row,service,source):
    key=source["key"]
    p=source["position"]
    geometry=(p.floor_id,p.x,p.y,source["graphic"])
    return (isinstance(row,dict) and isinstance(service,dict)
            and tuple(row.get("key",()))==tuple(service.get("key",()))==key
            and row.get("role")=="npcgen_quiz" and service.get("role")=="Quiz"
            and tuple(row.get(k) for k in ("floor","x","y","graphic"))==geometry
            and tuple(service.get(k) for k in ("floor","x","y","graphic"))==geometry
            and all(type(v) is int for v in geometry)
            and all(type(r.get(k)) is int for r in (row,service)
                    for k in ("floor","x","y","graphic"))
            and service.get("template_readonly") is True
            and service.get("argument_status")=="EXACT_FILE"
            and service.get("parse_status")=="CP950_STRICT"
            and service.get("record_disposition") in
                ("template_readonly_held","additive_readonly_held"))


def live_owner(pack,registry,source):
    key=source["key"]
    gate=pack.live_gate
    if key in gate.shared_appearances:
        return None,"shared_owner_held"
    matches=[r for r in pack.rows if tuple(r["key"])==key]
    if len(matches)!=1:
        return None,"missing_or_ambiguous_visual"
    row=matches[0]
    p=source["position"]
    # Frozen template/additive visual rows retain the template token;
    # their independently qualified read-only services use the functionset.
    # Both identities are required, never a role alias or case-fold fallback.
    service=pack.services.get(key)
    require(visual_service_identity(row,service,source),"different quiz visual/service identity")
    if int(key in gate.seeds)+int(key in gate.additions)!=1:
        return None,"missing_or_ambiguous_live_binding"
    obj=gate.additions[key] if key in gate.additions else expected_object(gate.seeds[key])
    if (not isinstance(obj,LiveRuntimeObject) or obj.kind!=CHARACTER or obj.position!=p
            or not pack.source_present(key) or obj not in registry.query(p).objects):
        return None,"live_identity_held"
    return obj,"exact_live_owner"


TRANSACTION_ARCHIVE="STONEAGE-QUEST-QUIZ-LOCAL-TRANSACTION-20261231.json"
TRANSACTION_BLOB="effe20238b72538d4d43a0e25777020128fa9316"


def accepted_transactions():
    r=n._load(TRANSACTION_ARCHIVE,TRANSACTION_BLOB)
    o=r["observation"]
    modern=tx.accepted_model()
    require(r["workflow_conclusion"]=="success" and o["verified"] and o["admissions"]==44
            and o["answers"]==398 and o["warp_held"]==36 and o["completed"]==8
            and o["credited"]==1 and o["temporary_save_readbacks"]==8
            and len(o["rows"])==len(modern["rounds"])==44
            and all((a["floor"],a["mode"],a["answers"])==(b["floor"],b["mode"],b["answers"])
                    and a["ticket_debited"] and a["prior_save_unchanged"]
                    and (a["status"]=="warp_held")==bool(a["warp_intent"])
                    and (a["status"]=="settled")==a["readback"]
                    and a["credited"]==(a["reward_intent"] is not None and a["status"]=="settled")
                    for a,b in zip(o["rows"],modern["rounds"],strict=True))
            and not any(o[k] for k in ("production_handler_enabled","live_npc_bound",
                       "actual_ticket_consumed","actual_reward","actual_warp",
                       "player_save_modified","question_text_exported")),
            "different accepted isolated transaction")
    return o


def inspect(facade,pack,root,transactions):
    require(transactions==accepted_transactions(),"different accepted transaction replay")
    require(transactions["verified"] and transactions["admissions"]==44
            and not transactions["production_handler_enabled"] and not transactions["live_npc_bound"],
            "unqualified isolated transaction")
    coordinator=facade.coordinator
    topology,registry=coordinator.topology,coordinator.occupancy_registry
    gate=pack.live_gate
    require(gate is not None and gate.registry_provider() is registry,
            "different live registry provider")
    before=dict(registry.objects)
    sites=source_sites(root)
    contacts,landings=[],[]
    def edge(origin,destination):
        return collision(coordinator,origin,destination).allowed
    for floor,source in sorted(sites.items()):
        obj,status=live_owner(pack,registry,source)
        stands=[cell(topology,registry,q,edge) for q in neighbors(source["position"])] if obj else []
        qualified=[r["position"] for r in stands if r["status"]=="local_cell_verified"]
        contacts.append(dict(floor=floor,key=list(source["key"]),position=xyz(source["position"]),
                             source_sha256=source["source_sha256"],create_sha256=source["create_sha256"],
                             owner_status=status,stand_controls=stands,qualified_stands=qualified,
                             contact_verified=bool(obj and qualified)))
        for target in source["warps"]:
            checked=cell(topology,registry,MapPosition(*target),edge)
            landings.append(dict(floor=floor,**checked))
    require(len(contacts)==22 and len({r["floor"] for r in contacts})==22
            and len(landings)==sum(len(r["warps"]) for r in sites.values())
            and before==dict(registry.objects),"different source or live registry changed")
    # No warp authority derived for absent/blocked/ambiguous contacts.
    qualified_floors={r["floor"] for r in contacts if r["contact_verified"]}
    return dict(verified=True,contacts=contacts,landings=landings,
                configurations=len(contacts),qualified_contacts=len(qualified_floors),
                target_requests=len(landings),
                locally_verified_targets=sum(r["status"]=="local_cell_verified" for r in landings),
                jointly_qualified_targets=sum(r["status"]=="local_cell_verified" and r["floor"] in qualified_floors
                                              for r in landings),
                production_handler_enabled=False,registry_modified=False,map_modified=False,
                actual_warp=False,natural_route_verified=False,player_save_modified=False)
