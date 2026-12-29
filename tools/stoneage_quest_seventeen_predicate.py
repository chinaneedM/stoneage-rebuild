"""Request 17: original FREE predicate, isolated at its selector return.

Reuse the qualified PC selector frame and fingerprints from the 10202 probe.
No synthetic materials enter a runtime session. No selection message, reply,
MONEY branch, action dispatcher, warp, payment, deletion, or actual battle runs.
"""
from pathlib import Path
import struct

from tools.stoneage_map_world_10202_gate_replay import (
    NPC, PERSON, FD, START, RETURN, SCRATCH, FRAME, STACK, BUF,
)
from tools.stoneage_map_world_10202_predicate import (
    PASS, SELECT, PREDICATES, inventory, require, EXE_BYTES, EXE_EXPECTED_SHA,
)
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import symbols
from tools.stoneage_quest_request_seventeen_sources import GATE, NPC as NPC_INDEX, read, _gate
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_transport_usage_probe import merge_file

ITEMS = (2457, 2458, 2459)
FREE = b"ITEM=2457&ITEM=2458&ITEM=2459"


def cases():
    # Retain the actual request-17 held item IDs in every ordinary bag.
    held = {5: 2427, 6: 2505}
    rows = [
        ("subset_" + str(mask), {**held, **{
            7+i: n for i, n in enumerate(ITEMS) if mask & (1 << i)
        }}, int(mask == 7))
        for mask in range(8)
    ]
    rows += [
        ("reversed_tail", {**held, 17:2459, 18:2458, 19:2457}, 1),
        ("duplicates_without_last", {**held, 7:2457, 8:2457, 9:2458, 10:2458}, 0),
        ("missing_in_equipped", {**held, 4:2459, 7:2457, 8:2458}, 0),
        ("all_in_equipped", {**held, 0:2457, 1:2458, 2:2459}, 0),
        ("all_with_duplicate", {**held, 7:2457, 8:2457, 9:2458, 10:2459}, 1),
    ]
    return rows


def compare(rows):
    expected = cases()
    require(len(rows) == len(expected), "material control coverage")
    require([r["case"] for r in rows] == [r[0] for r in expected], "material control order")
    for row, (_, bag, want) in zip(rows, expected, strict=True):
        require(row["result"] == want and row["items"] == [[k,v] for k,v in sorted(bag.items())]
                and row["fields"] == ["free"] and PASS in row["visited"]
                and row["work"] == [[PERSON,96,want]]
                and row["slots"] and all(5 <= s <= 19 for s in row["slots"])
                and all(s in bag and 5 <= s <= 19 for s in row["item_reads"]),
                "different original FREE result or read scope")
    return dict(cases=len(rows), passed=sum(r["result"] for r in rows),
                refused=sum(not r["result"] for r in rows),
                conjunction_verified=True, carried_slot_scope_verified=True,
                predicate_only=True, warp_executed=False, battle_run=False,
                material_obtained=False, user_save_modified=False)


