"""Original quiz-entry and score threshold helpers for event44 access.

Only authenticated PC helper bodies, pure parser functions and synthetic
read-only item index/id responses execute. No question, answer, player
allocation, item deletion, award, fee, coordinate validation or warp.
"""
from pathlib import Path
from hashlib import sha256
import re
import struct
from collections import Counter

from tools import stoneage_quest_request_quiz_walk as walk
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_probe import PERSON,RAM,SIZE,Probe,digest,symbols

NAME="STONEAGE-QUEST-STORY-MODULE-03-QUIZ-TIMEMAN-ORIGINAL-SOURCE-R1.json"
BLOB="f5f3581460e642c64a3dc71626cf0cba3d4a768e"
BORDER="_NPC_QuizBorderLine"
WARP="_NPC_QuizWarpBorderLine"
ITEM="_NPC_EntryItemCheck"
ENTRIES=frozenset((BORDER,WARP,ITEM))
FLOORS=(809,829,849)
SCORES=(0,1,9,10,11)
TICKET=2752


def fields(raw):
    result={}
    allowed={b"Type",b"Answer",b"Level",b"Quiznum",b"Border",b"Warp",b"EntryItem",b"GetItem",b"EntryStone"}
    for line in raw.splitlines():
        k,sep,v=line.strip().partition(b":")
        if sep and k in allowed:
            require(k not in result,"duplicate quiz numeric field")
            result[k]=v
    return result


def source(root):
    index=_load(NAME,BLOB)
    rows=index["source_creation_references"]
    pins={r["source_parameter_path"]:r for r in index["source_parameter_files"]}
    require(len(rows)==56 and len(pins)==55,"different quiz source extent")
    creates=[r for r in rows if r["family"]=="npcgen_quiz" and r["original_floorid_numeric"] in FLOORS]
    require([r["original_floorid_numeric"] for r in creates]==list(FLOORS)
            and [r["create_block_ordinal"] for r in creates]==[6,13,20]
            and all(r["source_create_path"]==walk.GATES and r["original_spawn_int4"]==[18,19,18,19]
                    for r in creates),"different three original quiz owners")
    # Exact CREATE, map and retained ordinary placement references; no route admitted.
    walk._check_files(root,walk._sources())
    result=[]
    for r in creates:
        floor=r["original_floorid_numeric"]
        p=r["source_parameter_path"]
        pin=pins[p]
        raw=checked(root,"data/npc/"+p,(pin["original_bytes"],pin["original_sha256"]))
        require(pin["original_sha256"]==r["original_parameter_sha256"],"different quiz parameter source")
        values=fields(raw)
        require(set(values)=={b"Type",b"Answer",b"Level",b"Quiznum",b"Border",b"Warp",b"EntryItem"}
                and tuple(int(values[k]) for k in (b"Type",b"Answer",b"Level",b"Quiznum"))==(1,7,12,10)
                and values[b"EntryItem"]==b"2752*1"
                and values[b"Border"].split(b",",1)[0]==b"10","unexpected quiz scope")
        match=re.fullmatch(rb"(\d+),(\d+)\.(\d+)\.(\d+),(\d+),(\d+)\.(\d+)\.(\d+)",values[b"Warp"])
        require(match is not None,"different quiz warp literal shape")
        ints=list(map(int,match.groups()))
        require(ints==pin["original_warp_literal_digit_sequence"]==[10,floor,18,15,0,floor-8,27,21],
                "different original two targets")
        result.append((floor,values,dict(floor=floor,ordinal=r["create_block_ordinal"],source_sha256=pin["original_sha256"],
                                         ticket=TICKET,count=1,question_count=10,level_literal=12,
                                         type_literal=1,answer_literal=7,warp_literals=ints)))
    return result


def screen(funcs):
    rows=[]
    for f in funcs:
        name=f["symbol"]
        if not ("quiz" in name.lower() or "entryitem" in name.lower()):
            continue
        calls=Counter()
        for _,op in f["instructions"]:
            match=re.search(r"<([^>]+)>$",op)
            if match and op.startswith(("call","jmp")):
                calls[match[1]]+=1
        rows.append(dict(symbol=name,instruction_sha256=digest(f["instructions"]),
                         count=len(f["instructions"]),direct_targets=dict(sorted(calls.items()))))
    require(len({r["symbol"] for r in rows})==len(rows)
            and ENTRIES<={r["symbol"] for r in rows},"missing original quiz entry")
    return rows


