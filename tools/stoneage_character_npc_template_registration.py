"""Read exact original data registration rows and lookup instruction evidence.

Do not execute original callbacks, infer collision flags or create entities.
The 17-pointer record shape is a hypothesis checked against all strings and
the original search/copy instructions, not a native loader execution claim.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_template_native_screen import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,DIRECT
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals

NATIVE_BYTES=74166
NATIVE_SHA="c1d6f916ac715f632833e77b7cab81420df535d06c7c55791990e24bd3bf326e"
ROLES={"Quiz":("QuizInit","QuizTalked","QuizWindowTalked"),
       "Transmigration":("TransmigrationInit","TransmigrationTalked","TransmigrationWindowTalked"),
       "TranserMan":("TranserManInit","TranserManLoop","TranserManTalked","TranserManWindowTalked"),
       "Airplane":("AirInit","AirLoop","AirTalked"),"Bus":("BusInit","BusLoop","BusTalked")}

def digest(raw):return sha256(raw).hexdigest()

def va_bytes(raw,base,pieces,va,n):
    for _,rva,size,ptr,_ in pieces:
        rel=va-base-rva
        if 0<=rel and rel+n<=size:return raw[ptr+rel:ptr+rel+n]
    return None

def ascii_string(raw,base,pieces,va):
    if not va:return None
    for _,rva,size,ptr,flags in pieces:
        rel=va-base-rva
        if 0<=rel<size and not flags&0x20000000:
            data=raw[ptr+rel:ptr+min(size,rel+97)]
            b,sep,_=data.partition(b"\0")
            if sep and re.fullmatch(rb"[A-Za-z_][A-Za-z_0-9]*|",b):
                return b.decode("ascii")
    return None

def read_row(raw,base,pieces,va,role):
    b=va_bytes(raw,base,pieces,va,17*4)
    if b is None:return None
    values=struct.unpack("<17I",b)
    strings=[ascii_string(raw,base,pieces,v) for v in values]
    if strings[0]!=role or any(s is None for s in strings):return None
    # A full exact string vector is required, including blank callback slots.
    callbacks=tuple(s for s in strings[1:] if s)
    expected=ROLES[role]
    return dict(row_va=va,record_sha256=digest(b),strings=strings,
                callback_names=list(callbacks),expected_shape_matches=callbacks==expected)

def registration_rows(raw,base,pieces,literals):
    out={}
    for role in ROLES:
        candidates=[]
        for hit in literals[role]:
            needle=struct.pack("<I",hit["va"])
            for name,rva,size,ptr,flags in pieces:
                if flags&0x20000000:continue
                data=raw[ptr:ptr+size]
                off=data.find(needle)
                while off>=0:
                    if (rva+off)%4==0:
                        row=read_row(raw,base,pieces,base+rva+off,role)
                        if row is not None:candidates.append(row)
                    off=data.find(needle,off+1)
        require(len(candidates)<=16,"bounded original registration row candidates")
        out[role]=candidates
    return out

def trace(fn):
    seq=fn["instructions"];calls=[]
    for i,(addr,op) in enumerate(seq):
        m=DIRECT.fullmatch(op)
        if m:calls.append(dict(va=addr,target=m[2],window=seq[max(0,i-3):i+2]))
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),
                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),calls=calls[:80],
                instructions=seq if len(seq)<=350 else None)

def run(exe,report):
    prior=exact(Path(report).read_bytes(),NATIVE_BYTES,NATIVE_SHA)
    require(prior["source_rows"]==116 and prior["structural_eligible_rows"]==87 and
            len(prior["compiled_symbols"])==37 and prior["data_pointer_candidates"]==4,"accepted native screen identity")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    literals=locate_literals(raw,base,pieces,keys=tuple(k.encode("ascii") for k in ROLES))
    rows=registration_rows(raw,base,pieces,literals)
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    wanted=("_NPC_searchFunctionSet","_NPC_copyFunctionSetToChar","_NPC_setDefaultNPCTemplate",
            "_NPC_templateGetTemplateIndex","_NPC_readTemplateFile","_NPC_generateLoop")
    require(all(k in byname for k in wanted),"exact original template chain symbols")
    traces={k:trace(byname[k]) for k in wanted}
    old={r["symbol"]:r for r in prior["focused_functions"]}
    require(all(traces[k]["trace_sha256"]==old[k]["trace_sha256"] for k in wanted),"unchanged original trace")
    # Static address/stride witnesses only: whether search uses this row
    # layout and whether the native initializer applies it need separate proof.
    search=byname["_NPC_searchFunctionSet"]["instructions"]
    copy=byname["_NPC_copyFunctionSetToChar"]["instructions"]
    stride_candidates=[list(i) for i in search+copy if re.search(r"\b0x44\b|\b0x11\b",i[1])]
    callback_symbols={}
    for role,expected in ROLES.items():
        callback_symbols[role]={name:["_NPC_"+name in byname,byname.get("_NPC_"+name,{}).get("va")] for name in expected}
    return dict(schema="stoneage.character-npc.template-registration.r1",
                original_template_rows=116,registration_candidates=rows,
                exact_shape_matches={k:sum(r["expected_shape_matches"] for r in v) for k,v in rows.items()},
                compiled_callback_symbols=callback_symbols,search_copy_stride_candidates=stride_candidates,
                traces=traces,casefold_search_call_candidates=[r for r in traces["_NPC_searchFunctionSet"]["calls"] if "strcasecmp" in r["target"].lower()],
                missing_name_rows=28,nonempty_name_empty_template_rows=58,structural_eligible_rows=87,
                native_loader_execution_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k!="traces"},
                      "trace_summaries":{k:{a:b for a,b in v.items() if a not in ("instructions","calls")} for k,v in r["traces"].items()},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