def replay(raw, funcs, script):
    from unicorn import (Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE,
                         UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE)
    from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EDX, UC_X86_REG_EDI,
                                   UC_X86_REG_EBP, UC_X86_REG_ESP, UC_X86_REG_EIP)
    records = inventory(funcs)
    fields = key_fields(script)
    require(fields.get(b"free") == [FREE] and fields.get(b"warp") == [b"20807,13,35"]
            and fields.get(b"money") == [b"-1"], "different original gate")
    base, parts = sections(raw)
    size = max(rva+n for _,rva,n,_,_ in parts)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(base, (size+4095)&~4095, UC_PROT_READ|UC_PROT_EXEC)
    for _, rva, n, offset, _ in parts:
        if n:
            cpu.mem_write(base+rva, raw[offset:offset+n])
    cpu.mem_map(SCRATCH, 0x11000, UC_PROT_READ|UC_PROT_WRITE)
    context = cpu.context_save()
    names = {f["va"]:f["symbol"] for f in funcs}
    allowed = {pc for f in funcs for pc,_ in f["instructions"]
               if f["symbol"] in PREDICATES or
               (f["symbol"] == SELECT and START <= pc <= RETURN)}
    require({START, RETURN} <= allowed, "selector frame boundary drift")
    state = {}

    def string(p):
        require(base <= p < base+size or SCRATCH <= p < FRAME, "unexpected string pointer")
        end = base+size if p < SCRATCH else FRAME
        raw_string = bytes(cpu.mem_read(p, min(4096,end-p)))
        require(b"\0" in raw_string, "unbounded string")
        return raw_string.partition(b"\0")[0]

    def copy(p, value, capacity):
        require(SCRATCH <= p < FRAME and len(value) < capacity and p+len(value) < FRAME,
                "scratch copy extent")
        cpu.mem_write(p,value+b"\0")

    def check_write(uc, access, address, count, value, user):
        require(SCRATCH <= address and address+count <= SCRATCH+0x11000,
                "write outside synthetic memory")

    def visit(uc,pc,size,user):
        if pc == RETURN:
            state["result"] = uc.reg_read(UC_X86_REG_EAX)
            uc.emu_stop()
            return
        name = names.get(pc)
        if pc in allowed:
            if name in PREDICATES:
                state["visited"].append(name)
            return
        sp=uc.reg_read(UC_X86_REG_ESP)
        ret,a,b,c,d,e,f,g = struct.unpack("<8I",uc.mem_read(sp,32))
        require(ret in allowed, "unexpected predicate call")
        if name == "_NPC_Util_GetStrFromStrWithDelim":
            key=string(b).lower()
            require(a==BUF and key==b"free", "outside FREE field")
            state["fields"].append("free")
            copy(c,FREE,d)
            result=c
        elif name == "_getStringFromIndexWithDelim_body":
            sep=string(b)
            require(sep in (b",",b"&",b"=",b">") and 1<=c<=4,
                    "unexpected predicate token")
            tokens=string(a).split(sep)
            part=tokens[c-1] if c<=len(tokens) else None
            copy(d,part or b"",e)
            result=int(part is not None)
        elif name in ("_strstr","_strchr"):
            i=string(a).find(string(b) if name=="_strstr" else bytes([b]))
            result=0 if i<0 else a+i
        elif name == "_strcmp":
            left,right=string(a),string(b)
            result=int(left>right)-int(left<right)
        elif name == "_atoi":
            result=int(string(a))
        elif name == "_strcpy":
            copy(a,string(b),1024)
            result=a
        elif name == "__CHAR_setWorkInt":
            # Previous exact PC 10202 selector observations established
            # the FREE result field 96 on the synthetic player. No other
            # work fields or any live mutation are admitted here.
            require(c==PERSON and d==96 and e in (0,1) and not state["work"],
                    "unexpected FREE result work write")
            state["work"].append([c,d,e])
            result=1
        elif name == "__CHAR_getItemIndex":
            require(c==PERSON and 0<=d<20, "unexpected synthetic actor or slot")
            state["slots"].append(d)
            result=1000+d if d in state["bag"] else -1
        elif name == "__ITEM_CHECKINDEX":
            require(c==0xffffffff or c-1000 in state["bag"], "unexpected item handle")
            result=int(c!=0xffffffff)
        elif name == "__ITEM_getInt":
            require(c-1000 in state["bag"] and d==0, "unexpected item field")
            state["item_reads"].append(c-1000)
            result=state["bag"][c-1000]
        else:
            raise ValueError("unqualified original material predicate call: "+str(name))
        uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
        uc.reg_write(UC_X86_REG_ESP,sp+4)
        uc.reg_write(UC_X86_REG_EIP,ret)

    cpu.hook_add(UC_HOOK_MEM_WRITE,check_write)
    cpu.hook_add(UC_HOOK_CODE,visit)

    def sample(label,bag):
        cpu.context_restore(context)
        cpu.mem_write(SCRATCH,bytes(0x11000))
        cpu.mem_write(FRAME-0x3aa4,struct.pack("<I",NPC))
        cpu.mem_write(FRAME-0x3ab0,struct.pack("<I",FD))
        copy(BUF,script,0x3000)
        for reg,value in ((UC_X86_REG_EDX,0x400),(UC_X86_REG_EDI,PERSON),
                          (UC_X86_REG_EBP,FRAME),(UC_X86_REG_ESP,STACK)):
            cpu.reg_write(reg,value)
        state.clear()
        state.update(bag=bag,fields=[],visited=[],slots=[],item_reads=[],work=[])
        cpu.emu_start(START,0,count=100000)
        require(state.get("result") in (0,1), "original FREE did not return")
        return dict(case=label,items=[[k,v] for k,v in sorted(bag.items())],
                    **{k:v for k,v in state.items() if k!="bag"})

    rows=[sample(label,bag) for label,bag,_ in cases()]
    require(rows==[sample(label,bag) for label,bag,_ in cases()], "predicate replay drift")
    return dict(summary=compare(rows),rows=rows,
                fingerprints={k:records[k]["sha256"] for k in sorted(PREDICATES)},
                selector_sha256=records[SELECT]["sha256"],
                standard_string_stubs=True, synthetic_inventory=True,
                confirmation_callback_executed=False, production_handler_enabled=False)


def private_check(root):
    root=Path(root).resolve()
    doc=read(NPC_INDEX)
    gate=_gate(doc)
    pins={p:(n,sha) for p,n,sha,*_ in doc["source_files"]}
    data=checked(root,"data/npc/"+GATE,pins[GATE])
    require(data.splitlines()[:3]==[b"WARP:20807,13,35",b"FREE:"+FREE,b"MONEY:-1"]
            and gate["source"]==[20807,11,37] and gate["target"]==[20807,13,35],
            "different original source gate")
    raw=checked(root,"gmsv.exe",(EXE_BYTES,EXE_EXPECTED_SHA))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,source_sha256=gate["source_sha256"],
                source=gate["source"],target=gate["target"],**replay(raw,symbols(raw),
                merge_file(root/"data/npc"/GATE)))
