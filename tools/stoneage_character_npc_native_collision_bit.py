"""Original compiled collision-bit consumers and generation-time writes.

A constant fourth flag argument and direct byte test are static evidence.
Do not infer execution or silently admit new entities from absence of evidence.
"""
import argparse,json,re,subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_default_flag_data import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly,witness,window

def digest(raw):return sha256(raw).hexdigest()

def argument3(seq,i):
    # The original getter loads its fourth cdecl argument from ebp+0x14.
    # Reject intervening call or unknown overwrite rather than extrapolate.
    for a,op in reversed(seq[max(0,i-20):i]):
        if op.startswith("call"):break
        m=re.match(r"mov\s+DWORD PTR \[esp\+0xc\],\s*(0x[0-9a-fA-F]+|[a-z0-9]+)$",op)
        if m:return int(m[1],16) if m[1].startswith("0x") else None
    return None

def bit_access(op):
    return bool(re.search(r"(?:test|and|or|mov|bt|bts|btr)\s+.*\[[^\]]*\+0x4bc\]",op,re.I))

def scan(functions):
    direct=Counter();constant=[];inlined=[];unknown=Counter()
    for f in functions:
        seq=f["instructions"];name=f["symbol"]
        for i,(va,op) in enumerate(seq):
            if re.search(r"\bcall\s+.*<__CHAR_(?:get|set)Flg>",op):
                direct[name]+=1
                val=argument3(seq,i)
                if val==3:
                    constant.append(dict(symbol=name,va=va,operation=op,window=window(seq,i,10,10)))
                elif val is None:unknown[name]+=1
            if bit_access(op):
                inlined.append(dict(symbol=name,va=va,operation=op,window=window(seq,i,5,8)))
    require(len(constant)<=500 and len(inlined)<=500,"bounded full executable flag evidence")
    return direct,constant,inlined,unknown

def run(exe,report):
    accepted=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-TYPE-FLAGS-CI-20261223.json","6f3f6d80bcfa2ffd741778e7613188140e5eea41")["result"]
    prior=exact(Path(report).read_bytes(),accepted["report_bytes"],accepted["report_sha256"])
    require(len(prior["table_rows"])==53 and all(r["flag_bytes"]=="3f8000" and r["bit3"] for r in prior["table_rows"])
            and prior["fallback"]["flag_bytes"]=="3f8000" and prior["fallback"]["bit3"],"exact original default flag records")
    require(prior["template_variant_count"]==10 and all(v["source_type_kind"]=="MISSING" for rows in prior["templates"].values() for v in rows),"exact omitted type source")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in functions}
    direct,constant,inlined,unknown=scan(functions)
    relevant=lambda r:bool(re.search(r"MAP|NPC_generate|NPC_searchCreatePoint|CHAR_.*(?:move|walk|collision|over)",r["symbol"],re.I))
    consumers=[r for r in constant+inlined if relevant(r)]
    # Preserve native generation/default initialization and actual map routines.
    symbols=[n for n in byname if re.search(r"^_?(?:MAP_.*(?:walk|over|collision)|NPC_(?:generateLoop|searchCreatePoint|setDefaultNPCTemplate|readTemplateFile)|CHAR_initCharOneArray)$",n,re.I)]
    chains={n:dict(witness(byname[n]),instructions=byname[n]["instructions"] if len(byname[n]["instructions"])<=180 else None) for n in symbols}
    require(len(chains)<=50,"bounded native chain")
    return dict(schema="stoneage.character-npc.native-collision-bit.r1",default_records=53,default_bit3=True,
                constant_flag3_sites=constant,inlined_flag_offset_sites=inlined,collision_candidates=consumers,
                direct_call_counts=dict(direct),unresolved_argument_counts=dict(unknown),chains=chains,
                native_collision_execution_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("constant_flag3_sites","inlined_flag_offset_sites","collision_candidates","direct_call_counts","unresolved_argument_counts","chains")},
                      "constant_flag3_count":len(r["constant_flag3_sites"]),
                      "inlined_flag_offset_count":len(r["inlined_flag_offset_sites"]),
                      "collision_candidates":[{k:v for k,v in x.items() if k!="window"} for x in r["collision_candidates"]],
                      "chain_symbols":list(r["chains"]),
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
