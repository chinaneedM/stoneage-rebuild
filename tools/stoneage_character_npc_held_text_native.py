"""Original native dialogue parser evidence for 27 remaining fixed text holds.

Seven exact files, fifteen absent files and five empty arguments remain distinct.
Do not infer text, select a random alternative, execute manor substitution or
publish original dialogue. Static instructions are not a native behavior test.
"""
import argparse,json,re,subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_held_text_shapes import run as source_shapes
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_template_native_screen import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,locate_literals,DIRECT

def digest(raw):return sha256(raw).hexdigest()

def trace(fn,addresses):
    seq=fn["instructions"];calls=[];sites=[]
    for i,(va,op) in enumerate(seq):
        m=DIRECT.fullmatch(op)
        if m:
            calls.append(dict(va=va,target=m[2]))
        nums={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
        if nums&addresses or (m and re.search(r"rand|StringFromIndex|Delim|Token|Manor|Window|read|fopen|fgets|strlen|strchr",m[2],re.I)):
            sites.append(dict(va=va,instructions=seq[max(0,i-8):i+9]))
    require(len(sites)<=100,"bounded dialogue trace")
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),calls=calls[:100],sites=sites)

def run(npc,exe):
    source=source_shapes(npc)
    require(len(source["rows"])==27 and source["missing_files"]==15 and source["empty_arguments"]==5 and source["exact_files_analyzed"]==7,"exact held dialogue scope")
    exact=[r for r in source["rows"] if r["source_kind"]=="EXACT_FILE"]
    require(all(r["shape"]["decode"]=="CP950_STRICT" for r in exact),"exact held file encoding")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    literals=locate_literals(raw,base,pieces,keys=(b"manorid",b"%manorid:",b"manorid:",b"TownPeople",b"SignBoard",b",",b"\\n"))
    addresses={r["va"] for rows in literals.values() for r in rows}
    require(len(addresses)<=300,"bounded dialogue literal scope")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    wanted=[f for f in funcs if re.search(r"NPC_(?:TownPeople|SignBoard)|getStringFromIndexWithDelim|count.*(?:Delim|Token)",f["symbol"],re.I)]
    require(len(wanted)<=40 and any("TownPeople" in f["symbol"] for f in wanted) and any("SignBoard" in f["symbol"] for f in wanted),"original role symbols")
    traces=[trace(f,addresses) for f in wanted]
    return dict(schema="stoneage.character-npc.held-text-native.r1",source_rows=27,source=source,
                exact_file_roles=dict(Counter(r["role"] for r in exact)),
                literal_counts={k:len(v) for k,v in literals.items()},compiled_symbols=[f["symbol"] for f in wanted],
                traces=traces,literals=literals,native_text_selection_verified=False,native_manor_substitution_verified=False,
                new_live_bindings=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.exe);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("traces","literals","source")},
                      "trace_summaries":[{k:v for k,v in t.items() if k not in ("sites","calls")} for t in r["traces"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
