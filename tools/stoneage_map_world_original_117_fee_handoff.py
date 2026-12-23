"""Check isolated fee handoff across two original WarpMan instruction slices.

The accepted fee calculation is replayed first. A synthetic work-state bridge
then captures the write arguments and returns that exact value to the callback.
No original work state, gold debit, server session or warp is executed.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
from hashlib import sha256

from tools.stoneage_map_world_original_117_fee_probe import (
    EXE_BYTES, EXE_EXPECTED_SHA, parse_disassembly, screen, require,
)
from tools.stoneage_map_world_original_117_fee_execution import verify as verify_fee
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"research/recovered/STONEAGE-MAP-WORLD-ORIGINAL-117-FEE-EXECUTION-CI-20261221.json"
SELECT=0x4a59ac
WRITE_CALL=0x4a59d8
CALLBACK=0x4a72ce
READ=0x42ddc0
DEBIT_CALL=0x4a730d
ACTOR=29
SLOT=0x59


def verify(exe, *, multiplier_rows=None):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn import UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EDI, UC_X86_REG_ESI,
        UC_X86_REG_EBP, UC_X86_REG_ESP, UC_X86_REG_EIP,
    )
    prior=json.loads(RECEIPT.read_bytes())
    fees=verify_fee(exe)
    require(prior["schema"]=="stoneage.map-world.original-117-fee-ci-receipt.r1"
            and prior["run_id"]==50715721710
            and prior["job_id"]==156496309102
            and json.loads(json.dumps(fees))==prior["result"],"accepted replay receipt drift")
    raw=exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),
            "EXE identity")
    dis=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],
                                 text=True,errors="replace",timeout=60)
    functions=parse_disassembly(dis)
    screen(functions)
    select,=[f for f in functions if f["symbol"]=="_NPC_WarpMan_selectWindow"]
    callback,=[f for f in functions if f["symbol"]=="_NPC_WarpManWindowTalked"]
    s=dict(select["instructions"])
    c=dict(callback["instructions"])
    require(s[WRITE_CALL].startswith("call   42de30 ")
            and c[0x4a72f0].startswith("call   42ddc0 ")
            and c[DEBIT_CALL].startswith("call   434020 "),"call anchors")
    slices=[[(a,op) for a,op in select["instructions"] if SELECT<=a<=WRITE_CALL],
            [(a,op) for a,op in callback["instructions"] if CALLBACK<=a<=DEBIT_CALL]]
    require(all(0<len(part)<=40 for part in slices),"slice bounds")
    allowed={a for part in slices for a,_ in part}
    base,pieces=sections(raw)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:
            cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000
    frame=scratch+0x10000
    stack=frame-0x7000
    cpu.mem_map(scratch,0x11000,UC_PROT_READ|UC_PROT_WRITE)
    context=cpu.context_save()
    state={}

    def visit(uc,pc,size,user):
        sp=uc.reg_read(UC_X86_REG_ESP)
        if pc==WRITE_CALL:
            _,line,actor,slot,value=struct.unpack("<IIIII",uc.mem_read(sp,20))
            require(state["phase"]=="select" and actor==ACTOR and slot==SLOT,
                    "wrong fee work-write arguments")
            state["write"]=[actor,slot,value]
            uc.emu_stop()
            return
        if pc==READ:
            ret,_,line,actor,slot=struct.unpack("<IIIII",uc.mem_read(sp,20))
            require(state["phase"]=="callback" and ret in allowed
                    and [actor,slot]==state["write"][:2] and "read" not in state,
                    "wrong fee work-read arguments")
            state["read"]=[actor,slot]
            uc.reg_write(UC_X86_REG_EAX,state["write"][2])
            uc.reg_write(UC_X86_REG_ESP,sp+4)
            uc.reg_write(UC_X86_REG_EIP,ret)
            return
        if pc==DEBIT_CALL:
            _,line,actor,value=struct.unpack("<IIII",uc.mem_read(sp,16))
            require(state["phase"]=="callback" and actor==ACTOR and "read" in state,
                    "wrong debit arguments")
            state["debit"]=[actor,value]
            uc.emu_stop()
            return
        require(pc in allowed,"out of bounded slice "+hex(pc))

    cpu.hook_add(UC_HOOK_CODE,visit)

    def start(entry,fee):
        cpu.context_restore(context)
        cpu.mem_write(scratch,bytes(0x11000))
        cpu.mem_write(frame-0x3aac,struct.pack("<i",fee))
        for reg,value in ((UC_X86_REG_EDI,ACTOR),(UC_X86_REG_ESI,ACTOR),
                          (UC_X86_REG_EBP,frame),(UC_X86_REG_ESP,stack)):
            cpu.reg_write(reg,value)
        cpu.emu_start(entry,0,count=100)

    rows=[]
    samples=fees["rows"]+fees["controls"]
    if multiplier_rows is not None:
        require(multiplier_rows==[dict(floor=floor,level=n,fee=n*5) for floor in (1020,3020)
                                 for n in range(1,161)],"exact multiplier handoff domain")
        samples=[dict(r,outcome="PRE_WORK_WRITE",balance=None) for r in multiplier_rows]
    for sample in samples:
        if sample["outcome"]!="PRE_WORK_WRITE":
            require(sample["balance"]==0 and sample["target"]==[117,225,13],
                    "unexpected excluded row")
            continue
        fee=sample["fee"]
        state.clear()
        state["phase"]="select"
        start(SELECT,fee)
        require(state.get("write")==[ACTOR,SLOT,fee],"fee write differs")
        state["phase"]="callback"
        start(CALLBACK,0)
        require(state.get("debit")==[ACTOR,fee],"fee handoff differs")
        rows.append(dict(floor=sample["floor"],balance=sample["balance"],fee=fee,
                         write=state["write"],read=state["read"],debit=state["debit"]))
    if multiplier_rows is not None:
        require(len(rows)==320,"multiplier handoff coverage")
        return dict(schema="stoneage.character-npc.multiplier-fee-handoff.r1",rows=rows,
                    synthetic_work_handoff=True,actual_gold_debit=False,actual_warp=False,
                    full_callback_entry=False,new_active_edges=0)
    require(len(rows)==19,"fee handoff coverage")
    return dict(schema="stoneage.map-world.original-117-fee-handoff.r1",
                exe_sha256=EXE_EXPECTED_SHA,fee_calculation_replay_equal=True,
                slice_trace_sha256=[sha256(json.dumps(part,separators=(",",":")).encode()).hexdigest() for part in slices],
                rows=rows,synthetic_work_handoff=True,full_callback_entry=False,
                actual_work_write=False,actual_gold_debit=False,actual_warp=False,new_active_edges=0)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.exe),sort_keys=True))
