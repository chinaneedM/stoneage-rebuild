"""Exact original CHAR_walk object traversal and collision branch evidence.

Find actual direct-address calls and local data flow, including inlined checks.
Do not infer a collision decision from a nearby unrelated constant.
"""
import argparse,json,re,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_original_flag_replay import EXE_BYTES,EXE_EXPECTED_SHA,ENTRY,parse_disassembly,witness,window

def digest(raw):return sha256(raw).hexdigest()

def scan(seq,targets):
    sites=[]
    for i,(va,op) in enumerate(seq):
        call=re.match(r"call\s+([0-9a-fA-F]+)(?:\s+<([^>]+)>)?$",op)
        reason=[]
        if call and int(call[1],16) in targets:reason.append("EXACT_TARGET")
        if re.search(r"\b(?:0x4bc|0x4b0|0x569b24|0x6c63f0|0x24a4)\b",op,re.I):reason.append("CHARACTER_FLAG_OR_ARRAY_ADDRESS")
        if re.search(r"\b(?:test|and|bt)\s+.*,(?:0x8|0x3)\b",op,re.I):reason.append("BIT_CANDIDATE")
        if reason:
            sites.append(dict(va=va,op=op,reasons=reason,window=window(seq,i,18,22)))
    return sites

def run(exe,report):
    prior=exact(Path(report).read_bytes(),100872,"39da60cc6f1943f373fc0ae060a253db5a90203fcf3cdb84ec331af1ae3d9b1d")
    require(prior["original_getter_cases"]==1836 and prior["invalid_getter_cases"]==5 and prior["movement_trace_count"]==12,"exact accepted replay scope")
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs};byaddr={f["va"]:f for f in funcs}
    previous={f["symbol"]:f for f in prior["movement_traces"]}
    walk=byname["_CHAR_walk"]
    require(walk["va"]==4604320 and len(walk["instructions"])==1851 and witness(walk)["trace_sha256"]==previous["_CHAR_walk"]["trace_sha256"],"exact accepted walk function")
    related={f["va"]:f["symbol"] for f in funcs if re.search(r"CHAR_.*(?:getFlg|setFlg|SameCoordinateObjects|walk|CheckIndex)|OBJECT_.*(?:Index|Type)|MAP_walkAble",f["symbol"],re.I)}
    related[ENTRY]="__CHAR_getFlg"
    direct=[]
    for va,op in walk["instructions"]:
        m=re.match(r"call\s+([0-9a-fA-F]+)(?:\s+<([^>]+)>)?$",op)
        if m:direct.append([va,int(m[1],16),m[2]])
    require(len(direct)==209,"exact original walk call scope")
    # Local helpers may have names unrelated to CHAR_walk. Examine the actual
    # direct call graph one level deep, not only a symbol-name pattern.
    callees={addr:byaddr[addr] for _,addr,_ in direct if addr in byaddr}
    require(len(callees)<=150,"bounded actual callee scope")
    result=[]
    for fn in [walk]+[callees[a] for a in sorted(callees) if a!=walk["va"]]:
        seq=fn["instructions"];sites=scan(seq,related)
        if sites:
            result.append(dict(witness(fn),sites=sites))
    require(sum(len(r["sites"]) for r in result)<=2500,"bounded evidence")
    return dict(schema="stoneage.character-npc.original-walk-branch.r1",walk_entry=walk["va"],
                walk_instructions=len(walk["instructions"]),walk_direct_calls=direct,
                direct_callee_count=len(callees),related_symbols=related,selected_functions=result,
                native_collision_execution_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("selected_functions","walk_direct_calls","related_symbols")},
                      "walk_sites":[{k:v for k,v in s.items() if k!="window"} for f in r["selected_functions"] if f["symbol"]=="_CHAR_walk" for s in f["sites"]],
                      "selected_summary":[dict(symbol=f["symbol"],entry=f["entry"],sites=len(f["sites"])) for f in r["selected_functions"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
