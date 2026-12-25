"""Bound original mixed-carrier client animation selector instruction candidates.

Authenticate all three PE files, group identical code only for static
inspection, and retain their distinct full file identities. Locate
candidate direction/action selection loops and SPR loader references;
no cross-version fallback or native execution claim.
"""
import argparse,json,struct
from pathlib import Path
from tools.stoneage_character_npc_same_carrier_client_selector_discovery import pe_sections,digest,require,EXPECTED

PINS={
 "StoneAge.exe":(225280,"e258bc1ba166e30962b57ff34b216d86889cb2adac12d4e27acd8c8cbb5b000c","525e106dc08be44545ba3ca9d4cb327f0137a138e5cf567c7fcd9e0752fa888a"),
 "sa_2903.exe":(561152,"ec678517f76564ebc9ab00cf3f66853ed9975ef6290eb48168b78909a68a5d16","0252f11587f3103193885d36d219fb6d12ba6a511fe9ab9d93e7cf0dbc8f21aa"),
 "sa_2903网通.exe":(561152,"79554dd8526cf30afc50575d178461338afd3c299bd959987390496f106cde50","0252f11587f3103193885d36d219fb6d12ba6a511fe9ab9d93e7cf0dbc8f21aa"),
}
MIN_SPR=100000
MAX_TW10=132768

def image_base(raw):
    pe=struct.unpack_from("<I",raw,60)[0]
    require(struct.unpack_from("<H",raw,pe+24)[0]==0x10b,"exact PE32 format")
    return struct.unpack_from("<I",raw,pe+24+28)[0]

def candidate_windows(ins):
    from capstone.x86_const import X86_OP_IMM,X86_OP_MEM
    hits=[]
    for i,x in enumerate(ins):
        if x.mnemonic not in ("cmp","sub","lea","add"):continue
        vals=[op.imm for op in x.operands if op.type==X86_OP_IMM]
        vals.extend(op.mem.disp for op in x.operands if op.type==X86_OP_MEM)
        if not any(v in (MIN_SPR,-MIN_SPR,MAX_TW10,MAX_TW10+1,-MIN_SPR*3) for v in vals):continue
        scope=ins[max(0,i-12):i+110]
        if x.mnemonic not in ("cmp","sub"):continue
        word_reads=[y.address for y in scope if y.mnemonic in ("mov","movzx") and any(op.type==X86_OP_MEM and op.size==2 for op in y.operands)]
        strides=[y.address for y in scope if y.mnemonic in ("add","shl","imul") and any(op.type==X86_OP_IMM and op.imm in (4,16) for op in y.operands)]
        score=len(word_reads)+len(strides)
        hits.append(dict(anchor=x.address,anchor_op=x.mnemonic+" "+x.op_str,word_reads=word_reads,stride_candidates=strides,score=score,
                         instructions=[[y.address,y.mnemonic,y.op_str] for y in scope]))
    require(len(hits)<=1000,"bounded threshold candidates")
    return sorted(hits,key=lambda x:(-x["score"],x["anchor"]))[:8],len(hits)

def run(client):
    from capstone import Cs,CS_ARCH_X86,CS_MODE_32
    client=Path(client).resolve();require(client.name.lower()=="stoneage2.5","exact client subtree")
    for name,(n,h) in EXPECTED.items():
        p=[p for p in client.rglob("*") if p.is_file() and p.name.lower()==name]
        require(len(p)==1 and (p[0].stat().st_size,digest(p[0].read_bytes()))==(n,h),"exact same carrier SPR")
    groups={};identities=[]
    for name,(n,h,code_sha) in PINS.items():
        raw=(client/name).read_bytes()
        require((len(raw),digest(raw))==(n,h),"exact original executable")
        machine,sections=pe_sections(raw)
        require(machine==332,"x86 original client")
        code,=[s for s in sections if s["executable"]]
        require(code["sha256"]==code_sha,"exact code identity")
        base=image_base(raw)
        identities.append(dict(path=name,sha256=h,code_sha256=code_sha,image_base=base))
        if code_sha in groups:
            require(groups[code_sha]["image_base"]==base and groups[code_sha]["code_rva"]==code["rva"],"same code mapping")
            groups[code_sha]["members"].append(name);continue
        chunk=raw[code["raw_offset"]:code["raw_offset"]+min(code["raw_bytes"],code["virtual_bytes"])]
        md=Cs(CS_ARCH_X86,CS_MODE_32);md.detail=True;md.skipdata=True
        # Ignore skip-data pseudo instructions, preserve actual addresses.
        ins=[i for i in md.disasm(chunk,base+code["rva"]) if i.id]
        windows,total=candidate_windows(ins)
        groups[code_sha]=dict(members=[name],image_base=base,code_rva=code["rva"],decoded_instructions=len(ins),
                              threshold_hits=total,ranked_candidates=windows)
    require(len(groups)==2,"exact distinct executable code groups")
    return dict(schema="stoneage.character-npc.same-carrier-selector-instructions.r1",identities=identities,
                code_groups=groups,native_selector_executed=False,tw10_fallback_promoted=False,
                native_final_direction_verified=False,new_runtime_admissions=0,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--client",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args();r=run(a.client)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    # Keep the CI log bounded; full candidate windows stay in derived artifact.
    print(json.dumps(dict(schema=r["schema"],identities=r["identities"],
        groups={k:{**{a:b for a,b in v.items() if a!="ranked_candidates"},
                   "ranked_candidates":[{a:b for a,b in c.items() if a!="instructions"} for c in v["ranked_candidates"]],
                   "top_window":v["ranked_candidates"][0]["instructions"] if v["ranked_candidates"] else []} for k,v in r["code_groups"].items()},
        report_bytes=len(raw),report_sha256=digest(raw),native_selector_executed=False,new_runtime_admissions=0),sort_keys=True))
