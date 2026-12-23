"""Exact 148 lifecycle source blocks and bounded original generation gate screen.

Never infer missing time from a descendant default, or execute original
generation or callbacks. Numeric negative, missing and malformed are distinct.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_character_npc_nonfixed_frontier import run as frontier
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

def digest(data):return sha256(data).hexdigest()

def scalar_shape(entries,field):
    found=[v for k,v in entries if k==field]
    if not found:return "MISSING",None
    if len(found)!=1:return "DUPLICATE",None
    raw=found[0]
    if not raw:return "EMPTY",None
    try:value=int(raw)
    except ValueError:return "NONINTEGER",None
    return ("NEGATIVE" if value<0 else "ZERO" if value==0 else "POSITIVE"),value

def source_rows(npc,spawn):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-NONFIXED-FRONTIER-CI-20261223.json","8e404c54d69cf7d0991a5c79df423858fad08c24")
    require(proof["run_id"]==51290150841 and proof["job_id"]==158439007881,"accepted nonfixed receipt")
    report=frontier(spawn);raw=json.dumps(report,sort_keys=True,separators=(",",":")).encode()
    require(len(raw)==proof["result"]["report_bytes"] and digest(raw)==proof["result"]["report_sha256"],"exact complete frontier report")
    wanted=[row for row in report["rows"] if row["lane"]=="GENERATION_LIFECYCLE_EVIDENCE"]
    require(len(wanted)==148,"exact lifecycle scope")
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();cache={};rows=[]
    for row in wanted:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        if ref not in cache:
            p=(npc/ref).resolve()
            require(p.is_relative_to(npc),"source outside NPC root")
            raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"exact create file")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref];entries=blocks[ordinal]
        require(digest(raw[s[2]:s[3]])==s[4]==row["block_sha256"],"exact original source block")
        status,value=scalar_shape(entries,b"time");cap_status,cap=scalar_shape(entries,b"createnum")
        # The retained spawn audit used dict(entries): preserve its final
        # occurrence projection without erasing duplicate source fields.
        fields=dict(entries)
        def final_int(field):
            try:return int(fields[field])
            except (KeyError,ValueError):return None
        projected_time=final_int(b"time");projected_cap=final_int(b"createnum")
        require(projected_time==row["respawn_time"] and projected_cap==row["population_cap"],
                "exact retained last-occurrence numeric projection")
        require((status=="DUPLICATE" or value==projected_time) and
                (cap_status=="DUPLICATE" or cap==projected_cap),"exact raw numeric source correspondence")
        flagged="RESPAWN_UNRESOLVED_OR_DISABLED" in row["issues"]
        require(flagged==(projected_time is None or projected_time<0),"accepted delay issue correspondence")
        rows.append(dict(key=list(key),floor=row["floor"],role=row["source_role"],
                         block_sha256=s[4],time_status=status,time_value=value,
                         cap_status=cap_status,population_cap=cap,
                         retained_time_projection=projected_time,retained_cap_projection=projected_cap,
                         time_field_occurrences=[dict(shape=scalar_shape([(k,v)],k)[0],numeric=scalar_shape([(k,v)],k)[1],sha256=digest(v)) for k,v in entries if k==b"time"],
                         cap_field_occurrences=[dict(shape=scalar_shape([(k,v)],k)[0],numeric=scalar_shape([(k,v)],k)[1],sha256=digest(v)) for k,v in entries if k==b"createnum"],
                         birth_rect=row["birth_rect"],move_rect=row["move_rect"],
                         graphic=row["graphic"],direction=row["direction"],issues=row["issues"]))
    require(sum("RESPAWN_UNRESOLVED_OR_DISABLED" in r["issues"] for r in rows)==147
            and sum("RANDOM_BIRTH_REGION" in r["issues"] for r in rows)==1,"generation hold scope")
    return rows

def compiled_summary(functions):
    names=re.compile(r"(?:NPC_createCheckGenerateFromTime|NPC_createInitTime|NPC_createCheckMaxEnemynum|NPC_createIncreaseEnemynum|NPC_createDecreaseEnemynum|NPC_generateLoop|NPC_searchCreatePoint)$",re.I)
    out=[]
    for f in functions:
        if not names.search(f["symbol"]):continue
        ins=f["instructions"]
        require(bool(ins) and ins[0][0]==f["va"] and len(dict(ins))==len(ins),"generation entry extent")
        calls=[dict(va=a,target=m[2]) for a,line in ins if (m:=DIRECT.fullmatch(line))]
        out.append(dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(ins),
                        trace_sha256=digest(json.dumps(ins,separators=(",",":")).encode()),
                        calls=calls[:40],
                        instructions=ins if "checkgeneratefromtime" in f["symbol"].lower() and len(ins)<=240 else None))
    require(len(out)<=16,"bounded generation functions")
    return out

def run(npc,spawn,exe):
    rows=source_rows(npc,spawn)
    raw=exe.read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable identity")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                text=True,errors="replace",timeout=60)
    compiled=compiled_summary(parse_disassembly(dis))
    return dict(schema="stoneage.character-npc.generation-source.r1",source_rows=rows,
                source_time_counts=dict(Counter(r["time_status"] for r in rows)),
                explicit_time_values=dict(Counter(str(r["time_value"]) for r in rows if r["time_value"] is not None)),
                role_counts=dict(Counter(r["role"] for r in rows)),
                floor_count=len({r["floor"] for r in rows}),compiled_functions=compiled,
                original_exe_sha256=EXE_EXPECTED_SHA,original_gate_execution_verified=False,
                native_loader_default_verified=False,new_runtime_admissions=0,
                combat_enabled=False,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("npc","spawn","exe"):p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.spawn,a.exe),sort_keys=True))