class _Quiz(native._Parser):
    def __init__(self,raw,funcs):
        self.native_functions=(ENTRIES|native.PURE)&{f["symbol"] for f in funcs}
        require(ENTRIES<=self.native_functions,"missing original quiz helper")
        Probe.__init__(self,raw,funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        def writes(cpu,access,address,size,value,user):
            require(RAM<=address and address+size<=RAM+SIZE,"quiz write outside scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,writes)

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(cpu.reg_read(self.sp),24))
        require(ret in self.allowed,"unexpected quiz helper caller")
        if name=="__CHAR_getItemIndex":
            require(c==PERSON and 0<=d<20,"quiz inventory read out of scope")
            self.slot_reads.append(d)
            value=self.slots.get(d,-1)
        elif name=="__ITEM_CHECKINDEX":
            require(c==0xffffffff or c in self.items,"unqualified item handle")
            value=int(c in self.items)
        elif name=="__ITEM_getInt":
            require(c in self.items and d==0,"quiz item read outside ID")
            self.item_reads.append(c-1000)
            value=self.items[c][0]
        else:
            raise native._Boundary(name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown_symbol")
        self.hooks[name]+=1
        cpu.reg_write(self.ax,value&0xffffffff)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)

    def measure(self,name,arg,operand,bag):
        from unicorn import UcError
        require(name in ENTRIES and len(operand)<1024 and b"\0" not in operand,"quiz operand scope")
        self.reset(b"",{slot:(item,0) for slot,item in bag.items()})
        self.slot_reads,self.item_reads=[],[]
        self.write(RAM+1024,operand+b"\0")
        status,value="returned",None
        try:
            require(type(arg) is int and -(1<<31)<=arg<(1<<31),"quiz integer argument range")
            self.invoke(name,arg&0xffffffff,RAM+1024)
            require(self.boundary=="return","incomplete quiz helper")
            v=self.cpu.reg_read(self.ax)
            value=v if v<0x80000000 else v-0x100000000
        except native._Boundary as exc:
            status="unmeasured_external_boundary:"+str(exc)
        except UcError:
            status="unmeasured_cpu_boundary"
        except (ValueError,UnicodeError):
            status="unmeasured_contract_boundary"
        require(not any((self.removed,self.ended,self.added,self.requested)),"quiz helper altered items")
        return dict(status=status,result=value,slot_reads=self.slot_reads,item_reads=self.item_reads)


def ticket_cases():
    return (("empty",{}),("wrong_item",{5:2753}),("first_carried",{5:TICKET}),
            ("last_carried",{19:TICKET}),("first_equipped",{0:TICKET}),
            ("last_equipped",{4:TICKET}),("two_carried",{5:TICKET,6:TICKET}),
            ("full_without_ticket",{i:2753 for i in range(20)}))


def summarize(rows):
    require([r["floor"] for r in rows]==list(FLOORS),"quiz scope")
    measured=all(x["status"]=="returned" for r in rows for x in (*r["warp"],*r["border"],*r["entry"]))
    warp_matches=measured and all([x["result"] for x in r["warp"]]==[3,3,3,1,1] for r in rows)
    carried=measured and all({x["case"]:x["result"] for x in r["entry"]}.items()>=
                             {"empty":0,"wrong_item":0,"first_carried":1,"last_carried":1,
                              "two_carried":1,"full_without_ticket":0}.items() for r in rows)
    return dict(all_helpers_returned=measured,warp_threshold_indices_match=warp_matches,
                carried_ticket_cases_verified=carried,
                equipped_ticket_results=[[r["floor"],*[x["result"] for x in r["entry"]
                                         if x["case"] in ("first_equipped","last_equipped")]] for r in rows],
                actual_quiz_answered=False,actual_ticket_consumed=False,actual_warp=False,
                actual_pet_created=False,route_admitted=False)


def private_check(root):
    root=Path(root).resolve()
    bound=source(root)
    raw=checked(root,"gmsv.exe",(1897867,native.EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    inventory=screen(funcs)
    probe=_Quiz(raw,funcs)
    def collect():
        rows=[]
        for floor,values,meta in bound:
            rows.append(dict(**meta,
                warp=[dict(score=n,**probe.measure(WARP,n,values[b"Warp"],{})) for n in SCORES],
                border=[dict(score=n,**probe.measure(BORDER,n,values[b"Border"],{})) for n in SCORES],
                entry=[dict(case=label,**probe.measure(ITEM,PERSON,values[b"EntryItem"],bag))
                       for label,bag in ticket_cases()]))
        return rows
    rows=collect()
    require(rows==collect(),"nondeterministic quiz helpers")
    return dict(carrier_sha256=native.EXE_EXPECTED_SHA,functions=inventory,rows=rows,
                summary=summarize(rows),synthetic_inventory=True,private_text_exported=False,
                actual_question_table_loaded=False,production_handler_enabled=False,user_save_modified=False)
