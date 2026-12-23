"""Original create-loader evidence and additive graphic reuse frontier.

Inspect the compiled loader before treating omitted time as zero.
The 147 original rows are screened against existing qualified image pairs;
no position, collision, role or lifecycle admission follows from this alone.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json,re,subprocess
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly,locate_literals
from tools.stoneage_character_npc_nonfixed_frontier import SPAWN_BYTES,SPAWN_SHA

GRAPHICS_BYTES=747591
GRAPHICS_SHA="75846bbf82b0a84ca6f375725ef6c5f01c459df47cb7f50df2a08775f60f17f7"

def digest(raw):return sha256(raw).hexdigest()

def exact(path,n,h):
    raw=Path(path).read_bytes()
    require(len(raw)==n and digest(raw)==h,"exact derived report identity")
    return json.loads(raw)

def graphic_frontier(rows,spawn,graphics):
    require(graphics["spawn_report_sha256"]==SPAWN_SHA,"accepted graphics source identity")
    pairs={(r["graphic"],r["direction"]):r for r in graphics["rows"]}
    require(len(pairs)==len(graphics["rows"])==321,"exact accepted graphic pair extent")
    cells=defaultdict(list)
    for r in spawn["candidates"]:
        cells[(r["floor"],*r["birth_rect"][:2])].append([r["source_ref"],r["ordinal"]])
    own=Counter((r["floor"],*r["birth_rect"][:2]) for r in rows)
    out=[]
    for r in rows:
        g,d=r["graphic"],r["direction"];cell=(r["floor"],*r["birth_rect"][:2])
        candidate=pairs.get((g,d))
        status="RAW_DIRECTION_HELD" if d not in range(8) else "PAIR_NOT_PREVIOUSLY_QUALIFIED" if candidate is None else "PAIR_REUSABLE_STRICT" if candidate["material"] is not None else "PAIR_PREVIOUSLY_HELD"
        out.append(dict(key=r["key"],block_sha256=r["block_sha256"],floor=r["floor"],
                        point=list(r["birth_rect"][:2]),role=r["role"],graphic=g,direction=d,
                        graphic_status=status,prior_pair_status=None if candidate is None else candidate["status"],
                        existing_fixed_source_keys=cells[cell],same_batch_cell_count=own[cell],
                        runtime_admitted=False))
    return out

def loader_witnesses(functions,literals,accepted):
    by_name={f["symbol"]:f for f in functions}
    out=[]
    for old in accepted["loader_candidates"]:
        f=by_name[old["symbol"]];ins=f["instructions"]
        require(f["va"]==old["entry"] and len(ins)==old["instruction_count"] and
                digest(json.dumps(ins,separators=(",",":")).encode())==old["trace_sha256"],
                "accepted compiled loader identity")
        # Exact references to time/createnum and zero stores with structure
        # offset 0x2c. Stack-relative initializer may be inlined; retain bounded
        # prologue and relevant windows, not an inferred dataflow.
        sites=[]
        for i,(va,op) in enumerate(ins):
            values={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
            tags=[k for k,v in literals.items() if values&{x["va"] for x in v}]
            if re.search(r"\[[^\]]+\+0x2c\]",op,re.I):tags.append("STRUCTURE_OFFSET_2C")
            if tags:sites.append(dict(va=va,tags=tags,window=ins[max(0,i-10):i+11]))
        require(len(sites)<=80,"bounded loader reference extent")
        out.append(dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(ins),
                        trace_sha256=old["trace_sha256"],prologue=ins[:150],
                        reference_windows=sites,epilogue=ins[-25:]))
    return out

def run(exe,spawn,graphics):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-DEFAULT-CI-20261223.json","64208b9021a7c73d5f242a4e65d659385e38ff95")
    require(receipt["run_id"]==51295762151 and receipt["job_id"]==158457965216,"accepted default receipt")
    proof=receipt["result"]
    require(proof["initializer"]["entry"]==4767248 and proof["initializer"]["offset_2c_store_candidates"][0]["instruction"]=="mov    DWORD PTR [ecx+0x2c],0x0" and not proof["call_sites"],
            "exact original standalone default write")
    generation=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    missing=[r for r in generation["result"]["source_rows"] if r["time_status"]=="MISSING"]
    require(len(missing)==147 and all(r["retained_cap_projection"]==1 and r["birth_rect"][:2]==r["birth_rect"][2:] for r in missing),"exact missing-time single-cell scope")
    s=exact(spawn,SPAWN_BYTES,SPAWN_SHA);g=exact(graphics,GRAPHICS_BYTES,GRAPHICS_SHA)
    rows=graphic_frontier(missing,s,g)
    raw=exe.read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    base,pieces=sections(raw)
    literals=locate_literals(raw,base,pieces,keys=(b"time",b"createnum"))
    result=loader_witnesses(funcs,literals,proof)
    return dict(schema="stoneage.character-npc.generation-loader-frontier.r1",source_rows=rows,
                graphic_status_counts=dict(Counter(r["graphic_status"] for r in rows)),
                prior_fixed_cell_overlap=sum(bool(r["existing_fixed_source_keys"]) for r in rows),
                within_batch_overlap=sum(r["same_batch_cell_count"]>1 for r in rows),
                literal_locations=literals,loader_witnesses=result,
                native_loader_path_proven=False,new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","spawn","graphics","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.spawn,a.graphics)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("source_rows","loader_witnesses")},
                      "loader_witnesses":[{k:v for k,v in w.items() if k not in ("prologue","epilogue")} for w in r["loader_witnesses"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
