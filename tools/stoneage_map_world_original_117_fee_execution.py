"""Isolated instruction execution of the original floor-117 fee branch.

Start at the proven floor comparison, not the full NPC call. Stub one actor
integer read, stop before the work-state write or warp, and never run a server.
Synthetic frames/balances only; no real character, map or save is loaded.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

from tools.stoneage_map_world_original_117_fee_probe import (
    EXE_BYTES, EXE_EXPECTED_SHA, parse_disassembly, screen, require,
)
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections

ENTRY=0x4a59a3
SPECIAL=0x4a5bd0
CONTINUE=0x4a59ac
WARP_CALL=0x4a5ca5
READ=0x42db90
ACTOR=29
FRAME_LOCAL=0x3aac
BALANCES=(0,1,2,9,10,11,19,20,99,100,101,999,1000,99999)


def wallet_domain_balances():
    # The local reference wallet caps are not claims about the native cap.
    from tools.stoneage_character_npc_wallet117_reference import CAPS
    points=set(range(101))
    for cap in CAPS:
        points.update(range(cap-20,cap+1))
    for base in (100,1000,10000,100000,500000,1000000,2800000,4600000,6400000,8200000,9999990):
        points.update(range(base,base+10))
    return tuple(sorted(points))

def verify(exe, *, wallet_domain_report=None):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn import UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
        UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EBP, UC_X86_REG_ESP,
        UC_X86_REG_EIP,
    )
    raw=exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"EXE identity")
    listing=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                    text=True,errors="replace",timeout=60)
    functions=parse_disassembly(listing)
    screen(functions)  # full accepted function fingerprints
    fn,=[f for f in functions if f["symbol"]=="_NPC_WarpMan_selectWindow"]
    instructions=dict(fn["instructions"])
    require(instructions[ENTRY]=="cmp    eax,0x75"
            and instructions[ENTRY+3].startswith("je     4a5bd0 ")
            and instructions[WARP_CALL].startswith("call   440730 "),
            "branch anchor changed")
    names={f["va"]:f["symbol"] for f in functions}
    require(names.get(READ)=="_CHAR_getInt","read function changed")
    # Keep the exact branch and zero-balance tail only; no general NPC logic.
    allowed={a for a in instructions if ENTRY<=a<CONTINUE or SPECIAL<=a<=WARP_CALL}
    branch=[(a,op) for a,op in fn["instructions"] if SPECIAL<=a<=WARP_CALL]
    require(len(branch)<=100 and len(branch)>0,"branch bounds")
    base,pieces=sections(raw)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:
            cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000
    frame=scratch+0x10000
    stack=frame-0x5000
    cpu.mem_map(scratch,0x11000,UC_PROT_READ|UC_PROT_WRITE)
    context=cpu.context_save()
    state={}

    def visit(uc,pc,size,user):
        if pc==CONTINUE:
            state["fee"]=struct.unpack("<i",uc.mem_read(frame-FRAME_LOCAL,4))[0]
            state["outcome"]="PRE_WORK_WRITE"
            uc.emu_stop()
            return
        if pc==WARP_CALL:
            sp=uc.reg_read(UC_X86_REG_ESP)
            args=struct.unpack("<IIIIII",uc.mem_read(sp,24))
            require(args[2]==ACTOR,"warp actor changed")
            state["target"]=list(args[3:])
            state["outcome"]="PRE_WARP_CALL"
            uc.emu_stop()
            return
        if pc==READ:
            sp=uc.reg_read(UC_X86_REG_ESP)
            ret,actor,field=struct.unpack("<III",uc.mem_read(sp,12))
            require(actor==ACTOR and ret in allowed and not state["reads"],"unexpected read")
            state["reads"].append(field)
            uc.reg_write(UC_X86_REG_EAX,state["balance"])
            uc.reg_write(UC_X86_REG_ESP,sp+4)
            uc.reg_write(UC_X86_REG_EIP,ret)
            return
        require(pc in allowed,"outside bounded fee branch: "+hex(pc))
        state["visited"].append(pc)

    cpu.hook_add(UC_HOOK_CODE,visit)

    def sample(floor,balance):
        state.clear()
        state.update(balance=balance,reads=[],visited=[])
        cpu.context_restore(context)
        cpu.mem_write(scratch,bytes(0x11000))
        cpu.mem_write(frame-FRAME_LOCAL,struct.pack("<i",1))
        for reg,value in ((UC_X86_REG_EAX,floor),(UC_X86_REG_EBX,0),
                          (UC_X86_REG_ECX,4),(UC_X86_REG_EDX,0),
                          (UC_X86_REG_ESI,0),(UC_X86_REG_EDI,ACTOR),
                          (UC_X86_REG_EBP,frame),(UC_X86_REG_ESP,stack)):
            cpu.reg_write(reg,value)
        cpu.emu_start(ENTRY,0,count=300)
        require("outcome" in state,"missing bounded stop")
        result=dict(floor=floor,balance=balance,outcome=state["outcome"],
                    reads=state["reads"],visited_count=len(state["visited"]))
        for key in ("fee","target"):
            if key in state:
                result[key]=state[key]
        return result

    rows=[sample(117,b) for b in BALANCES]
    controls=[sample(f,b) for f in (110,116,118) for b in (0,100)]
    fields={tuple(r["reads"]) for r in rows}
    require(len(fields)==1 and len(next(iter(fields)))==1,"inconsistent actor read field")
    for r in rows:
        b=r["balance"]
        if b==0:
            require(r["outcome"]=="PRE_WARP_CALL" and r["target"]==[117,225,13],
                    "zero branch differs")
        else:
            expected=b if b<10 else b*9//10
            require(r["outcome"]=="PRE_WORK_WRITE" and r["fee"]==expected,
                    "fee calculation differs: "+str(r))
    require(all(r["outcome"]=="PRE_WORK_WRITE" and r["fee"]==1 and not r["reads"]
                for r in controls),"non-special control differs")
    if wallet_domain_report is not None:
        from tools.stoneage_character_npc_wallet117_reference import CAPS,wallet_terms
        extra=[]
        for balance in wallet_domain_balances():
            sample_row=sample(117,balance)
            cap=next(c for c in CAPS if balance<=c)
            fee,target=wallet_terms(balance,cap)
            require(sample_row["reads"]==[9],"wallet field changed")
            if not balance:
                require(sample_row["outcome"]=="PRE_WARP_CALL" and sample_row["target"]==list(target),
                        "zero wallet destination")
            else:
                require(sample_row["outcome"]=="PRE_WORK_WRITE" and sample_row["fee"]==fee,
                        "wallet domain calculation differs: "+str(balance))
            extra.append(dict(balance=balance,fee=fee,target=list(target),outcome=sample_row["outcome"]))
        wallet_domain_report.update(schema="stoneage.character-npc.wallet117-domain-source.r1",
            exe_sha256=EXE_EXPECTED_SHA,local_caps=list(CAPS),rows=extra,
            synthetic_actor=True,actual_gold_debit=False,actual_warp=False,
            full_native_callback_verified=False,new_active_edges=0,quest_unlocked=False)
    return dict(schema="stoneage.map-world.original-117-fee-isolated.r1",
                exe_sha256=EXE_EXPECTED_SHA,entry=ENTRY,read_field=list(next(iter(fields))),
                branch_trace_sha256=sha256(json.dumps(branch,separators=(",",":")).encode()).hexdigest(),
                branch_trace=branch,rows=rows,controls=controls,
                bounded_instruction_execution=True,full_npc_execution=False,
                actual_gold_debit=False,actual_warp=False,new_active_edges=0)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    extra={}
    print(json.dumps(verify(a.exe,wallet_domain_report=extra),sort_keys=True))
    # Keep the accepted historical stdout receipt exactly unchanged.
    import sys
    print(json.dumps(extra,sort_keys=True),file=sys.stderr)
