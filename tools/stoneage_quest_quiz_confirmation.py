"""Original Quiz confirmation selector case1, stopped before question or send.

Actual native selector and EntryItemCheck execute. Source string lookup,
connection, session allocation and deletion effects are explicit stubs.
No real allocation, ticket consumption, quiz question or player write.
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
from tools.stoneage_quest_exchange_probe import NPC,PERSON,RAM,SIZE,STACK,END,Probe,EXE_EXPECTED_SHA,digest,symbols
from tools.stoneage_quiz_usage_probe import merge_file,field

SELECT="_NPC_Quiz_selectWindow"
WINDOW="_NPC_QuizWindowTalked"
WINDOW_HASH="0cebebe611ab3af643149228a1b1931b541c91492056c427475b6c058b0a8e35"
START_SEQ=284
ENTRY=accepted.ITEM
ALLOC="_NPC_PlayerCheck"
DELETE="_NPC_EntryItemDel"
SEND="_lssproto_WN_send"
HASH="6fa6b05caffc0a6ca4829d5ccd2dddf8d721f91e556edcddf8d3fbebe7217828"
KEYS={b"EntryItem",b"EntryStone",b"NoEntryMsg"}
PATHS=("genout/quz_809_18_19","genout/quz_829_18_19","genout/quz_849_18_19","genout/quz_812_28_14")
TEXT=RAM+35000
INVENTORY=("__CHAR_getItemIndex","__ITEM_CHECKINDEX","__ITEM_getInt")


def cases(item):
    other=2753 if item==2752 else 2752
    require(item in (2752,2753),"unexpected quiz item")
    return (
        ("missing",{},1,1,False),
        ("wrong",{5:other},1,1,False),
        ("allocation_refused",{5:item},0,1,False),
        ("deletion_return_zero",{5:item},1,0,False),
        ("normal",{5:item},1,1,True),
        ("deletion_false_success",{5:item},1,1,False),
        ("equipped_only",{0:item},1,1,True),
        ("mixed",{4:item,5:item},1,1,True),
    )


class _Selector(accepted._Quiz):
    def __init__(self,raw,functions):
        by={f["symbol"]:f for f in functions}
        original=by[SELECT]
        require(original["va"]==compiled.SYMBOLS[SELECT] and digest(original["instructions"])==HASH,
                "different original quiz selector")
        require(digest(by[WINDOW]["instructions"])==WINDOW_HASH,"different original window callback")
        from unicorn.x86_const import (UC_X86_REG_EDX,UC_X86_REG_ECX,UC_X86_REG_EBX,
            UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP)
        self.argument_regs={"eax":self.ax} if hasattr(self,"ax") else {}
        self.argument_regs.update(edx=UC_X86_REG_EDX,ecx=UC_X86_REG_ECX,ebx=UC_X86_REG_EBX,
                                  esi=UC_X86_REG_ESI,edi=UC_X86_REG_EDI,ebp=UC_X86_REG_EBP)
        self.native_functions=({WINDOW,SELECT,ENTRY}|native.PURE)&set(by)
        require({WINDOW,SELECT,ENTRY}<=self.native_functions,"missing original selector scope")
        self.tail={m[1] for fn in (original,by[WINDOW]) for _,op in fn["instructions"]
                   if op.startswith("jmp") and (m:=re.search(r"<([^>]+)>$",op))}
        self.direct={fn["symbol"]:{ins[i+1][0] for i,(_,op) in enumerate(ins[:-1])
                     if op.startswith("call") and op.endswith("<"+SELECT+">")}
                     for fn in (original,by[WINDOW]) for ins in (fn["instructions"],)}
        self.frame_sizes={}
        ins=original["instructions"]
        for i,(_,op) in enumerate(ins):
            if i and i+1<len(ins) and op.startswith("call") and op.endswith("<___chkstk>"):
                match=re.fullmatch(r"mov\s+eax,\s*0x([0-9a-fA-F]+)",ins[i-1][1])
                if match:
                    self.frame_sizes[ins[i+1][0]]=int(match[1],16)
        Probe.__init__(self,raw,functions)
        self.argument_regs["eax"]=self.ax
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._scratch_only)

    def _scratch_only(self,cpu,access,address,size,value,user):
        require(RAM<=address and address+size<=RAM+SIZE,"quiz selector wrote outside scratch")

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        self.last=name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else self.last
        if pc in self.pending and self.pending[pc]==ENTRY:
            self.sequence.append(["predicate_return",cpu.reg_read(self.ax)])
        sp=cpu.reg_read(self.sp)
        if name==WINDOW:
            ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
            require(ret==END and sp==STACK and (a,b,c,d,e)==(NPC,PERSON,START_SEQ,4,TEXT)
                    and not self.window_entered,"unexpected original window entry")
            self.window_entered=True
        elif name==SELECT:
            ret,a,b,c=struct.unpack("<4I",cpu.mem_read(sp,16))
            wanted=(NPC,PERSON,2 if self.entered else 1)
            observed={k:cpu.reg_read(v) for k,v in self.argument_regs.items()}
            observed.update({"stack"+str(n):v for n,v in enumerate(
                struct.unpack("<6I",cpu.mem_read(sp+4,24)),1)})
            lanes={role:sorted(k for k,v in observed.items() if v==want)
                   for role,want in zip(("npc","person","branch"),wanted,strict=True)}
            source=SELECT if self.entered else WINDOW
            tail=ret==END and SELECT in self.tail
            direct=ret in self.direct[source]
            self.selector_entries.append(dict(branch=wanted[2],matching_argument_lanes=lanes,
                original_direct_call=direct,original_tail_return=tail))
            # The public callback is the authority for the actual argument
            # registers. Do not inject or reorder internal arguments, even
            # if the compiler's private convention differs from cdecl or
            # GCC regparm(3). Exact helper actor checks remain mandatory.
            require((direct or tail) and self.window_entered and all(lanes.values())
                    and self.distance_calls==1,"unqualified original selector arguments")
            if not self.entered:
                self.entered=True
                self.selector_lanes=lanes
                self.selector_abi="original_caller_observed"
            else:
                common={k:sorted(set(v)&set(self.selector_lanes[k])) for k,v in lanes.items()}
                self.selector_entries[-1]["consistent_argument_lanes"]=common
                require(all(common.values()),"changed original selector argument lanes")
                self.sequence.append(["before_question_branch",2])
                self.boundary="before_question_branch"
                cpu.emu_stop()
                return
        elif name==ENTRY and pc in self.allowed:
            ret,a,b=struct.unpack("<3I",cpu.mem_read(sp,12))
            require(ret in self.allowed and a==PERSON and self.string(b)==self.operand
                    and not self.sequence,"unexpected predicate entry")
            self.sequence.append(["predicate_entry",self.item])
        if name=="___chkstk" and pc not in self.allowed:
            ret,=struct.unpack("<I",cpu.mem_read(sp,4))
            length=cpu.reg_read(self.ax)
            self.frames.append(length)
            require(ret in self.allowed and length>0 and (length<65536 or self.frame_sizes.get(ret)==length)
                    and sp-length>TEXT+4096,"unreviewed original selector frame")
            self.hooks[name]+=1
            cpu.reg_write(self.ax,0)
            cpu.reg_write(self.sp,sp-length+4)
            cpu.reg_write(self.ip,ret)
            return
        if pc in self.allowed or name in native.STUBS or name in INVENTORY:
            return accepted._Quiz.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(sp,28))
        tail=name==SEND and ret==END and sp==STACK and SEND in self.tail
        require(ret in self.allowed or tail,"unexpected selector caller")
        if name=="_NPC_Util_CharDistance":
            require((a,b)==(PERSON,NPC) and not self.entered,"unexpected original confirmation distance")
            self.distance_calls+=1
            result=1
        elif name=="_getfdFromCharaIndex":
            self.connection_actor_matches=(a==PERSON)
            require(self.connection_actor_matches,"unexpected selector connection")
            result=1
        elif name=="_NPC_Util_GetArgStr":
            require(a==NPC and len(self.script)<c and not self.fields,"unexpected selector argument read")
            self.write(b,self.script+b"\0")
            result=b
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            key=self.string(b)
            require(self.string(a)==self.script and key in KEYS and 0<d<=32768,
                    "unreviewed selector field")
            value=field(self.script,key)
            self.fields.append([key.decode("ascii"),value is not None])
            if value is None:
                result=0
            else:
                require(len(value)<d,"selector field extent")
                self.write(c,value+b"\0")
                result=c
        elif name==ALLOC:
            require((a,b)==(NPC,PERSON) and self.sequence==[["predicate_entry",self.item],["predicate_return",1]],
                    "allocation without accepted predicate")
            self.sequence.append(["allocation_stub",self.allocate])
            result=self.allocate
        elif name==DELETE:
            require(a==PERSON and self.string(b)==self.operand
                    and self.sequence[-1]==["allocation_stub",1],"deletion before allocation")
            self.sequence.append(["deletion_stub",self.delete])
            matching=[k for k,h in self.slots.items() if self.items[h][0]==self.item]
            require(matching,"unexpected missing ticket at deletion")
            if self.remove:
                require(self.delete==1,"failed deletion mutated fixture")
                slot=min(matching)
                self.removed.append(slot)
                del self.slots[slot]
            result=self.delete
        elif name=="__CHAR_getWorkInt":
            require(c==NPC and d<1024 and not self.work_fields,"unreviewed selector object read")
            self.work_fields.append(d)
            result=0
        elif name in ("__CHAR_getChar","_CHAR_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(index in (NPC,PERSON) and key<1024,"unreviewed selector diagnostic actor")
            result=TEXT
        elif name in ("___getreent","_fprintf","_fwrite"):
            return Probe.visit(self,cpu,pc,size,user)
        elif name=="_sprintf":
            # Busy message has no dynamic gameplay operand; retain no text.
            fmt=self.string(b)
            require(self.sequence[-1]==["allocation_stub",0] and 0<len(fmt)<1024 and b"%" not in fmt,
                    "unreviewed busy diagnostic")
            self.write(a,b"isolated\0")
            result=8
        elif name==SEND:
            require(a==1 and self.string(f) and len(self.string(f))<4096,"unexpected selector window")
            self.window=[a,b,c,d,e]
            self.sequence.append(["before_window_send",d])
            self.boundary="before_window_send"
            cpu.emu_stop()
            return
        else:
            raise native._Boundary(self.last)
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def measure_selector(self,arg,item,bag,allocate,delete,remove):
        from unicorn import UcError
        require(item in (2752,2753) and field(arg,b"EntryItem")==f"{item}*1".encode()
                and field(arg,b"EntryStone") is None,"unreviewed selector source")
        self.reset(arg,{i:(v,0) for i,v in bag.items()})
        self.item,self.operand=item,f"{item}*1".encode()
        self.allocate,self.delete,self.remove=allocate,delete,remove
        self.entered=False
        self.window_entered=False
        self.selector_abi=None
        self.selector_lanes=None
        self.selector_entries=[]
        self.distance_calls=0
        self.connection_actor_matches=None
        self.sequence,self.fields,self.work_fields,self.frames=[],[],[],[]
        self.slot_reads,self.item_reads=[],[]
        self.window,self.last=None,SELECT
        self.results={ENTRY:[]}
        self.write(TEXT,b"isolated\0")
        try:
            self.invoke(WINDOW,NPC,PERSON,START_SEQ,4,TEXT)
            status=self.boundary
        except native._Boundary as exc:
            status="unmeasured_external_boundary:"+str(exc)
        except UcError:
            status="unmeasured_cpu_boundary:"+self.last
        except (ValueError,UnicodeError):
            status="unmeasured_contract_boundary:"+self.last
        after={k:self.items[h][0] for k,h in self.slots.items()}
        require(not self.added and not self.requested and not self.work
                and after=={k:v for k,v in bag.items() if k not in self.removed},
                "unexpected synthetic selector state")
        return dict(status=status,sequence=self.sequence,fields=self.fields,
                    selector_entries=self.selector_entries,selector_abi=self.selector_abi,
                    window_entered=self.window_entered,distance_calls=self.distance_calls,
                    connection_actor_matches=self.connection_actor_matches,
                    predicate_returns=self.results[ENTRY],slot_reads=self.slot_reads,item_reads=self.item_reads,
                    work_fields=self.work_fields,frames=self.frames,window=self.window,
                    removed=self.removed,after=sorted(after.items()))


def summary(rows):
    require(len(rows)==len(PATHS)*8,"incomplete original selector controls")
    by={}
    for path in PATHS:
        subset=[r for r in rows if r["path"]==path]
        require(len(subset)==8,"incomplete per-source selector")
        m={r["case"]:r for r in subset}
        require(len(m)==8,"ambiguous selector control")
        by[path]=m
    def events(r):
        return [v[0] for v in r["sequence"]]
    pred_only=("missing","wrong")
    pred_refused=all(m[k]["status"]=="before_window_send" and m[k]["predicate_returns"]==[0]
                     and events(m[k])==["predicate_entry","predicate_return","before_window_send"]
                     and m[k]["removed"]==[] for m in by.values() for k in pred_only)
    alloc_refused=all(m["allocation_refused"]["status"]=="before_window_send"
                      and events(m["allocation_refused"])==["predicate_entry","predicate_return","allocation_stub","before_window_send"]
                      and not m["allocation_refused"]["removed"] for m in by.values())
    delete_refused=all(m["deletion_return_zero"]["status"]=="return"
                       and events(m["deletion_return_zero"])==["predicate_entry","predicate_return","allocation_stub","deletion_stub"]
                       and not m["deletion_return_zero"]["removed"] for m in by.values())
    good=("normal","equipped_only","mixed")
    next_sequence=["predicate_entry","predicate_return","allocation_stub","deletion_stub","before_question_branch"]
    positive=all(m[k]["status"]=="before_question_branch" and events(m[k])==next_sequence
                 and m[k]["predicate_returns"]==[1] and m[k]["removed"]==[min(s for s,v in m[k]["bag"] if v==m[k]["item"])]
                 for m in by.values() for k in good)
    false_success=all(m["deletion_false_success"]["status"]=="before_question_branch"
                      and events(m["deletion_false_success"])==next_sequence
                      and m["deletion_false_success"]["removed"]==[] for m in by.values())
    return dict(cases=len(rows),predicate_refusal_stops_allocation=pred_refused,
                allocation_refusal_stops_deletion=alloc_refused,zero_deletion_stops_question_branch=delete_refused,
                positive_reaches_question_branch=positive,false_success_reaches_question_branch=false_success,
                full_sequence_verified=all((pred_refused,alloc_refused,delete_refused,positive,false_success)),
                actual_session_allocated=False,actual_ticket_consumed=False,actual_question_run=False,
                actual_network_send=False,actual_warp=False,actual_battle=False)


def private_check(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["entry_all_returned"] and receipt["summary"]["threshold_all_returned"]
            and receipt["source_configs"]==22,"unqualified entry predecessor")
    cfg,pins=prerequisite.sources(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    compiled.compiled_quiz(raw)
    probe=_Selector(raw,symbols(raw))
    rows=[]
    for path in PATHS:
        checked(root,"data/npc/"+path,pins[path])
        arg=merge_file(root/"data/npc"/path)
        item=cfg[path]["item"]
        for name,bag,allocate,delete,remove in cases(item):
            q=probe.measure_selector(arg,item,bag,allocate,delete,remove)
            require(q==probe.measure_selector(arg,item,bag,allocate,delete,remove),"nondeterministic selector")
            rows.append(dict(path=path,source_sha256=cfg[path]["source_sha256"],case=name,item=item,
                             bag=sorted(bag.items()),injected_allocation=allocate,injected_delete_return=delete,
                             synthetic_removal=remove,**q))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,selector_instruction_sha256=HASH,
                rows=rows,summary=summary(rows),synthetic_inventory=True,
                synthetic_allocator=True,synthetic_delete_service=True,synthetic_field_reader=True,
                original_window_callback_attempted=True,
                original_window_to_selector_verified=all(r["window_entered"] and r["distance_calls"]==1
                    and r["selector_abi"]=="original_caller_observed" for r in rows),
                production_handler_enabled=False,save_modified=False)
