"""Isolated original-graphic candidate fixture for 56 missing-time rows.

Reuse exact existing occupancy where possible, never duplicate it. Test only
source-qualified images and current occupancy; missing-time loader proof
and native generation remain separate. No production binding.
"""
from collections import Counter
from hashlib import sha256
import json,re,subprocess
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require,read,PINS
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_live_source_binding import replay_source_keys,expected_object
from tools.stoneage_character_npc_fixed_occupancy import qualification
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

REPORT_BYTES=64651
REPORT_SHA="7bb82c2d6c3c00c09629955fa0dcbff4a3829e55835518ff679623afb7a0bdd8"
GRAPHIC_BYTES=747591
GRAPHIC_SHA="75846bbf82b0a84ca6f375725ef6c5f01c459df47cb7f50df2a08775f60f17f7"

def digest(raw):return sha256(raw).hexdigest()

def exact(raw,n,h):
    require((len(raw),digest(raw))==(n,h),"exact accepted report")
    return json.loads(raw)

def visual_row(row,pair,images):
    require(row["graphic_status"]=="PAIR_REUSABLE_STRICT" and
            (row["graphic"],row["direction"])==(pair["graphic"],pair["direction"]),
            "exact graphic pair")
    m=pair["material"];require(m is not None,"strict material required")
    entry=dict(key=tuple(row["key"]),floor=row["floor"],x=row["point"][0],y=row["point"][1],
               graphic=row["graphic"],direction=row["direction"],role=row["role"],kind=m["kind"])
    if m["kind"]=="STATIC_ADRN":
        entry.update(index=m["index"],offset=images[str(m["index"])]["offset"])
    elif m["kind"]=="SPR_NUMERIC_ACTION_0":
        require(m["direction"]==row["direction"] and m["action"]==0 and m["frames"],"exact sprite action")
        first=m["frames"][0]
        require(all(str(f["index"]) in images for f in m["frames"]),"exact existing frame images")
        entry.update(index=first["index"],offset=first["composed_offset"],frames=m["frames"],duration_raw=m["duration_raw"])
    else:raise ValueError("unexpected material kind")
    return entry

def loader_followup(exe,report):
    raw=exe.read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    old=next(x for x in report["loader_witnesses"] if x["symbol"]=="_NPC_readNPCCreateFiles")
    f=next(x for x in funcs if x["symbol"]==old["symbol"]);ins=f["instructions"]
    require(f["va"]==old["entry"] and len(ins)==old["instruction_count"] and digest(json.dumps(ins,separators=(",",":")).encode())==old["trace_sha256"],"exact accepted loader")
    by_va=dict(ins)
    require(by_va[4771148]=="mov    DWORD PTR [ebp-0x4ac],eax" and by_va[4771250]=="mov    DWORD PTR [ebp-0x4a8],eax","exact parsed time and cap slots")
    sites=[]
    for i,(va,op) in enumerate(ins):
        if re.search(r"\[ebp-0x(?:4ac|4a8|4d8)\]",op,re.I) or re.search(r"\brep\s+movs|\b0x2bc\b",op,re.I):
            sites.append(dict(va=va,instruction=op,window=ins[max(0,i-5):i+6]))
    require(len(sites)<=60,"bounded loader dataflow")
    return dict(loader_entry=f["va"],trace_sha256=old["trace_sha256"],sites=sites,
                native_loader_path_proven=False)

