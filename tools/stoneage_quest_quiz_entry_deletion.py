"""Quiz entry deletion diagnostic, never a live inventory operation.

Execute exact original EntryItemDel only in a new synthetic CPU. The
normal entry predicate is separately measured and compared. Calling the
deletion helper directly with a failed predicate is a deliberately isolated
negative control, not an admission flow or actual ticket consumption.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_entry_threshold as accepted
from tools import stoneage_quest_quiz_entry_prerequisite as prerequisite
from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quiz_item_source as compiled
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,PERSON,RAM,SIZE,Probe,digest,symbols

DELETE="_NPC_EntryItemDel"
TEXT=RAM+35000
CONFIGS={
    2752:"genout/quz_809_18_19",
    2753:"genout/quz_812_28_14",
}


def cases(item):
    require(item in CONFIGS,"unreviewed entry item")
    other=2753 if item==2752 else 2752
    # Direct helper inputs include negative cases that a normal callback
    # must never admit. Report them separately from admitted controls.
    return (("missing",{},False),("wrong",{5:other},False),
            ("first",{5:item},False),("tail",{19:item},False),
            ("equipped_zero",{0:item},False),("equipped_four",{4:item},False),
            ("two_carried",{6:item,18:item},False),
            ("mixed_equipped_carried",{4:item,5:item},False),
            ("full",{**{i:other for i in range(5,20)},19:item},False),
            ("delete_failure",{5:item},True))


class _Deletion(accepted._Quiz):
    def __init__(self,raw,funcs):
        source={f["symbol"]:f for f in funcs}
        require(source[DELETE]["va"]==compiled.SYMBOLS[DELETE],"different original deletion entry")
        self.native_functions=(accepted.ENTRIES|native.PURE|{DELETE})&set(source)
        require({DELETE,accepted.ITEM}<=self.native_functions,"missing original deletion scope")
        self.instruction_sha256=digest(source[DELETE]["instructions"])
        Probe.__init__(self,raw,funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        def check(cpu,access,address,size,value,user):
            require(RAM<=address and address+size<=RAM+SIZE,"quiz deletion outside scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,check)

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if pc in self.allowed or name in native.STUBS or name in ("__CHAR_getItemIndex","__ITEM_CHECKINDEX","__ITEM_getInt"):
            return accepted._Quiz.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(cpu.reg_read(self.sp),24))
        require(ret in self.allowed and self.active==DELETE,"unreviewed deletion call")
        if name=="__CHAR_DelItem":
            require(c==PERSON and d in self.slots and self.items[self.slots[d]][0]==self.item
                    and not self.deletion_requests,"unexpected entry deletion")
            self.deletion_requests.append(d)
            if self.fail:
                result=0
            else:
                self.removed.append(d)
                del self.slots[d]
                result=1
        elif name=="_CHAR_getInt":
            require(a==PERSON and b in (4,5,6),"unreviewed deletion log character field")
            self.actor_reads.append(b)
            result={4:809,5:18,6:20}[b]
        elif name in ("__CHAR_getChar","_CHAR_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(index==PERSON and 0<=key<1024,"unexpected log actor")
            self.text_reads.append(["character",key])
            result=TEXT
        elif name in ("_ITEM_getChar","__ITEM_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(index in self.items and self.items[index][0]==self.item
                    and 0<=key<1024,"unexpected log item")
            self.text_reads.append(["item",key])
            result=TEXT
        elif name=="_LogItem":
            # Inert logging sink; bounded original call only, never export text.
            self.log_calls+=1
            require(self.log_calls==1,"repeated quiz deletion log")
            result=0
        else:
            raise native._Boundary(name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown_symbol")
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)

    def run_delete(self,item,operand,bag,fail):
        from unicorn import UcError
        require(item in CONFIGS and operand==f"{item}*1".encode()
                and type(fail) is bool,"unreviewed deletion input")
        self.reset(b"",{i:(v,0) for i,v in bag.items()})
        self.active,self.item,self.fail=DELETE,item,fail
        self.slot_reads,self.item_reads,self.deletion_requests=[],[],[]
        self.actor_reads,self.text_reads,self.log_calls=[],[],0
        self.write(RAM+1024,operand+b"\0")
        self.write(TEXT,b"isolated\0")
        value=None
        try:
            self.invoke(DELETE,PERSON,RAM+1024)
            require(self.boundary=="return","incomplete entry deletion")
            v=self.cpu.reg_read(self.ax)
            value=v if v<0x80000000 else v-0x100000000
            status="returned"
        except native._Boundary as exc:
            status="unmeasured_external_boundary:"+str(exc)
        except UcError:
            status="unmeasured_cpu_boundary"
        except (ValueError,UnicodeError):
            status="unmeasured_contract_boundary"
        after={slot:self.items[handle][0] for slot,handle in self.slots.items()}
        require(not self.added and not self.requested and not self.work
                and after=={k:v for k,v in bag.items() if k not in self.removed},
                "unexpected synthetic deletion effect")
        return dict(status=status,result=value,slot_reads=self.slot_reads,item_reads=self.item_reads,
                    deletion_requests=self.deletion_requests,removed=self.removed,after=sorted(after.items()),
                    actor_reads=self.actor_reads,text_fields=self.text_reads,log_calls=self.log_calls)


def qualify(rows):
    expected=[(item,label,bag,fail) for item in CONFIGS for label,bag,fail in cases(item)]
    require(len(rows)==len(expected)==20 and all(
        (r["item"],r["case"],dict(r["bag"]),r["fault"])==v
        for r,v in zip(rows,expected,strict=True)),"incomplete original deletion controls")
    complete=all(r["predicate"]["status"]=="returned" and r["deletion"]["status"]=="returned" for r in rows)
    verified=[]
    for row in rows:
        bag=dict(row["bag"])
        result=row["deletion"]
        want=sorted(k for k,v in bag.items() if v==row["item"])
        before=row["predicate"]
        if not row["fault"] and before["result"]==1 and want and result["status"]=="returned":
            verified.append(result["deletion_requests"]==result["removed"]==want[:1]
                            and dict(result["after"])=={k:v for k,v in bag.items() if k!=want[0]})
    anomalous=[dict(item=r["item"],case=r["case"],predicate=r["predicate"]["result"],
                    returned=r["deletion"]["result"])
               for r in rows if r["deletion"]["status"]=="returned" and r["deletion"]["result"]==1
               and not r["deletion"]["removed"]]
    expected_anomalies={(item,label,0 if label!="delete_failure" else 1)
                        for item in CONFIGS for label in ("missing","wrong","delete_failure")}
    exact_anomalies={(r["item"],r["case"],r["predicate"]) for r in anomalous}==expected_anomalies
    return dict(all_helpers_returned=complete,successful_single_copy_controls=len(verified),
                exact_false_success_controls=complete and exact_anomalies and len(anomalous)==6,
                exact_single_copy_delta=complete and len(verified)==14 and all(verified),
                success_without_removal_controls=anomalous,actual_consumption=False,
                actual_admission=False,actual_warp=False,actual_quiz_answered=False)


def private_check(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["entry_all_returned"] and receipt["summary"]["threshold_all_returned"]
            and receipt["source_configs"]==22,"unqualified predecessor")
    cfg,_=prerequisite.sources(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    compiled.compiled_quiz(raw)
    funcs=symbols(raw)
    predicate=accepted._Quiz(raw,funcs)
    probe=_Deletion(raw,funcs)
    rows=[]
    for item,path in CONFIGS.items():
        source=cfg[path]
        require(source["item"]==item and source["entry"]==f"{item}*1".encode(),"different entry operand")
        for name,bag,fail in cases(item):
            before=predicate.measure(accepted.ITEM,PERSON,source["entry"],bag)
            measured=probe.run_delete(item,source["entry"],bag,fail)
            require(measured==probe.run_delete(item,source["entry"],bag,fail),"nondeterministic deletion")
            rows.append(dict(item=item,path=path,case=name,bag=sorted(bag.items()),fault=fail,
                             source_sha256=source["source_sha256"],predicate=before,deletion=measured))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,deletion_instruction_sha256=probe.instruction_sha256,
                rows=rows,summary=qualify(rows),synthetic_inventory=True,synthetic_delete_service=True,
                native_callback_executed=False,log_text_exported=False,
                production_handler_enabled=False,save_modified=False)
