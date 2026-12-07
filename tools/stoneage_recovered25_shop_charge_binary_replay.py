"""Execute preserved shop display arithmetic and purchase control flow in x86.

The executable is pinned; all external helpers are explicit deterministic
stubs. This is not native merchant/server execution or family ledger proof.
Only aggregate counts and the binary constant are emitted.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_world37_capture_required_table import EXE_EXPECTED_SHA
from tools.stoneage_item_shop_model import buy_unit_price, simulate_purchase


def replay(data):
    from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, Uc
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_ESP,
        UC_X86_REG_EIP, UC_X86_REG_EFLAGS, UC_X86_REG_FPCW,
    )
    if hashlib.sha256(data).hexdigest() != EXE_EXPECTED_SHA:
        raise ValueError("shop replay executable fingerprint mismatch")
    base, rows = sections(data)
    end = max(rva+size for _,rva,size,_,_ in rows)
    scratch = 0x20000000
    frame, stack, sentinel = scratch+0x5000, scratch+0x8000, scratch+0xa000

    def new_cpu():
        cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(base,(end+4095)&~4095)
        for _,rva,size,ptr,_ in rows:
            if size:
                cpu.mem_write(base+rva,data[ptr:ptr+size])
        cpu.mem_map(scratch,0xb000)
        cpu.reg_write(UC_X86_REG_FPCW,0x037f)
        cpu.reg_write(UC_X86_REG_EFLAGS,2)
        return cpu

    def read_i(cpu,address):
        return struct.unpack("<i",cpu.mem_read(address,4))[0]

    probe = new_cpu()
    tax_rate, = struct.unpack("<d",probe.mem_read(0x59d1a0,8))
    if not 0 <= tax_rate <= 1:
        raise ValueError("family tax multiplier outside bounded domain")

    display_cases = 0
    for cost in (0,1,10,101,9999):
        for rate in (0.,0.5,0.75,1.,1.25,1.5,2.):
            cpu = new_cpu()
            cpu.reg_write(UC_X86_REG_EBP,frame)
            cpu.reg_write(UC_X86_REG_ESP,stack)
            cpu.reg_write(UC_X86_REG_ESI,cost)
            cpu.mem_write(frame+0xc,struct.pack("<d",rate))
            cpu.emu_start(0x49bf1f,0x49bf67,count=100)
            if cpu.reg_read(UC_X86_REG_EIP)!=0x49bf67 or read_i(cpu,frame-0x520)!=buy_unit_price(cost,rate):
                raise AssertionError("compiled display price arithmetic mismatch")
            if cpu.reg_read(UC_X86_REG_FPCW)!=0x037f:
                raise AssertionError("display price did not restore x87 control word")
            display_cases += 1

    cases = 0
    failures = 0
    for cost,rate in ((10,1.),(101,.5),(101,1.25),(1,.5),(9999,1.5)):
        for quantity in (1,3):
            total=buy_unit_price(cost,rate)*quantity
            fixtures=[(total,False,None,None),(total+100,True,None,None)]
            if total:
                fixtures.append((total-1,False,None,None))
            if quantity>1:
                fixtures.extend(((total+100,False,1,None),(total+100,True,None,1)))
            for gold,tax_result,fail_create,fail_add in fixtures:
                cpu = new_cpu()
                npc,player,item=101,202,12856
                cpu.mem_write(stack,struct.pack("<Iiiiid",sentinel,npc,player,item,quantity,rate))
                cpu.reg_write(UC_X86_REG_ESP,stack)
                events=[]
                state={"gold":gold,"created":0,"added":0}
                tax=int(Fraction.from_float(tax_rate)*total)
                def hook(cpu,address,size,_):
                    if 0x49c600<=address<0x49c7c0:
                        return
                    sp=cpu.reg_read(UC_X86_REG_ESP)
                    def arg(i):
                        return read_i(cpu,sp+4+4*i)
                    ret=0
                    if address==0x4fbc00:
                        assert arg(0)==item
                        events.append(("cost",item))
                        ret=cost
                    elif address==0x42db90:
                        assert (arg(0),arg(1))==(player,9)
                        events.append(("gold_check",state["gold"]))
                        ret=state["gold"]
                    elif address==0x490170:
                        assert (arg(0),arg(1),arg(2))==(npc,player,tax)
                        events.append(("tax_callback",tax))
                        ret=int(tax_result)
                    elif address==0x55ad30:
                        ret=scratch+0x1000
                    elif address in (0x55ae00,0x55af50):
                        pass
                    elif address==0x4fa7d0:
                        assert arg(0)==item
                        index=state["created"]
                        events.append(("create",index))
                        state["created"]+=1
                        ret=-1 if index==fail_create else 1000+index
                    elif address==0x475d50:
                        index=state["created"]-1
                        assert (arg(0),arg(1))==(player,1000+index)
                        events.append(("insert",index))
                        if index==fail_add:
                            ret=-1
                        else:
                            ret=state["added"]
                            state["added"]+=1
                    elif address==0x473740:
                        assert (arg(0),arg(1))==(player,state["added"]-1)
                        events.append(("send",state["added"]-1))
                    elif address==0x4f72a0:
                        assert arg(0)==1000+fail_add
                        events.append(("cleanup",fail_add))
                    elif address==0x434020:
                        assert (arg(2),arg(3))==(player,total)
                        events.append(("deduct",total))
                        state["gold"]-=total
                    else:
                        raise AssertionError(f"unmodeled shop replay instruction {address:#x}")
                    return_va,=struct.unpack("<I",cpu.mem_read(sp,4))
                    cpu.reg_write(UC_X86_REG_EAX,ret&0xffffffff)
                    cpu.reg_write(UC_X86_REG_ESP,sp+4)
                    cpu.reg_write(UC_X86_REG_EIP,return_va)
                cpu.hook_add(UC_HOOK_CODE,hook)
                cpu.emu_start(0x49c600,sentinel,count=20000)
                expected=simulate_purchase(gold=gold,base_cost=cost,buy_rate=rate,
                    requested_quantity=quantity,empty_inventory_slots=quantity,
                    fail_create_at=fail_create,fail_add_at=fail_add)
                sequence=[("cost",item),("gold_check",gold)]
                if gold>=total:
                    sequence.append(("tax_callback",tax))
                    for i in range(quantity):
                        sequence.append(("create",i))
                        if i==fail_create:
                            break
                        sequence.append(("insert",i))
                        if i==fail_add:
                            sequence.append(("cleanup",i))
                            break
                        sequence.append(("send",i))
                    if expected["success"]:
                        sequence.append(("deduct",total))
                if (cpu.reg_read(UC_X86_REG_EIP)!=sentinel
                        or cpu.reg_read(UC_X86_REG_EAX)!=int(expected["success"])
                        or state["gold"]!=expected["gold_after"]
                        or state["added"]!=expected["items_added"]
                        or events!=sequence):
                    raise AssertionError(f"compiled purchase replay mismatch at case {cases}")
                cases+=1
                failures+=int(not expected["success"])
    return {"schema":"stoneage.recovered25.shop_charge_binary_replay.r1",
            "exe_sha256":EXE_EXPECTED_SHA,"compiled_display_cases":display_cases,
            "compiled_charge_cases":cases,"rejection_or_partial_failure_cases":failures,
            "family_tax_callback_multiplier":tax_rate,
            "family_tax_callback_before_creation":True,
            "external_helpers_stubbed":True,"native_family_ledger_proven":False,
            "native_full_merchant_execution_proven":False,
            "historical_official_deployment_verified":False}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--exe",type=Path,required=True)
    args=ap.parse_args()
    print(json.dumps(replay(args.exe.read_bytes()),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
