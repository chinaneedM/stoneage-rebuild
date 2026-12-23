"""Bounded exact-carrier VipShop source and compiled registration screen.

Inspect seven fixed original source rows and original executable symbol/string
references. Never equate name presence or lack of a direct flag setter with
initial overability; no native code execution or entity admission.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_character_npc_world_census import PINS,read,indexed,require
from tools.stoneage_npc_world_graph_probe import iter_blocks,DIRECT_FUNC_KEYS
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES,DIRECT
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals,parse_disassembly

CREATE="my/vipshop/vipshop.create"
TEMPLATE="my/vipshop/vipshop.template"
LITERALS=(b"VipShop",b"VIPShop",b"Vipshop",b"vipshop")
GAP_PIN="858984adefb2f066a4adb958f1c6dfd89cb89df5"

def digest(raw):return sha256(raw).hexdigest()

def gather(npc):
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json",GAP_PIN)
    require(receipt["run_id"]==51282385859 and receipt["job_id"]==158412972584,"exact gap evidence")
    gaps={tuple(x["key"]):x for x in receipt["result"]["rows"] if x["role"]=="VipShop"}
    require(set(gaps)=={(CREATE,n) for n in range(2,9)},"seven exact original VIP placements")
    npc=Path(npc).resolve()
    ix=read(next(iter(PINS)));files={r[0]:r for r in ix["source_files"]};rows=indexed(ix["create_rows"])
    def rawfile(ref):
        p=(npc/ref).resolve()
        require(p.is_relative_to(npc),"source outside NPC root")
        raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]),"exact original source "+ref)
        return p,raw
    cp,raw=rawfile(CREATE);tp,_=rawfile(TEMPLATE)
    blocks=list(iter_blocks(cp));templates=list(iter_blocks(tp))
    require(len(blocks)==9 and len(templates)==1,"original VIP block extent")
    tf=dict(templates[0])
    require(tf.get(b"functionset")==b"VipShop" and tf.get(b"templatename",b"").lower()==b"vipshop"
            and not any(tf.get(k) for k in DIRECT_FUNC_KEYS),"original VIP template identity")
    out=[]
    for key,item in sorted(gaps.items()):
        src=rows[key];block=blocks[key[1]];fields=dict(block)
        require(digest(raw[src[2]:src[3]])==src[4]==item["block_sha256"]
                and src[13]==[[TEMPLATE,0]] and src[5]==9003 and src[6]==16060
                and not any(fields.get(k) for k in DIRECT_FUNC_KEYS),"exact VIP source block")
        rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
        point=(11+(key[1]-2)*2,13)
        require(rect==(*point,*point) and item["point"]==list(point)
                and item["floor"]==9003 and item["graphic"]==16060,"exact VIP fixed position")
        refs=[v for k,v in block if k==b"enemy"]
        require(len(refs)==1,"one original VIP template assignment")
        token,sep,arg=refs[0].partition(b"|")
        require(token.strip().lower()==b"vipshop" and sep and arg.startswith(b"file:") and b"|" not in arg,
                "original VIP argument form")
        argref=arg[5:].decode("ascii")
        _,data=rawfile(argref)
        require(src[15]==[[argref,"EXACT_SAME_NPC_SUBTREE_PATH",digest(data)]],"VIP exact source argument")
        out.append(dict(key=list(key),point=[9003,*point],graphic=16060,block_sha256=src[4],
                        argument_ref=argref,argument_sha256=digest(data),argument_bytes=len(data)))
    require(len(out)==7 and len({x["argument_ref"] for x in out})==7,"VIP source argument extent")
    return out

def trace_summary(functions,literal_vas):
    """Return bounded instruction metadata and focused call sites, not semantics."""
    matches=[f for f in functions if re.search(r"vip.?shop",f["symbol"],re.I)]
    require(len(matches)<=80 and len({f["symbol"] for f in matches})==len(matches),"VIP symbol scope")
    reports=[]
    for f in matches:
        ins=f["instructions"]
        require(bool(ins) and ins[0][0]==f["va"] and len(dict(ins))==len(ins),"VIP compiled entry")
        calls=[]
        for i,(addr,op) in enumerate(ins):
            m=DIRECT.fullmatch(op)
            if m:
                entry=dict(va=addr,target=m[2])
                if re.search(r"setFlg|getFlg|setInt|getInt|init|default",m[2],re.I):
                    entry["window"]=ins[max(0,i-6):i+2]
                calls.append(entry)
        reports.append(dict(symbol=f["symbol"],entry=f["va"],instruction_count=len(ins),
                            trace_sha256=digest(json.dumps(ins,separators=(",",":")).encode()),
                            call_count=len(calls),calls=calls[:60],
                            init_instructions=ins if re.search("init",f["symbol"],re.I) and len(ins)<=180 else None))
    refs=[]
    for f in functions:
        for addr,op in f["instructions"]:
            vals={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
            if vals&literal_vas:refs.append(dict(symbol=f["symbol"],va=addr,values=sorted(vals&literal_vas)))
    return reports,len(refs),refs[:40]

def run(npc,exe):
    raw=exe.read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable identity")
    base,pieces=sections(raw)
    literal=locate_literals(raw,base,pieces,keys=LITERALS)
    vas={row["va"] for group in literal.values() for row in group}
    require(len(vas)<=64,"unexpected VIP literal extent")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                text=True,errors="replace",timeout=60)
    functions=parse_disassembly(dis)
    report,count,refs=trace_summary(functions,vas)
    # Locate pointers to the original exact string in non-code data, and
    # report nearby words which are exact entry VAs. A nearby pointer alone
    # is NOT a functionset registration proof.
    names={f["va"]:f["symbol"] for f in functions};pointer_candidates=[]
    for section,rva,n,ptr,flags in pieces:
        if flags&0x20000000:continue
        data=raw[ptr:ptr+n]
        for va in sorted(vas):
            needle=struct.pack("<I",va);offset=data.find(needle)
            while offset>=0:
                lo=max(0,offset-32);hi=min(n-3,offset+33)
                adjacent=[]
                for p in range(offset-32,offset+33,4):
                    if lo<=p<hi:
                        v=struct.unpack_from("<I",data,p)[0]
                        if v in names:adjacent.append(dict(relative=p-offset,entry=v,symbol=names[v]))
                pointer_candidates.append(dict(section=section,va=base+rva+offset,literal_va=va,adjacent_entries=adjacent))
                require(len(pointer_candidates)<=128,"unexpected VIP pointer candidate extent")
                offset=data.find(needle,offset+1)
    return dict(schema="stoneage.character-npc.vipshop-native-screen.r1",exe_sha256=EXE_EXPECTED_SHA,
                source_rows=gather(npc),literals=literal,compiled_symbols=report,
                literal_instruction_reference_count=count,literal_instruction_references=refs,
                data_pointer_candidates=pointer_candidates,registration_proven=False,
                initial_overability_verified=False,native_execution=False,new_runtime_admissions=0,
                quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc",type=Path,required=True);p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.exe),sort_keys=True))
