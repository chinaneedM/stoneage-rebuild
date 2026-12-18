"""Execute only two source-pinned recovered25 clock routines in isolated x86.

No native server, game-time mutation, player state, or portal activation.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_timed_warp_screen import screen

CONVERT=4289104
PHASE=4289312
TRACE_PINS={
    "RealTimeToLSTime":(CONVERT,"034c66a2b5ab07d5a14871409ebb784e420306217e7af5245a748ab6a7e85db3"),
    "getLSTime":(PHASE,"7559ad020c90134ab80ac4abe191fbe9a4ab9583ce0e1cc5daea5f9349ba0952"),
    "NPC_TimeWarpCheck":(4788304,"85f638da100dd1088a485a520a653f6c108db888b910a471c7ff19e69c7e58c9"),
}
TOKEN_ADDRESSES=(5880540,5880542,5880544)
DESCENDANT_ERA=912766409+5400
DAY=5400
UNITS=1024


def require(ok,message):
    if not ok:raise ValueError(message)


def phase_intervals(values):
    require(len(values)==UNITS and all(type(x) is int and 0<=x<=3 for x in values),
            "phase result domain drift")
    rows=[];start=0
    for i in range(1,len(values)+1):
        if i==len(values) or values[i]!=values[start]:
            rows.append(dict(first=start,last=i-1,phase=values[start]))
            start=i
    return rows


def descendant_clock(t):
    elapsed=t-DESCENDANT_ERA
    require(elapsed>=0,"fixture precedes comparison epoch")
    return (elapsed//(DAY*100),(elapsed//DAY)%100,(elapsed%DAY)*UNITS//DAY)


def check_clock_samples(rows):
    require(len(rows)==DAY*2,"clock sample scope drift")
    require(all(y>=0 and 0<=d<100 and 0<=h<UNITS for y,d,h in rows),
            "clock output domain drift")
    for i in range(DAY):
        y,d,h=rows[i];ny,nd,nh=rows[i+DAY]
        require(nh==h and ny*100+nd==y*100+d+1,"clock day periodicity mismatch")
    return dict(full_period_seconds=DAY,phase_unit_count=UNITS,
                tested_consecutive_seconds=len(rows),
                distinct_hour_units=len({h for _,_,h in rows}),
                hour_rollover_indices=[i for i in range(1,len(rows)) if rows[i][2]<rows[i-1][2]])


def replay(raw,decoded):
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"executable identity mismatch")
    static=screen(raw,decoded)
    for key,(va,digest) in TRACE_PINS.items():
        row=static["core"].get(key,{})
        require((row.get("entry_va"),row.get("decoded_trace_sha256"))==(va,digest),"clock function identity drift")
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, Uc
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
    base,rows=sections(raw)
    end=max(rva+size for _,rva,size,_,_ in rows)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(end+4095)&~4095)
    for _,rva,size,ptr,_ in rows:
        if size:cpu.mem_write(base+rva,raw[ptr:ptr+size])
    scratch=0x20000000
    cpu.mem_map(scratch,0x10000)
    data,stack,sentinel=scratch+0x1000,scratch+0x8000,scratch+0xf000
    entry=PHASE

    def hook(_cpu,addr,size,_):
        if entry==CONVERT and CONVERT<=addr<PHASE:return
        # The exact getLSTime trace occupies a bounded leaf routine.
        if entry==PHASE and PHASE<=addr<PHASE+0x60:return
        raise AssertionError(f"unmodeled clock execution {addr:#x}")
    cpu.hook_add(UC_HOOK_CODE,hook)

    def run(addr,args):
        nonlocal entry
        entry=addr
        cpu.mem_write(stack,struct.pack("<"+"I"*(1+len(args)),sentinel,*args))
        cpu.reg_write(UC_X86_REG_ESP,stack)
        cpu.reg_write(UC_X86_REG_EAX,0xfeedface)
        cpu.emu_start(addr,sentinel,count=300)
        require(cpu.reg_read(UC_X86_REG_EIP)==sentinel,"clock routine did not return")
        return cpu.reg_read(UC_X86_REG_EAX)

    values=[]
    for hour in range(UNITS):
        cpu.mem_write(data,struct.pack("<iii",7,19,hour))
        values.append(run(PHASE,(data,)))
        require(bytes(cpu.mem_read(data,12))==struct.pack("<iii",7,19,hour),
                "getLSTime changed input")
    intervals=phase_intervals(values)
    # Same carrier clock: compare rather than impose descendant epoch.
    start=1700000000
    clock=[]
    for t in range(start,start+DAY*2):
        cpu.mem_write(data,b"\xa5"*12)
        run(CONVERT,(t,data))
        clock.append(struct.unpack("<iii",cpu.mem_read(data,12)))
    periodic=check_clock_samples(clock)
    comparison=sum(row==descendant_clock(start+i) for i,row in enumerate(clock))
    token_bytes=[]
    for address in TOKEN_ADDRESSES:
        raw_token=bytes(cpu.mem_read(address,2))
        require(len(raw_token)==2 and raw_token[1]==0 and raw_token[0] in b"NMA",
                "original time-token literal drift")
        token_bytes.append(chr(raw_token[0]))
    require(len(set(token_bytes))==3,"original token literals not distinct")
    return dict(schema="stoneage.recovered25.clock-phase-replay.r1",exe_sha256=EXE_EXPECTED_SHA,
                phase_cases=UNITS,phase_intervals=intervals,
                clock_fixture_start_unix=start,clock_periodicity=periodic,
                first_clock_value=list(clock[0]),last_clock_value=list(clock[-1]),
                descendant_epoch_comparison_matches=comparison,
                descendant_epoch_comparison_cases=len(clock),
                token_literal_order=token_bytes,clock_routines_replayed=True,
                npc_timewarpcheck_replayed=False,warp_watch_replayed=False,
                native_server_execution=False,game_clock_mutated=False,
                time_gate_activated=False,new_active_edges=0,newly_verified_floor_ids=[])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args()
    raw=a.exe.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"executable identity mismatch")
    decoded=subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(a.exe)],
                                    text=True,errors="replace")
    print(json.dumps(replay(raw,decoded),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
