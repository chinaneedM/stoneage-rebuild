"""Exact original two level-multiplier fee sources and isolated calculation.

Start after the original MONEY field has been obtained, at the literal
recognition branch. Stop before formatting, wallet checks or work writes.
No server, real actor, gold debit, warp, or admission.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
from tools.stoneage_map_world_original_117_fee_probe import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly,screen,require
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_character_npc_world_census import PINS,read,indexed
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_transport_usage_probe import merge_file,iter_blocks

SITES=(
    (("genout/shop_m.create",15),1020,(1021,400,130),"genout/wpm_1020_18_12",
     "3dcfe2a47b183b1a57187864950fff5580ed214607bc737fe957315782f37dc2",
     "d540e9a1354a0f82839cd30ab315a6dee4a3b0299744a0f63ae5ee461c5b587b",
     "1f089373ac9d11099e61c22ab38c2e31eaa5ff2556064d07cd98dbf3d2869479"),
    (("genout/shop_m2.create",22),3020,(3021,400,130),"genout/wpm_3020_18_12",
     "6c3cdc67f222468779653941458aea7e78ecf4de8fcc08b50ce97cb1cc384413",
     "ef0447f668939f9257f62467d1a6194d34955e22ab7e334aa232865127905651",
     "b6baa23af77776e379ef9c712ca157996b741827c89ea6b64dcc09cd3b25c913"),
)
ENTRY=0x4a58c5
STOP=0x4a5947

def gather(npc):
    npc=Path(npc).resolve()
    rows=indexed(read(next(iter(PINS)))["create_rows"])
    results=[]
    for key,floor,target,arg,script_hash,create_hash,block_hash in SITES:
        create=(npc/key[0]).resolve();script=(npc/arg).resolve()
        require(create.is_relative_to(npc) and script.is_relative_to(npc),"source containment")
        raw=create.read_bytes();src=rows[key]
        require(sha256(raw).hexdigest()==create_hash and src[4]==block_hash
                and sha256(raw[src[2]:src[3]]).hexdigest()==block_hash
                and src[5]==floor and src[7]==[18,12,18,12]
                and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",script_hash] in src[15],
                "exact multiplier placement")
        block=list(iter_blocks(create))[key[1]]
        refs=[v for k,v in block if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),
                "exact multiplier assignment")
        require(sha256(script.read_bytes()).hexdigest()==script_hash,"exact multiplier source")
        fields=key_fields(merge_file(script))
        require(fields.get(b"free")==[b""] and fields.get(b"money")==[b"LV*5"]
                and fields.get(b"warp")==[b",".join(str(n).encode() for n in target)]
                and len(fields.get(b"paymsg",[]))==1
                and b"%4d" in fields[b"paymsg"][0] and b"%8d" in fields[b"paymsg"][0],
                "exact multiplier fields")
        results.append(dict(key=list(key),site=[floor,18,12],target=list(target),
                            source_sha256=script_hash,block_sha256=block_hash,
                            money="LV*5",free_empty=True))
    return results

def verify(exe,npc):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EDI,UC_X86_REG_ESI,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    raw=exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"exact PC executable")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60)
    funcs=parse_disassembly(dis);screen(funcs)
    fn,=(f for f in funcs if f["symbol"]=="_NPC_WarpMan_selectWindow")
    trace=[(a,v) for a,v in fn["instructions"] if ENTRY<=a<=STOP]
    allowed=dict(trace)
    require(allowed[0x4a593e]=="imul   esi,eax" and allowed[0x4a5941]=="mov    DWORD PTR [ebp-0x3aac],esi",
            "original multiplication anchors")
    names={f["va"]:f["symbol"] for f in funcs}
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;frame=scratch+0x10000;stack=frame-0x5000;money=frame-0x3a58
    cpu.mem_map(scratch,0x11000,UC_PROT_READ|UC_PROT_WRITE)
    context=cpu.context_save();state={}
    def string(p):
        require(base<=p<base+size or scratch<=p<frame,"string scope")
        n=min(64,(base+size if p<scratch else frame)-p)
        v=bytes(cpu.mem_read(p,n));require(b"\0" in v,"string termination")
        return v.partition(b"\0")[0]
    def visit(uc,pc,size,user):
        if pc==STOP:
            state["fee"]=struct.unpack("<i",uc.mem_read(frame-0x3aac,4))[0];uc.emu_stop();return
        if pc in allowed:return
        sp=uc.reg_read(UC_X86_REG_ESP)
        ret,a,b,c,d,e=struct.unpack("<6I",uc.mem_read(sp,24))
        require(ret in allowed,"unexpected branch call")
        name=names.get(pc);state["calls"].append(name)
        if name=="_strstr":
            text,needle=string(a),string(b)
            require(text==b"LV*5" and needle==b"LV","original multiplier marker")
            result=a+text.index(needle)
        elif name=="_CHAR_getInt":
            require(a==29 and b==8,"original level read")
            result=state["level"]
        elif name=="_getStringFromIndexWithDelim_body":
            text,delimiter=string(a),string(b)
            require(text==b"LV*5" and delimiter==b"*" and c==2 and scratch<=d<frame
                    and 1<e<=1024 and d+2<=frame,"original multiplier token")
            uc.mem_write(d,b"5\0");result=1
        elif name=="_atoi":
            require(string(a)==b"5","original numeric token")
            result=5
        else:raise ValueError("outside multiplier slice: "+str(name))
        uc.reg_write(UC_X86_REG_EAX,result);uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret)
    cpu.hook_add(UC_HOOK_CODE,visit)
    results=[]
    for source in gather(npc):
        for level in range(1,161):
            cpu.context_restore(context);cpu.mem_write(scratch,bytes(0x11000));cpu.mem_write(money,b"LV*5\0")
            for reg,value in ((UC_X86_REG_EDI,29),(UC_X86_REG_ESI,money),(UC_X86_REG_EBP,frame),(UC_X86_REG_ESP,stack)):
                cpu.reg_write(reg,value)
            state.clear();state.update(level=level,calls=[])
            cpu.emu_start(ENTRY,0,count=200)
            require(state.get("fee")==level*5 and state["calls"]==["_strstr","_CHAR_getInt","_getStringFromIndexWithDelim_body","_atoi"],
                    "multiplier result")
            results.append(dict(floor=source["site"][0],level=level,fee=state["fee"]))
    return dict(schema="stoneage.character-npc.multiplier-fee-source.r1",sources=gather(npc),
                exe_sha256=EXE_EXPECTED_SHA,trace_sha256=sha256(json.dumps(trace,separators=(",",":")).encode()).hexdigest(),
                rows=results,synthetic_actors=True,full_selector_verified=False,actual_gold_debit=False,
                actual_warp=False,quest_unlocked=False,new_active_edges=0,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(verify(a.exe,a.npc_dir),sort_keys=True))
