"""Original time predicate execution with isolated clock/character fixtures.

Direct-call evidence is not a proof that the ordinary overlap path uses this
predicate. No game session, map activation or native server process is used.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly
from tools.stoneage_recovered25_timed_warp_screen import name,trace,screen

ENTRY=4788304
STOP=4788512
DIGEST="85f638da100dd1088a485a520a653f6c108db888b910a471c7ff19e69c7e58c9"
TOKENS=("N","M","A","","X","NM","MA","AN","n")
CALL_TARGETS=("NPC_TimeWarpCheck","NPC_WarpWarpCharacter","RealTimeToLSTime","getLSTime")
STUBS=("RealTimeToLSTime","getLSTime","strstr","CHAR_getWorkInt")
DIRECT=re.compile(r"^(call|jmp)\s+([0-9a-fA-F]+)\s+<([^>]+)>")


def require(ok,message):
    if not ok:raise ValueError(message)


def static_context(decoded):
    fs=parse_disassembly(decoded)
    require(bool(fs),"empty original function table")
    entries={}
    for target in CALL_TARGETS+STUBS+("NPC_WarpInit","NPC_WarpWatch"):
        matches=[f for f in fs if name(f["symbol"])==target]
        if len(matches)==1:entries[target]=matches[0]
    contexts={}
    for target in CALL_TARGETS:
        f=entries.get(target)
        hits=[]
        for origin in fs:
            for addr,op in origin["instructions"]:
                m=DIRECT.match(op)
                if m and (name(m[3])==target or (f is not None and int(m[2],16)==f["va"])):
                    hits.append(dict(caller=origin["symbol"],caller_va=origin["va"],site=addr,
                                     operation=m[1],target_va=int(m[2],16)))
        contexts[target]=dict(resolved=f is not None,entry_va=f["va"] if f else None,
                              caller_count=len(hits),callers=hits[:128])
    warp=entries.get("NPC_WarpWarpCharacter")
    return dict(contexts=contexts,warp_body_trace=trace(warp) if warp else None,
                indirect_calls_resolved=False),entries


def fixture_cases():
    for phase in range(4):
        for token in TOKENS:
            yield (0,phase,token,0)
        for event in range(16):
            yield (1,phase,"M",event)
        for event in (0,1,2,3,15):
            yield (2,phase,"A",event)


def signed(n):
    return n if n<0x80000000 else n-0x100000000


def replay(raw,decoded):
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"executable identity drift")
    old=screen(raw,decoded)["core"].get("NPC_TimeWarpCheck",{})
    require((old.get("entry_va"),old.get("decoded_trace_sha256"))==(ENTRY,DIGEST),"predicate identity drift")
    context,entries=static_context(decoded)
    # Resolve the four actually referenced helper addresses from original call
    # operands, not assumptions about Cygwin symbol spelling or wrappers.
    ins=entries["NPC_TimeWarpCheck"]["instructions"]
    addr_to_name={}
    for site,op in ins:
        m=DIRECT.match(op)
        if m and m[1]=="call" and name(m[3]) in STUBS:
            addr_to_name[int(m[2],16)]=name(m[3])
    require(set(addr_to_name.values())==set(STUBS),"predicate direct helper set drift")
    from unicorn import UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,Uc
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,rows=sections(raw)
    end=max(rva+size for _,rva,size,_,_ in rows)
    scratch=0x20000000
    textptr,stack,sentinel=scratch+0x1000,scratch+0x8000,scratch+0xf000
    results=[]
    for mode,phase,token,event in fixture_cases():
        cpu=Uc(UC_ARCH_X86,UC_MODE_32)
        cpu.mem_map(base,(end+4095)&~4095)
        for _,rva,size,ptr,_ in rows:
            if size:cpu.mem_write(base+rva,raw[ptr:ptr+size])
        cpu.mem_map(scratch,0x10000)
        cpu.mem_write(textptr,token.encode("ascii")+b"\0")
        cpu.mem_write(stack,struct.pack("<IIII",sentinel,202,textptr,mode))
        cpu.reg_write(UC_X86_REG_ESP,stack)
        calls=[]
        def read_u(addr):
            return struct.unpack("<I",cpu.mem_read(addr,4))[0]
        def cstring(addr):
            out=bytearray()
            for i in range(64):
                c=bytes(cpu.mem_read(addr+i,1))
                if c==b"\0":return bytes(out)
                out.extend(c)
            raise ValueError("unterminated fixture string")
        def hook(_cpu,addr,size,_):
            if ENTRY<=addr<STOP:return
            helper=addr_to_name.get(addr)
            require(helper is not None,f"unmodeled predicate call or instruction {addr:#x}")
            sp=cpu.reg_read(UC_X86_REG_ESP)
            back=read_u(sp)
            require(ENTRY<=back<STOP,"predicate helper return outside function")
            calls.append(helper)
            if helper=="RealTimeToLSTime":
                # Explicitly fixture-only; the phase helper below returns the
                # chosen enum without using the output of this conversion.
                ret=0
            elif helper=="getLSTime":ret=phase
            elif helper=="CHAR_getWorkInt":ret=event
            else:
                hayptr=read_u(sp+4);needleptr=read_u(sp+8)
                hay,needle=cstring(hayptr),cstring(needleptr)
                require(hayptr==textptr and hay==token.encode("ascii") and needle in (b"N",b"M",b"A"),
                        "original strstr operand drift")
                offset=hay.find(needle)
                ret=0 if offset<0 else hayptr+offset
            cpu.reg_write(UC_X86_REG_EAX,ret&0xffffffff)
            cpu.reg_write(UC_X86_REG_ESP,sp+4)
            cpu.reg_write(UC_X86_REG_EIP,back)
        cpu.hook_add(UC_HOOK_CODE,hook)
        cpu.emu_start(ENTRY,sentinel,count=500)
        require(cpu.reg_read(UC_X86_REG_EIP)==sentinel,"predicate failed to return")
        require(bytes(cpu.mem_read(textptr,len(token)+1))==token.encode("ascii")+b"\0",
                "predicate mutated token")
        results.append(dict(mode=mode,phase_fixture=phase,token=token,event_fixture=event,
                            result=signed(cpu.reg_read(UC_X86_REG_EAX)),helpers=calls))
    return dict(schema="stoneage.recovered25.timed-admission-replay.r1",exe_sha256=EXE_EXPECTED_SHA,
                qualification="ISOLATED_PREDICATE_FIXTURES_NOT_WARP_EXECUTION",
                cases=len(results),rows=results,static_call_context=context,
                predicate_instructions_replayed=True,clock_phase_stubbed=True,
                character_event_stubbed=True,native_server_execution=False,
                original_overlap_admission_verified=False,time_gate_activated=False,
                new_active_edges=0,newly_verified_floor_ids=[])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    raw=a.exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"executable identity drift")
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(a.exe)],
                                    text=True,errors="replace")
    print(json.dumps(replay(raw,decoded),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