def smoke(facade,pack,stack,npc,server,canvas,frontier_path):
    report=exact(Path(frontier_path).read_bytes(),REPORT_BYTES,REPORT_SHA)
    require(report["graphic_status_counts"]=={"PAIR_REUSABLE_STRICT":56,"PAIR_NOT_PREVIOUSLY_QUALIFIED":90,"RAW_DIRECTION_HELD":1}
            and report["prior_fixed_cell_overlap"]==1 and report["within_batch_overlap"]==8,
            "accepted graphic frontier identity")
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    source={tuple(r["key"]):r for r in proof["result"]["source_rows"] if r["time_status"]=="MISSING"}
    require(len(source)==147 and {tuple(r["key"]) for r in report["source_rows"]}==set(source),"exact missing-time keys")
    graphics=exact(pack.archive.read("npc-graphics-report.json"),GRAPHIC_BYTES,GRAPHIC_SHA)
    pairs={(r["graphic"],r["direction"]):r for r in graphics["rows"]}
    manifest=stack.npc_initial_occupancy
    joins=replay_source_keys(npc,server,manifest,read(next(iter(PINS))))
    gate=pack.live_gate;registry=facade.coordinator.occupancy_registry
    before=dict(registry.objects);initial=tuple(facade.initial_reference_objects)
    old_gate=dict(gate.additions);old_floors={k:list(v) for k,v in pack.by_floor.items()}
    require(len(before)==4228 and len(old_gate)==374,"independent baseline identity")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in initial)}
    existing_keys={tuple(v["key"]) for v in pack.rows}
    prepared={};new={};reused={};rows=[]
    for r in report["source_rows"]:
        if r["graphic_status"]!="PAIR_REUSABLE_STRICT":continue
        key=tuple(r["key"]);s=source[key]
        require(s["block_sha256"]==r["block_sha256"] and s["floor"]==r["floor"] and
                s["graphic"]==r["graphic"] and s["direction"]==r["direction"] and
                s["birth_rect"]==r["point"]*2 and s["retained_cap_projection"]==1 and key not in existing_keys,
                "exact source identity")
        v=visual_row(r,pairs[(r["graphic"],r["direction"])],pack.images)
        p=MapPosition(r["floor"],*r["point"])
        obj=None
        if r["existing_fixed_source_keys"] or r["same_batch_cell_count"]!=1:
            status="SOURCE_CELL_OVERLAP"
        elif r["role"] not in manifest.overability_profile.rules:
            status="ROLE_NOT_CLOSED"
        elif key in joins:
            seed=joins[key];w=expected_object(seed)
            if seed.spawn_integrity_eligible and w.position==p and seed.functionset==r["role"] and registry.query(p).objects==(w,) and p not in reserved and facade.coordinator.topology.active_warp_at(p) is None:
                status="REUSED_EXISTING_SEED";obj=w;reused[key]=w
            else:status="EXISTING_SEED_NOT_UNIQUE_OR_ELIGIBLE"
        else:
            status,obj=qualification(v,facade.coordinator.topology,registry,stack.collision_router,reserved,manifest.overability_profile)
            if obj is not None:
                require(obj.object_id not in before,"new object duplicates existing identity")
                new[key]=obj
        if obj is not None:
            require(p not in reserved,"candidate position already reserved")
            reserved.add(p);prepared[key]=v
        rows.append(dict(key=list(key),floor=r["floor"],point=r["point"],role=r["role"],status=status))
    require(len(rows)==56 and len(prepared)==len(new)+len(reused),"candidate partition")
    require(registry.objects==before,"candidate preparation must not modify live registry")
    count=denied=saves=0
    try:
        facade.initial_reference_objects=initial+tuple(new.values())
        gate.additions={**old_gate,**new,**reused}
        for v in prepared.values():pack.by_floor[v["floor"]].append(v)
        for i in range(1,5):
            session=facade.new_game(i)
            live=dict(facade.coordinator.occupancy_registry.objects)
            require(session.player_position==stack.create_fresh_start(i).position and len(live)==len(before)+len(new) and all(live.get(k)==v for k,v in before.items()),"unchanged birth and exact occupancy")
            require(all(pack.source_present(k) for k in prepared),"candidate source present")
            facade.save_game("generation-gap",session)
            require(facade.continue_game("generation-gap")==session and facade.coordinator.occupancy_registry.objects==live,"candidate isolated save readback")
            saves+=1
        for key,v in prepared.items():
            p=MapPosition(v["floor"],v["x"],v["y"]);canvas.delete("all")
            require(pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))==[key] and len(canvas.find_withtag("npc_original_visual_reference"))==1,"exact existing image displayed")
            count+=1;obj=gate.additions[key];reg=facade.coordinator.occupancy_registry
            reg.remove(obj.object_id)
            try:require(not pack.source_present(key),"removed source rejected")
            finally:reg.upsert(obj)
            denied+=1
    finally:
        facade.initial_reference_objects=initial;gate.additions=old_gate
        pack.by_floor.clear();pack.by_floor.update(old_floors)
        facade.new_game(1)
        require(facade.coordinator.occupancy_registry.objects==before,"restore old independent baseline")
    require(count==denied==len(prepared) and saves==4,"candidate test extent")
    loader=loader_followup(Path(npc).parents[1]/"gmsv.exe",report)
    return dict(schema="stoneage.character-npc.generation-reuse-candidate.r1",requested=56,
                candidate_visuals=count,reused_existing=len(reused),temporary_additions=len(new),held=56-count,
                disposition_counts=dict(Counter(r["status"] for r in rows)),rows=rows,
                removed_source_rejections=denied,isolated_birth_save_round_trips=saves,
                loader_followup=loader,production_admissions=0,native_generation_verified=False,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)
