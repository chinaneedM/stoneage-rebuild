"""Original binary screen for empty and duplicate NPC template roles.

Separate template defaults, lookup/copy, create overrides and role registration.
Instruction/string evidence is not executed native behavior.
"""
import argparse,json,re,struct,subprocess
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals,parse_disassembly
from tools.stoneage_character_npc_visual_layer import exact

REPORT_BYTES=297915
REPORT_SHA="2c6dcb9baf1ceda973e5309763df6b92e70d5b3cf3ee94bfeba31e07176ba0ca"
LITERALS=(b"Quiz",b"quiz",b"QUIZ",b"transmigration",b"Transmigration",b"TRANSMIGRATION",b"TranserMan",b"transerman",b"TRANSERMAN",b"functionset",b"FunctionSet",b"FUNCTIONSET")
FOCUS=re.compile(r"^_?NPC_(?:.*(?:template|functionset|copyfunction)|generate(?:Loop)?$|.*(?:quiz|transmigration|transerman))",re.I)

def digest(raw):return sha256(raw).hexdigest()

def trace_summary(functions,vas):
    focused=[];references=[]
    for f in functions:
        seq=f["instructions"]
        if FOCUS.search(f["symbol"]):
            calls=[];stores=[]
            for i,(addr,op) in enumerate(seq):
                m=DIRECT.fullmatch(op)
                if m:calls.append(dict(va=addr,target=m[2]))
                if re.match(r"mov\s+(?:DWORD PTR |BYTE PTR )?\[[^\]]+\]\s*,\s*(?:0xffffffff|0x0|0x1)$",op,re.I):
                    stores.append(dict(va=addr,instruction=op,window=seq[max(0,i-3):i+2]))
            focused.append(dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(seq),
                                trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),
                                direct_calls=calls[:80],default_store_candidates=stores[:24],
                                complete_instructions=seq if len(seq)<=100 else None))
        for addr,op in seq:
            vals={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
            if vals&vas:references.append(dict(symbol=f["symbol"],va=addr,values=sorted(vals&vas)))
    require(len(focused)<=100 and len(references)<=400,"bounded original template screen")
    return focused,references

def run(exe,report):
    data=exact(Path(report).read_bytes(),REPORT_BYTES,REPORT_SHA)
    require(data["source_rows"]==116 and data["strict_graphic_rows"]==116 and
            data["classification_counts"]=={"DUPLICATE_IDENTICAL_PARSED_FIELDS":30,"EMPTY_ROLE_WITHOUT_DIRECT_CALLBACK":86},
            "exact accepted graphics/template scope")
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-FRONTIER-CI-20261223.json","caf1b8744c803b6f92081ddaee3753595f51fd94")
    require(proof["result"]["source_template_counts"]=={"npc_transmigration":1,"npcgen_mugon":86,"npcgen_quiz":22,"transman":7},"exact source template classes")
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw)
    literal=locate_literals(raw,base,pieces,keys=LITERALS)
    vas={r["va"] for rows in literal.values() for r in rows}
    require(len(vas)<=100,"bounded template literal scope")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                           text=True,errors="replace",timeout=60))
    focused,refs=trace_summary(funcs,vas)
    names={f["va"]:f["symbol"] for f in funcs};pointers=[]
    for section,rva,n,ptr,flags in pieces:
        if flags&0x20000000:continue
        blob=raw[ptr:ptr+n]
        for va in sorted(vas):
            needle=struct.pack("<I",va);off=blob.find(needle)
            while off>=0:
                if (rva+off)%4==0:
                    adjacent=[]
                    for pos in range(off-32,off+33,4):
                        if 0<=pos<=n-4:
                            val=struct.unpack_from("<I",blob,pos)[0]
                            if val in names:adjacent.append([base+rva+pos,names[val]])
                    pointers.append(dict(section=section,va=base+rva+off,literal_va=va,nearby_function_entries=adjacent))
                off=blob.find(needle,off+1)
    require(len(pointers)<=200,"bounded template registration pointer candidates")
    rows=data["rows"]
    summary=dict(schema="stoneage.character-npc.template-native-screen.r1",
                 source_rows=116,source_template_counts=proof["result"]["source_template_counts"],
                 structural_eligible_rows=sum(not r["remaining_structural_issues"] for r in rows),
                 original_graphic_rows=116,compiled_symbols=[r["symbol"] for r in focused],
                 literal_counts={k:len(v) for k,v in literal.items()},instruction_literal_references=len(refs),
                 data_pointer_candidates=len(pointers),
                 residual_by_template={token:dict(Counter(i for r in rows if r["template_token"]==token for i in r["remaining_structural_issues"]))
                                       for token in proof["result"]["source_template_counts"]},
                 native_template_lookup_verified=False,native_role_registration_verified=False,
                 native_overability_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                 combat_enabled=False,raw_assets_published=False)
    return dict(summary,focused_functions=focused,literal_references=refs,data_pointers=pointers,literals=literal)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("focused_functions","literal_references","data_pointers","literals")},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
