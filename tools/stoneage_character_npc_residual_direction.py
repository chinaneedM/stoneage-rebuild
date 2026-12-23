"""Eight original abnormal direction fields and same-cell generation evidence.
No inferred normalization, random placement, precedence, or runtime admission.
"""
import argparse,json,re,subprocess
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_spawn_qualification import source_direction
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly,locate_literals

def digest(raw):return sha256(raw).hexdigest()

def shape(entries):
    values=[v for k,v in entries if k==b"dir"]
    if not values:return dict(field_status="MISSING",occurrences=[])
    result=[]
    for v in values:
        try:t=v.decode("cp950","strict");token=t.strip()
        except UnicodeDecodeError:t=None;token=None
        m=re.match(r"^[+-]?[0-9]+",token or "")
        result.append(dict(bytes=len(v),sha256=digest(v),numeric_prefix=int(m[0]) if m else None,
                           complete_integer=bool(token and re.fullmatch(r"[+-]?[0-9]+",token)),
                           cp950_decoded=t is not None))
    return dict(field_status="DUPLICATE" if len(values)>1 else "PRESENT",occurrences=result)

def trace(fn,vas):
    seq=fn["instructions"];sites=[];calls=[]
    for i,(addr,op) in enumerate(seq):
        vals={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
        tags=[k for k,v in vas.items() if vals&v]
        m=DIRECT.fullmatch(op)
        if m:
            calls.append(dict(va=addr,target=m[2]))
            if re.search(r"atoi|strtol|strcasecmp|searchCreatePoint|DefaultChar|initCharOneArray",m[2],re.I):tags.append("PARSER_OR_GENERATION_CALL")
        if tags:sites.append(dict(va=addr,tags=tags,window=seq[max(0,i-8):i+9]))
    require(len(sites)<=160,"bounded native evidence")
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),sites=sites,
                direct_calls=calls[:100],instructions=seq if len(seq)<=120 else None)

def run(npc,exe,report):
    accepted=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-PLACEMENT-GRAPHICS-CI-20261223.json","d277963160e38f0c2708f12fc3d55c1ab7dab803")
    require(accepted["run_id"]==51333422262 and accepted["job_id"]==158586174265,"accepted residual receipt")
    p=accepted["result"];data=exact(Path(report).read_bytes(),p["report_bytes"],p["report_sha256"])
    require(data["source_rows"]==28 and data["strict_graphic_rows"]==21 and data["overlap_rows"]==20,"exact residual scope")
    bad=[r for r in data["rows"] if r["graphic_status"]=="RAW_DIRECTION_HELD"]
    require(len(bad)==7,"seven residual directions")
    gen=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    extra=[r for r in gen["result"]["source_rows"] if r["direction"]==8]
    require(len(extra)==1 and extra[0]["key"]==["poru/poru02.create",9],"one held generation direction")
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();out=[]
    for r in bad+extra:
        key=tuple(r["key"]);ref,ordinal=key;s=source[key]
        f=owner_path(npc,ref);raw=f.read_bytes();pin=files[ref]
        require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4]==r["block_sha256"],"exact original source")
        entries=list(iter_blocks(f))[ordinal]
        require(source_direction(dict(entries))==r["direction"],"exact raw direction")
        out.append(dict(key=list(key),floor=r["floor"],graphic=r["graphic"],direction=r["direction"],**shape(entries)))
    require(Counter(str(r["direction"]) for r in out)=={"8":3,"46":1,"None":4},"exact abnormal direction domain")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original binary")
    base,pieces=sections(raw);literals=locate_literals(raw,base,pieces,keys=(b"dir",b"Dir",b"DIR",b"borncenter",b"borncorner",b"createnum"))
    vas={k:{r["va"] for r in v} for k,v in literals.items()}
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    names=("_NPC_setDefaultNPCCreate","_NPC_readNPCCreateFiles","_NPC_generateLoop")
    require(all(n in byname for n in names),"original creation chain")
    traced={n:trace(byname[n],vas) for n in names}
    old=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-DEFAULT-CI-20261223.json","64208b9021a7c73d5f242a4e65d659385e38ff95")["result"]
    require(traced[names[0]]["trace_sha256"]==old["initializer"]["trace_sha256"] and traced[names[1]]["trace_sha256"]==next(x["trace_sha256"] for x in old["loader_candidates"] if x["symbol"]==names[1]),"same accepted native defaults and loader")
    placement=[r for r in data["rows"] if r["other_source_keys"]]
    groups=defaultdict(set)
    for r in placement:
        cell=(r["floor"],*r["birth_rect"][:2])
        groups[cell].add(tuple(r["key"]))
        groups[cell].update(tuple(k) for k in r["other_source_keys"])
    return dict(schema="stoneage.character-npc.residual-direction.r1",direction_rows=out,
                raw_direction_counts=dict(Counter(str(r["direction"]) for r in out)),overlap_source_rows=len(placement),
                overlap_cells=[dict(cell=list(k),source_keys=[list(x) for x in sorted(v)]) for k,v in sorted(groups.items())],
                literal_locations=literals,traces=traced,
                normalized_directions=0,overlap_precedence_verified=False,native_direction_behavior_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.exe,a.report);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("traces","literal_locations")},
                      "trace_summary":{k:{a:b for a,b in v.items() if a not in ("sites","instructions","direct_calls")} for k,v in r["traces"].items()},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
