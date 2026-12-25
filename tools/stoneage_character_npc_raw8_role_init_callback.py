"""Bind the three literal dir8 sources to original role init callbacks.
Bound original registration records and compiled callback traces only;
no inferred direction correction, native callback execution or admission.
"""
import argparse,json,re,struct,subprocess
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_direction_parser_replay import originals,EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_template_registration import va_bytes,ascii_string
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks

ROLES=("WarpMan","ExChangeMan")
KEYS=(("genout/500npc_m.create",19),("genout/500npc_m.create",36),("poru/poru02.create",9))
def digest(b):return sha256(b).hexdigest()

def source_rows(npc):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")["result"]
    originals(npc,proof)
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    joins=indexed(read("STONEAGE-CHARACTER-NPC-MODULE-04-SAME-CARRIER-GRAPHIC-FUNCTION-JOIN-R1.json")["create_source_rows"])
    out=[]
    for key,role in zip(KEYS,("WarpMan","WarpMan","ExChangeMan")):
        r=src[key];require(r[10]==8 and joins[key][2]==role and len(r[13])==1,"exact source role join")
        ref,ordinal=r[13][0];p=owner_path(Path(npc).resolve(),ref);b=p.read_bytes();pin=files[ref]
        require((len(b),digest(b))==(pin[1],pin[2]),"exact template file identity")
        fields=dict(list(iter_blocks(p))[ordinal])
        require(fields[b"templatename"].lower()==r[11].encode("ascii") and fields[b"functionset"].decode("ascii")==role,"exact original template role")
        out.append(dict(key=list(key),floor=r[5],graphic=r[6],raw_direction=8,role=role,template=[ref,ordinal],template_file_sha256=pin[2]))
    return out

def registrations(raw,base,pieces):
    literals=locate_literals(raw,base,pieces,keys=tuple(x.encode("ascii") for x in ROLES))
    result={}
    for role in ROLES:
        found={}
        for hit in literals[role]:
            needle=struct.pack("<I",hit["va"])
            for _,rva,n,ptr,flags in pieces:
                if flags&0x20000000:continue
                data=raw[ptr:ptr+n];off=data.find(needle)
                while off>=0:
                    if (rva+off)%4==0:
                        va=base+rva+off;b=va_bytes(raw,base,pieces,va,68)
                        if b is not None:
                            ss=[ascii_string(raw,base,pieces,v) for v in struct.unpack("<17I",b)]
                            if ss[0]==role and all(v is not None for v in ss):
                                found[va]=dict(va=va,record_sha256=digest(b),strings=ss)
                    off=data.find(needle,off+1)
        require(len(found)<=16,"bounded registration candidates")
        result[role]=list(found.values())
    return result

def summarize(fn):
    seq=fn["instructions"];calls=[]
    for i,(va,op) in enumerate(seq):
        if op.startswith("call"):
            calls.append(dict(va=va,instruction=op,window=seq[max(0,i-10):i+2]))
    require(len(calls)<=120,"bounded callback calls")
    return dict(symbol=fn["symbol"],entry=fn["va"],instruction_count=len(seq),trace_sha256=digest(json.dumps(seq,separators=(",",":")).encode()),calls=calls,
                instructions=seq if len(seq)<=300 else None)

def run(npc,exe):
    sources=source_rows(npc);raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    base,pieces=sections(raw);rows=registrations(raw,base,pieces)
    fs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in fs};roles={}
    for role in ROLES:
        matches=[r for r in rows[role] if r["strings"][1] and "_NPC_"+r["strings"][1] in byname]
        require(len(matches)==1,"unique exact role init registration")
        row=matches[0];name="_NPC_"+row["strings"][1];cb=summarize(byname[name])
        helpers={}
        for call in cb["calls"]:
            m=re.fullmatch(r"call\s+[0-9a-f]+\s+<([^>]+)>",call["instruction"])
            if m and m[1] in byname and re.search(r"CHAR|NPC",m[1]) and m[1]!=name:
                f=byname[m[1]]
                helpers[m[1]]=dict(entry=f["va"],instruction_count=len(f["instructions"]),
                                    trace_sha256=digest(json.dumps(f["instructions"],separators=(",",":")).encode()))
        roles[role]=dict(registration=row,init=cb,immediate_helpers=helpers)
    return dict(schema="stoneage.character-npc.raw8-role-init-callback.r1",source_rows=sources,roles=roles,
                original_callback_registration_verified=True,native_role_callbacks_executed=False,
                native_final_direction_verified=False,normalized_directions=0,new_runtime_admissions=0,
                quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.exe);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**r,"report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
