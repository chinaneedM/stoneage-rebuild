"""Inspect exact original character initialization and integer field routes.

The earlier replay proves create+0x24 -> init buffer+0x20. This report
retains the entire bounded initializer and actual getter/setter candidates,
not a modulo-8 inference from the descendant source. No native process run.
"""
import argparse,json,re,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_direction_parser_replay import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly,require

INIT="_CHAR_initCharOneArray"
INIT_PIN=(4388400,183,"b01ffbe8adc707f7fab76f767d3f402416f5aef32e37f770361da555d931a789")
DIRECT=re.compile(r"call\s+([0-9a-f]+)\s+<([^>]+)>")
FIELD=re.compile(r"\[[^\]]+\+0x(?:20|1c)\]|\b(?:and|sar|shr|idiv|div|rem)\b|(?:0x7\b|0x8\b)|validat|direction|dir",re.I)

def digest(raw):return sha256(raw).hexdigest()

def inspect(fn,full_limit):
    seq=fn["instructions"]
    calls=[];sites=[]
    for i,(va,op) in enumerate(seq):
        m=DIRECT.fullmatch(op)
        if m:
            calls.append(dict(va=va,target=m[2],window=seq[max(0,i-12):i+3]))
        if FIELD.search(op):
            sites.append(dict(va=va,window=seq[max(0,i-2):i+3]))
    require(len(calls)<=120 and len(sites)<=240,"bounded exact function trace")
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),
                instructions=seq if len(seq)<=full_limit else None,
                calls=calls,field_candidates=sites)

def run(exe):
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original binary")
    fs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in fs}
    init=inspect(byname[INIT],220)
    require((init["entry"],init["instruction_count"],init["trace_sha256"])==INIT_PIN,"exact accepted initializer")
    memcpy=[c for c in init["calls"] if c["target"]=="_memcpy"]
    require(any(c["va"]==4388755 for c in memcpy),"exact prior copy site")
    names=("_CHAR_getInt","__CHAR_setInt","_CHAR_setInt","_CHAR_getCharPointer","_CHAR_getDefaultChar","_CHAR_getDXDY","_CHAR_getDX","_CHAR_getDY","_NPC_SignBoardInit","_NPC_TownPeopleInit")
    selected={n:inspect(byname[n],240) for n in names if n in byname}
    require("_CHAR_getInt" in selected and any(n in selected for n in ("__CHAR_setInt","_CHAR_setInt")),"original field accessor routes")
    # Keep named direction-validation helpers separate from near-name guesses.
    named=[dict(symbol=f["symbol"],entry=f["va"],instructions=len(f["instructions"]))
           for f in fs if re.search(r"validat.*dir|(?:^|_)CHAR_.*(?:Direction|Dir)$",f["symbol"],re.I)]
    require(len(named)<=100,"bounded original direction symbol list")
    return dict(schema="stoneage.character-npc.native-direction-initializer-route.r1",initializer=init,
                exact_copy_sites=memcpy,accessor_routes=selected,named_direction_helpers=named,
                prior_buffer_offset=32,native_final_direction_verified=False,normalized_directions=0,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.exe);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    # Output the original initializer instructions and exact copy windows,
    # plus bounded getter/setter summaries for the next executable fixture.
    print(json.dumps(dict(schema=r["schema"],initializer_instructions=r["initializer"]["instructions"],
                          exact_copy_sites=r["exact_copy_sites"],
                          accessor_routes={k:{a:b for a,b in v.items() if a not in ("field_candidates","calls")} for k,v in r["accessor_routes"].items()},
                          named_direction_helpers=r["named_direction_helpers"],report_bytes=len(raw),report_sha256=digest(raw),
                          native_final_direction_verified=False,new_runtime_admissions=0),sort_keys=True))
