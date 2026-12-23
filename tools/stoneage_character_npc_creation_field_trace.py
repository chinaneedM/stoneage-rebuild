"""Bound original direction parser and default flag copy witnesses.
No execution of native server, no normalization or collision admission.
"""
import argparse,json,re,subprocess,struct
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_residual_direction import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,DIRECT
from tools.stoneage_character_npc_template_registration import va_bytes

def digest(raw):return sha256(raw).hexdigest()

def window(seq,i,before=8,after=12):
    return seq[max(0,i-before):i+after+1]

def direction_sites(seq,addresses):
    out=[]
    for i,(va,op) in enumerate(seq):
        nums={int(s,16) for s in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
        if nums&addresses:
            out.append(dict(va=va,literal_addresses=sorted(nums&addresses),instructions=window(seq,i,5,42)))
    require(len(out)<=16,"bounded direction literal references")
    return out

def witness(fn):
    seq=fn["instructions"]
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()))

def run(exe,direction,init):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    old=receipt["result"];prior=exact(Path(direction).read_bytes(),old["report_bytes"],old["report_sha256"])
    ini=exact(Path(init).read_bytes(),133210,"f49c9b682d8f9f6fe30c4b133d76f4f36ed54d2d1b3a29c610116469c2c4c537")
    require(len(prior["direction_rows"])==8 and len(prior["overlap_cells"])==10 and ini["registered_roles"]==5,"accepted evidence scopes")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in functions}
    loader=byname["_NPC_readNPCCreateFiles"]
    default=byname["_NPC_setDefaultNPCCreate"]
    require(witness(loader)["trace_sha256"]==old["trace_summary"][loader["symbol"]]["trace_sha256"]
            and witness(default)["trace_sha256"]==old["trace_summary"][default["symbol"]]["trace_sha256"],"same native creation traces")
    dirvas={r["va"] for k in ("dir","Dir","DIR") for r in prior["literal_locations"][k]}
    sites=direction_sites(loader["instructions"],dirvas)
    getter=byname["_CHAR_getDefaultChar"];initchar=byname["_CHAR_initCharOneArray"]
    require(all(witness(f)["trace_sha256"]==ini["default_chain"][f["symbol"]]["trace_sha256"] for f in (getter,initchar)),"same accepted character initialization traces")
    # Direct flag accessors reveal compiled byte/bit calculation independently
    # of the descendant header. Do not assume header layout equals original.
    accessors={k:v for k,v in byname.items() if re.fullmatch(r"_+CHAR_(?:get|set)Flg",k)}
    require(len(accessors)<=8,"bounded original flag accessors")
    accesses={k:dict(witness(v),instructions=v["instructions"] if len(v["instructions"])<=180 else None) for k,v in accessors.items()}
    gseq=getter["instructions"];copy=[]
    for i,(va,op) in enumerate(gseq):
        if re.search(r"rep\s+movs|movsb|movsd|memcpy|memmove|\bmov\s+(?:BYTE PTR |WORD PTR )?\[[^\]]+\],(?:al|dl|cl|ax|dx|cx)$",op,re.I):
            copy.append(dict(va=va,instructions=window(gseq,i,6,7)))
    require(len(copy)<=100,"bounded default copy witnesses")
    ptrs=[]
    for va,op in gseq:
        for token in re.findall(r"\b0x([0-9a-fA-F]+)\b",op):
            addr=int(token,16)
            for name,rva,size,ptr,flags in pieces:
                if flags&0x20000000 or not 0<=addr-base-rva<size:continue
                data=va_bytes(raw,base,pieces,addr,64)
                if data is not None:ptrs.append(dict(instruction_va=va,reference_va=addr,section=name,bytes_sha256=digest(data),words=list(struct.unpack("<16I",data))))
    require(len(ptrs)<=100,"bounded original default data references")
    return dict(schema="stoneage.character-npc.creation-field-trace.r1",direction_source_rows=8,
                direction_literal_count=len(dirvas),direction_loader_sites=sites,
                create_initializer=dict(witness(default),instructions=default["instructions"]),
                default_character=dict(witness(getter),copy_sites=copy,data_references=ptrs),
                character_init=witness(initchar),flag_accessors=accesses,
                overlap_cells=10,native_direction_behavior_verified=False,native_overability_verified=False,
                normalized_directions=0,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","direction","init","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.direction,a.init)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("default_character","flag_accessors","create_initializer")},
                      "default_character_summary":{k:v for k,v in r["default_character"].items() if k not in ("copy_sites","data_references")},
                      "copy_site_count":len(r["default_character"]["copy_sites"]),
                      "default_data_reference_count":len(r["default_character"]["data_references"]),
                      "flag_accessor_summary":{k:{a:b for a,b in v.items() if a!="instructions"} for k,v in r["flag_accessors"].items()},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
