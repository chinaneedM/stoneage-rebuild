"""Replay exact compiled slot selection with isolated synthetic memory.

Only the known allocator functions execute in an x86 emulator. Character
lookup, validity and downstream mutation are stubbed; no native game process.
Physical indices and the full-inventory sentinel are source-scoped.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_carried_slot_screen import EXE_BYTES
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_recovered25_shop_price_binary_screen import parse_disassembly

FIRST, STOP = 5, 20
FIND, ADD, SET = 0x473bc0, 0x475d50, 0x4323e0
CHECK_CHAR, CHECK_ITEM, GET_CHAR = 0x42d960, 0x4f71b0, 0x42e620
ITEM_OFFSET = 0x4c0


def fixtures():
    # Equip-only empties must never count as carried space. A non--1
    # synthetic stale value is occupied under this allocator's predicate.
    for slot in range(FIRST, STOP):
        values = [-1]*FIRST + [1000+i for i in range(FIRST, STOP)]
        values[slot] = -1
        yield values, slot
    yield [-1]*STOP, FIRST
    yield [-1]*FIRST + [1234]*(STOP-FIRST), None
    yield [1234]*STOP, None
    values = [1234]*STOP
    values[FIRST] = -2
    values[FIRST+1] = -1
    yield values, FIRST+1
    values = [1234]*STOP
    values[12] = values[19] = -1
    yield values, 12


def replay(raw):
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (EXE_BYTES, EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_READ, Uc
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
    base, rows = sections(raw)
    end = max(rva+size for _,rva,size,_,_ in rows)
    scratch = 0x20000000
    character, stack, sentinel = scratch+0x1000, scratch+0x8000, scratch+0xa000
    cases = 0
    for values, expected in fixtures():
        for entry in (FIND, ADD):
            cpu = Uc(UC_ARCH_X86, UC_MODE_32)
            cpu.mem_map(base, (end+4095)&~4095)
            for _,rva,size,ptr,_ in rows:
                if size:
                    cpu.mem_write(base+rva, raw[ptr:ptr+size])
            cpu.mem_map(scratch, 0xb000)
            cpu.mem_write(character+ITEM_OFFSET, struct.pack("<20i", *values))
            cpu.mem_write(stack, struct.pack("<Iii", sentinel, 202, 4567))
            cpu.reg_write(UC_X86_REG_ESP, stack)
            reads, insertion = [], []
            def read_i(addr):
                return struct.unpack("<i", cpu.mem_read(addr,4))[0]
            def hook_read(_cpu, access, addr, size, value, _):
                if character+ITEM_OFFSET <= addr < character+ITEM_OFFSET+80:
                    if size != 4 or (addr-character-ITEM_OFFSET)%4:
                        raise AssertionError("unaligned slot access")
                    reads.append((addr-character-ITEM_OFFSET)//4)
            def hook(_cpu, addr, size, _):
                if (entry == FIND and FIND <= addr < 0x473c40
                        or entry == ADD and ADD <= addr < 0x475e90):
                    return
                sp = cpu.reg_read(UC_X86_REG_ESP)
                if addr == SET and entry == ADD:
                    # Stop at the native insertion call, before any mutation.
                    # The last three operands are character, physical slot, item.
                    insertion.append(tuple(read_i(sp+4+i*4) for i in (2,3,4)))
                    cpu.emu_stop()
                    return
                if addr in (CHECK_CHAR, CHECK_ITEM):
                    ret = 1
                elif addr == GET_CHAR:
                    ret = character
                else:
                    raise AssertionError(f"unmodeled call or execution {addr:#x}")
                cpu.reg_write(UC_X86_REG_EAX, ret)
                cpu.reg_write(UC_X86_REG_ESP, sp+4)
                cpu.reg_write(UC_X86_REG_EIP, read_i(sp)&0xffffffff)
            cpu.hook_add(UC_HOOK_CODE, hook)
            cpu.hook_add(UC_HOOK_MEM_READ, hook_read)
            cpu.emu_start(entry, sentinel, count=2000)
            expected_reads = list(range(FIRST, STOP if expected is None else expected+1))
            if reads != expected_reads:
                raise AssertionError(f"slot scan mismatch: {entry:#x}, {reads}, {expected_reads}")
            if entry == ADD and expected is not None:
                if insertion != [(202, expected, 4567)]:
                    raise AssertionError(f"native insertion operands mismatch: {insertion}")
            else:
                ret = cpu.reg_read(UC_X86_REG_EAX)
                want = (0xffffffff if entry == FIND else STOP) if expected is None else expected
                if insertion or cpu.reg_read(UC_X86_REG_EIP) != sentinel or ret != want:
                    raise AssertionError(f"slot return mismatch: {entry:#x}, {ret}, {want}")
            if bytes(cpu.mem_read(character+ITEM_OFFSET,80)) != struct.pack("<20i",*values):
                raise AssertionError("selection replay changed fixture")
            cases += 1
    return {"schema":"stoneage.recovered25.carried_slot_allocator_replay.r1",
            "exe_sha256":EXE_EXPECTED_SHA,"fixture_cases":cases,
            "physical_carried_first":FIRST,"physical_carried_last":STOP-1,
            "carried_slots":STOP-FIRST,"find_full_return":-1,"add_full_return":STOP,
            "insertion_call_operands_verified":True,"downstream_insertion_stubbed":True,
            "shop_count_replayed":False,"native_server_execution":False,
            "official_deployment_verified":False}


def replay_shop_count(raw):
    """Replay count and clamp with explicit initial accumulator zero and 0/1 validity stubs."""
    if (len(raw), hashlib.sha256(raw).hexdigest()) != (EXE_BYTES, EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, Uc
    from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBP,
        UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
    base, rows = sections(raw)
    end = max(rva+size for _,rva,size,_,_ in rows)
    scratch = 0x20000000
    frame, stack = scratch+0x9000, scratch+0x11000
    cases = 0
    for values, _ in fixtures():
        # -2 is the explicit invalid-but-not--1 fixture; validity is stubbed.
        empty = sum(v < 0 for v in values[FIRST:STOP])
        for requested in (1, 15, 16):
            cpu = Uc(UC_ARCH_X86, UC_MODE_32)
            cpu.mem_map(base,(end+4095)&~4095)
            for _,rva,size,ptr,_ in rows:
                if size:
                    cpu.mem_write(base+rva,raw[ptr:ptr+size])
            cpu.mem_map(scratch,0x14000)
            cpu.mem_write(frame+0xc,struct.pack("<i",202))
            cpu.mem_write(frame-0x84a4,struct.pack("<i",requested))
            cpu.reg_write(UC_X86_REG_EBP,frame)
            cpu.reg_write(UC_X86_REG_ESP,stack)
            cpu.reg_write(UC_X86_REG_ESI,0)
            seen, checked = [], []
            def read_i(addr):
                return struct.unpack("<i",cpu.mem_read(addr,4))[0]
            def hook(_cpu,addr,size,_):
                if 0x49c895 <= addr < 0x49c8f3:
                    return
                sp=cpu.reg_read(UC_X86_REG_ESP)
                if addr==0x42e2e0:
                    if read_i(sp+12)!=202:
                        raise AssertionError("shop count player operand")
                    slot=read_i(sp+16)
                    seen.append(slot)
                    ret=values[slot]
                elif addr==CHECK_ITEM:
                    value=read_i(sp+12)
                    checked.append(value)
                    ret=int(value>=0)
                else:
                    raise AssertionError(f"unmodeled shop count call {addr:#x}")
                cpu.reg_write(UC_X86_REG_EAX,ret&0xffffffff)
                cpu.reg_write(UC_X86_REG_ESP,sp+4)
                cpu.reg_write(UC_X86_REG_EIP,read_i(sp)&0xffffffff)
            cpu.hook_add(UC_HOOK_CODE,hook)
            cpu.emu_start(0x49c895,0x49c8f3,count=2000)
            if (cpu.reg_read(UC_X86_REG_EIP)!=0x49c8f3
                    or seen!=list(range(FIRST,STOP)) or checked!=values[FIRST:STOP]
                    or cpu.reg_read(UC_X86_REG_ESI)!=empty
                    or read_i(frame-0x84a4)!=min(requested,empty)):
                raise AssertionError("compiled shop count/clamp mismatch")
            cases+=1
    return {"shop_count_replayed":True,"shop_count_fixture_cases":cases,
            "shop_count_validity_stubbed":True,"shop_count_accumulator_initial_zero":True,
            "stale_invalid_count_can_differ_from_minus_one_allocator":True}


def replay_sale_cap(raw):
    """Execute the exact helper and the sale price/cap branch in isolation."""
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(EXE_BYTES,EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    from unicorn import UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,Uc
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,rows=sections(raw)
    end=max(max(rva+size for _,rva,size,_,_ in rows),0x6c63f4-base)
    scratch=0x20000000
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(end+4095)&~4095)
    for _,rva,size,ptr,_ in rows:
        if size:
            cpu.mem_write(base+rva,raw[ptr:ptr+size])
    cpu.mem_map(scratch,0x20000)
    character,stack,frame,sentinel=scratch+0x1000,scratch+0x11000,scratch+0x10000,scratch+0x1f000
    def put(addr,value):
        cpu.mem_write(addr,struct.pack("<I",value&0xffffffff))
    put(0x6c63f0,character)
    cases=0
    for n in range(6):
        put(character+0x24a4+0x140,n)
        put(stack,sentinel)
        put(stack+4,1)
        cpu.reg_write(UC_X86_REG_ESP,stack)
        cpu.emu_start(0x433c40,sentinel,count=100)
        cap=1_000_000+1_800_000*n
        if cpu.reg_read(UC_X86_REG_EIP)!=sentinel or cpu.reg_read(UC_X86_REG_EAX)!=cap:
            raise AssertionError("compiled wallet formula mismatch")
        for price,gold in ((13,cap-14),(13,cap-13),(13,cap-12),(-1,0)):
            put(frame-0x8228,gold)
            put(frame-0x822c,cap)
            cpu.reg_write(UC_X86_REG_EBP,frame)
            cpu.reg_write(UC_X86_REG_EAX,price&0xffffffff)
            hits=[]
            def stop(_cpu,addr,size,_):
                if addr in (0x49e298,0x49e331):
                    hits.append(addr)
                    cpu.emu_stop()
            hook=cpu.hook_add(UC_HOOK_CODE,stop)
            cpu.emu_start(0x49e27f,0x49e332,count=30)
            cpu.hook_del(hook)
            want=0x49e331 if price!=-1 and gold+price<cap else 0x49e298
            if hits!=[want]:
                raise AssertionError("compiled sale cap branch mismatch")
            cases+=1
    return {"wallet_formula_cases":6,"sale_cap_branch_cases":cases,
            "wallet_offset_semantics":"DESCENDANT_EXACT_FORMULA_CORRESPONDENCE",
            "native_sale_mutation_replayed":False}


# Return blocks verified in the same-carrier ITEM_getEquipPlace screen.
EQUIP_RETURNS = {0x4f9ac0:-1, 0x4f9aea:2, 0x4f9af1:3,
                 0x4f9af8:0, 0x4f9afc:1}

def equip_place_fixtures():
    # The 20 jump-table entries, out-of-range category, unused item, -1 item.
    yield from ((0,1,t) for t in range(20))
    yield 0,1,-1
    yield 0,1,20
    yield 0,1,21
    yield 0,0,1
    yield -1,1,1

def replay_equip_place(raw):
    """Exact compiled type->place selector, not full equip eligibility or mutation."""
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(EXE_BYTES,EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    from unicorn import UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,Uc
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,rows=sections(raw)
    end=max(max(rva+size for _,rva,size,_,_ in rows),0x61b654-base)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(end+4095)&~4095)
    for _,rva,size,ptr,_ in rows:
        if size:
            cpu.mem_write(base+rva,raw[ptr:ptr+size])
    scratch=0x20000000
    cpu.mem_map(scratch,0x10000)
    item,stack,sentinel=scratch+0x1000,scratch+0x8000,scratch+0xf000
    def put(addr,value):
        cpu.mem_write(addr,struct.pack("<I",value&0xffffffff))
    def read(addr):
        return struct.unpack("<I",cpu.mem_read(addr,4))[0]
    targets=[read(0x5a4d40+t*4) for t in range(20)]
    if not all(a in EQUIP_RETURNS for a in targets):
        raise AssertionError("unexpected compiled equipment jump target")
    put(0x61b650,1)
    put(0x61b640,item)
    cases=[]
    def guard(_cpu,addr,size,_):
        if not 0x4f9a70<=addr<0x4f9b03:
            raise AssertionError(f"equipment selector escaped scope: {addr:#x}")
    cpu.hook_add(UC_HOOK_CODE,guard)
    for index,used,category in equip_place_fixtures():
        put(item,used)
        put(item+0x10,category)
        before=bytes(cpu.mem_read(item,0x784))
        put(stack,sentinel)
        put(stack+4,202)
        put(stack+8,index)
        cpu.reg_write(UC_X86_REG_ESP,stack)
        cpu.emu_start(0x4f9a70,sentinel,count=100)
        want=EQUIP_RETURNS[targets[category]] if index==0 and used and 0<=category<20 else -1
        actual=struct.unpack("<i",struct.pack("<I",cpu.reg_read(UC_X86_REG_EAX)))[0]
        if cpu.reg_read(UC_X86_REG_EIP)!=sentinel or actual!=want:
            raise AssertionError("compiled equipment selector disagrees with return block")
        if bytes(cpu.mem_read(item,0x784))!=before:
            raise AssertionError("equipment selector mutated synthetic item")
        cases.append([index,used,category,actual])
    # A first-counter type-1 weapon is the initial material target.
    if cases[1][-1]!=2:
        raise AssertionError("type-1 weapon place differs from descendant hypothesis")
    return {"equip_place_fixture_cases":len(cases),
            "equip_place_results":cases,
            "equip_place_jump_targets":[hex(a) for a in targets],
            "equip_place_verified":True,
            "equip_eligibility_verified":False,
            "equip_mutation_replayed":False,
            "equipment_parameter_recompute_verified":False}

# The exact signed compare/branch pairs observed in bag->equip.
# The caller and item/character accessors are deliberately not executed.
EQUIP_COMPARE_WINDOWS = (
    (0x473d48,0x473d4a,0x473c75,0x473d50,"player_ge_requirement"),
    (0x473d8d,0x473d8f,0x473c75,0x473d95,"player_ge_requirement"),
    (0x473dd2,0x473dd4,0x473c75,0x473dda,"player_ge_requirement"),
    (0x473ebb,0x473ebd,0x473d0b,None,"requirement_le_player"),
)

def equip_compare_fixtures():
    for player,requirement in ((0,0),(0,1),(1,0),(5,5),(5,6),(6,5),
                               (0,-1),(-1,0),(500,501)):
        yield player,requirement

def replay_equip_comparisons(raw):
    """Replay individual signed comparison edges, not the whole equip gate."""
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(EXE_BYTES,EXE_EXPECTED_SHA):
        raise ValueError("recovered25 executable identity mismatch")
    from unicorn import UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,Uc
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_EIP
    base,rows=sections(raw)
    end=max(rva+size for _,rva,size,_,_ in rows)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(end+4095)&~4095)
    for _,rva,size,ptr,_ in rows:
        if size:
            cpu.mem_write(base+rva,raw[ptr:ptr+size])
    cases=0
    for start,branch,target,fallthrough,kind in EQUIP_COMPARE_WINDOWS:
        # cmp ebx,eax then a six-byte near conditional branch in this PE.
        # Decode branch length from the actual bytes (short/near).
        op=bytes(cpu.mem_read(branch,2))
        if op[0] in (0x7c,0x7e):
            next_va=branch+2
        elif op in (b"\x0f\x8c",b"\x0f\x8e"):
            next_va=branch+6
        else:
            raise AssertionError("equipment signed branch opcode drift")
        if fallthrough is not None and next_va!=fallthrough:
            raise AssertionError("equipment comparison fallthrough drift")
        for player,requirement in equip_compare_fixtures():
            left,right=(player,requirement) if kind=="player_ge_requirement" else (requirement,player)
            cpu.reg_write(UC_X86_REG_EBX,left&0xffffffff)
            cpu.reg_write(UC_X86_REG_EAX,right&0xffffffff)
            seen=[]
            def guard(_cpu,addr,size,_):
                seen.append(addr)
                if addr not in (start,branch):
                    cpu.emu_stop()
            hook=cpu.hook_add(UC_HOOK_CODE,guard)
            cpu.emu_start(start,0,count=3)
            cpu.hook_del(hook)
            branch_taken=player<requirement if kind=="player_ge_requirement" else requirement<=player
            want=target if branch_taken else next_va
            if seen!=[start,branch,want] or cpu.reg_read(UC_X86_REG_EIP)!=want:
                raise AssertionError("compiled equipment comparison edge mismatch")
            cases+=1
    return {"equip_comparison_fixture_cases":cases,
            "equip_comparison_edges_verified":True,
            "equip_full_eligibility_verified":False,
            "equip_comparison_operands":"SYNTHETIC_SIGNED_VALUES_NO_ACCESSOR_REPLAY"}

def shop_count_trace(path):
    """Exact bounded loop trace for subsequent dataflow review, not execution."""
    decoded = subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",
                                       str(path)], text=True, errors="replace",timeout=60)
    fn = [f for f in parse_disassembly(decoded) if f["symbol"]=="_NPC_SetNewItem"]
    if len(fn)!=1 or fn[0]["va"]!=0x49c7c0:
        raise ValueError("shop function identity")
    window=[(hex(a),s) for a,s in fn[0]["instructions"] if 0x49c895<=a<=0x49c8f7]
    if not 1<=len(window)<=45 or window[0][0]!="0x49c895":
        raise ValueError("shop loop trace extent")
    return window


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    args=p.parse_args()
    raw=args.exe.read_bytes()
    report=replay(raw)
    report.update(replay_shop_count(raw))
    report.update(replay_sale_cap(raw))
    report.update(replay_equip_place(raw))
    report.update(replay_equip_comparisons(raw))
    report["shop_count_loop_trace"]=shop_count_trace(args.exe)
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
