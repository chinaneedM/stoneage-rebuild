"""Recovered25 Airplane reverse evidence and real endpoint approach only."""
import argparse
from hashlib import sha256
import json,re,subprocess
from pathlib import Path
from tools.stoneage_recovered25_timed_warp_screen import name,trace,CALL
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly,locate_literals
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_map_world_airplane_approach import source_rows,PINS
from tools.stoneage_map_world_airplane_reference import CREATE_SHA
from tools.stoneage_map_world_chatroom_approach import require,position
from tools.stoneage_singleplayer_domain import MapPosition

KEYS=(b"routenum",b"routeto1",b"oneway",b"reverse",b"waittime",b"needstone",b"denieditem")
CORE=("NPC_AirInit","NPC_AirLoop","NPC_AirSetPoint","NPC_AirWalk","NPC_AirCheckJoinParty",
      "NPC_BusCheckJoinParty","CHAR_JoinParty","CHAR_DischargeParty")
SYMBOL=re.compile(r"^NPC_(?:Air|Airplane).*",re.I)

def screen_disassembly(decoded,literals):
    functions=parse_disassembly(decoded)
    require(bool(functions),"empty transport function table")
    rows={};missing=[];ambiguous=[]
    for key in CORE:
        matches=[f for f in functions if name(f["symbol"])==key]
        if len(matches)==1:rows[key]=trace(matches[0])
        elif not matches:missing.append(key)
        else:ambiguous.append(key)
    extras=[dict(symbol=f["symbol"],entry_va=f["va"],instruction_count=len(f["instructions"]))
            for f in functions if SYMBOL.fullmatch(name(f["symbol"])) and name(f["symbol"]) not in CORE]
    calls=[]
    for f in functions:
        for va,op in f["instructions"]:
            match=CALL.match(op)
            if match and name(match[1]) in CORE:
                calls.append(dict(caller=f["symbol"],callee=name(match[1]),call_va=va))
    refs={}
    for key,hits in literals.items():
        vas={x["va"] for x in hits}
        entries=[]
        for f in functions:
            if not (SYMBOL.fullmatch(name(f["symbol"])) or name(f["symbol"]) in CORE):continue
            for addr,op in f["instructions"]:
                operands={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
                if vas&operands:entries.append(dict(function=f["symbol"],reference_va=addr,literal_vas=sorted(vas&operands)))
        refs[key]=dict(count=len(entries),references=entries[:64])
    return dict(schema="stoneage.recovered25.airplane-return-screen.r1",core=rows,missing_core=missing,
                ambiguous_core=ambiguous,additional_air_symbols=extras[:64],additional_air_symbol_count=len(extras),
                core_direct_caller_count=len(calls),core_direct_callers=calls[:256],literal_references=refs,
                qualification="STATIC_COMPILED_CANDIDATES_NOT_NATIVE_RETURN",
                native_execution=False,original_return_semantics_verified=False,new_active_edges=0,newly_verified_floor_ids=[])

def binary_screen(raw,decoded):
    require(sha256(raw).hexdigest()==EXE_EXPECTED_SHA,"recovered25 executable fingerprint mismatch")
    base,sections_rows=sections(raw)
    return dict(screen_disassembly(decoded,locate_literals(raw,base,sections_rows,KEYS)),
                exe_sha256=EXE_EXPECTED_SHA,original_full_exe_verified=True)

def qualified_seeds(report,seeds):
    require(report["reference_arrival_floor_ids"]==sorted({p.floor_id for p in seeds.values()})
            and report["native_transport_execution"] is False and report["desktop_enabled"] is False,
            "Airplane return reference seed scope drift")
    expected={f"airplane-reference-{p[4][0]}-6000":MapPosition(*p[5]) for p in PINS[:2]}
    rows=[r for r in report["rows"] if r["status"]=="REFERENCE_ENDPOINT"]
    require(len(rows)==len(seeds),"Airplane return seed count drift")
    for row in rows:
        key=row["arrival_save"]
        require(key in expected and seeds.get(key)==expected[key]
                and row["arrival"]==position(expected[key]) and row["fee"]==1000
                and all(row.get(k) is True for k in ("independent_replay_verified","independent_disk_reopen_verified",
                                                  "payload_verified","only_gold_changed")),"Airplane return seed not qualified")
    return sorted(seeds)

def verify_return_approach(facade,independent,report,seeds,npc_dir):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    keys=qualified_seeds(report,seeds)
    row=next(r for r in source_rows(npc_dir) if r["source_floor"]==5100)
    require(row["create_sha256"]==CREATE_SHA and row["create_ordinal"]==2
            and row["controls"]["oneway"]==0 and not any(row["optional_fields_present"].values()),
            "return route original source identity drift")
    endpoint=MapPosition(*row["last"]);target=MapPosition(*row["first"])
    topology=facade.coordinator.topology
    require(topology.is_valid_position(endpoint) and topology.is_valid_position(target),"return endpoint coordinate drift")
    goals=[MapPosition(endpoint.floor_id,endpoint.x+dx,endpoint.y+dy)
           for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
    goals=[p for p in goals if topology.is_valid_position(p) and topology.active_warp_at(p) is None]
    result=dict(schema="stoneage.map-world.airplane-return-approach.r1",source_route=row,
                candidate_station=position(endpoint),candidate_destination=position(target),attempts=[],
                status="NO_VERIFIED_REFERENCE_SOURCE",native_transport_execution=False,
                reverse_boarding_verified=False,desktop_enabled=False,new_active_edges=0,newly_verified_floor_ids=[])
    for key in keys:
        start=facade.continue_game(key)
        require(start.player_position==seeds[key] and independent.continue_game(key)==start,"return approach origin drift")
        for p in sorted(goals,key=lambda q:(max(abs(q.x-start.player_position.x),abs(q.y-start.player_position.y)),q.x,q.y)):
            got,commands,expanded,status,_=planned_walk(facade,start,rect=(p.x,p.y,p.x,p.y))
            result["attempts"].append(dict(origin_save=key,goal=position(p),status=status,actual_commands=len(commands),expanded=expanded))
            if got is None:continue
            require(got.player_position==p and got.player_state==start.player_state and got.world_flags==start.world_flags,
                    "return approach state drift")
            slot="airplane-return-5100-approach"
            replay_save(facade,independent,key,commands,got,slot)
            result.update(status="ADJACENT_REACHED",approach=position(p),approach_save=slot,
                          independent_replay_verified=True,independent_disk_reopen_verified=True,
                          payload_verified=True,player_state_preserved=True)
            return result
    if keys:result["status"]="ADJACENT_NOT_REACHED"
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    raw=a.exe.read_bytes()
    require(sha256(raw).hexdigest()==EXE_EXPECTED_SHA,"recovered25 executable fingerprint mismatch")
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(a.exe)],text=True,errors="replace")
    print(json.dumps(binary_screen(raw,decoded),sort_keys=True,indent=2))

if __name__=="__main__":main()
