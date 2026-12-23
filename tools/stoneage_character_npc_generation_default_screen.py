"""Bound the original NPC create-default initialization and its call sites.

Original gate reads time at structure offset 0x2c. Find the same original
initializer's exact instruction and loader callers, rather than assume an
omitted source field means zero. Static witnesses, not native execution.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json,re,subprocess
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

def digest(raw):return sha256(raw).hexdigest()

def witnesses(functions):
    # Offset is anchored by the previously accepted original generation gate.
    target=[f for f in functions if f["symbol"]=="_NPC_setDefaultNPCCreate"]
    require(len(target)<=1,"ambiguous original default initializer")
    if not target:return dict(initializer=None,call_sites=[],loader_candidates=[])
    f=target[0];ins=f["instructions"]
    require(ins and ins[0][0]==f["va"] and len(ins)<=400,"bounded initializer trace")
    stores=[]
    for i,(addr,op) in enumerate(ins):
        if re.match(r"mov\s+(?:DWORD PTR )?\[[^\]]+\+0x2c\]\s*,",op,re.I):
            stores.append(dict(va=addr,instruction=op,window=ins[max(i-8,0):i+3]))
    callers=[];loaders=[]
    for fn in functions:
        seq=fn["instructions"]
        hits=[]
        for i,(addr,op) in enumerate(seq):
            m=DIRECT.fullmatch(op)
            if m and m[2]=="_NPC_setDefaultNPCCreate":
                hits.append(dict(va=addr,window=seq[max(0,i-7):i+6]))
        if hits:
            callers.append(dict(symbol=fn["symbol"],entry=fn["va"],sites=hits))
        if re.search(r"NPC_(?:read|load|init).*create|NPC.*create.*(?:read|load|init)",fn["symbol"],re.I):
            calls=[dict(va=addr,target=m[2]) for addr,op in seq if (m:=DIRECT.fullmatch(op))]
            loaders.append(dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),
                                calls=calls[:60]))
    require(len(callers)<=24 and len(loaders)<=40 and sum(len(x["sites"]) for x in callers)<=64,
            "bounded default call chain")
    return dict(initializer=dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(ins),
                                 trace_sha256=digest(json.dumps(ins,separators=(",",":")).encode()),
                                 instructions=ins,offset_2c_store_candidates=stores),
                call_sites=callers,loader_candidates=loaders)

def run(exe):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require(proof["run_id"]==51294306735 and proof["job_id"]==158453096231,"exact accepted generation receipt")
    old=proof["result"];rows=old["source_rows"]
    require(old["source_time_counts"]=={"MISSING":147,"ZERO":1} and len(rows)==148 and
            all(r["retained_cap_projection"]==1 for r in rows),"exact generation frontier")
    missing=[r for r in rows if r["time_status"]=="MISSING"]
    require(all(r["birth_rect"][:2]==r["birth_rect"][2:] for r in missing),"missing-time fixed geometry")
    gate=[f for f in old["compiled_functions"] if f["symbol"]=="_NPC_createCheckGenerateFromTime"]
    require(len(gate)==1 and gate[0]["entry"]==4772336 and
            [4772417,"mov    ecx,DWORD PTR [edx+ebx*1+0x2c]"] in gate[0]["instructions"],
            "exact time field offset")
    raw=exe.read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                          text=True,errors="replace",timeout=60))
    live=[f for f in funcs if f["symbol"]==gate[0]["symbol"]]
    require(len(live)==1 and digest(json.dumps(live[0]["instructions"],separators=(",",":")).encode())==gate[0]["trace_sha256"],
            "recheck original gate trace")
    return dict(schema="stoneage.character-npc.generation-default-screen.r1",**witnesses(funcs),
                missing_time_fixed_rows=147,explicit_zero_random_region_rows=1,
                missing_time_direction_counts=dict(Counter(str(r["direction"]) for r in missing)),
                native_default_proven=False,native_loader_path_proven=False,
                new_runtime_admissions=0,combat_enabled=False,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True)
    print(json.dumps(run(p.parse_args().exe),sort_keys=True))
