"""Isolated original quiz session allocator, no real actor or session.

Original PlayerCheck receives the accepted NPC/person roles. An explicit
cleanup stub keeps a controlled roster of eight synthetic session slots.
calloc, copy and work-field services only touch scratch. Preserve full
record readback; no gameplay state, question, ticket, network or warp.
"""
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_confirmation as confirmation
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import NPC,PERSON,RAM,SIZE,STACK,END,Probe,EXE_EXPECTED_SHA,digest,symbols

ALLOC=confirmation.ALLOC
CLEANUP="_NPC_RealyCheack"
HANDLE=RAM+0x4000
TEXT=RAM+0x1000
RECORD=420
SLOTS=8
HISTORY=100


def cases():
    return [(f"first_free_{n}",tuple(range(n)),False) for n in range(SLOTS)]+[
        ("full",tuple(range(SLOTS)),False),("calloc_failure_first",(),True),
        ("calloc_failure_last",tuple(range(SLOTS-1)),True)]


def initial_words():
    # Hypothesis from fixed descendant. Exact original record readback
    # must verify these words, including all 100 history entries.
    return (PERSON,0,0,0,*([-1]*HISTORY),HANDLE)


class _Allocator(native._Parser):
    def __init__(self,raw,functions):
        by={f["symbol"]:f for f in functions}
        require(ALLOC in by,"original allocator unavailable")
        original=by[ALLOC]
        self.native_functions=frozenset((ALLOC,))
        self.fingerprint=digest(original["instructions"])
        require(self.fingerprint=="3e6d3a6d698aa5f383cbebb2101289c13a404ef79d5ee2f45c988fde0bd8c6fd",
                "different original session allocator")
        ins=original["instructions"]
        self.callers={}
        for i,(_,op) in enumerate(ins[:-1]):
            match=re.search(r"<([^>]+)>$",op)
            if match and op.startswith("call"):
                self.callers.setdefault(match[1],set()).add(ins[i+1][0])
        self.frame_sizes={}
        for i,(_,op) in enumerate(ins[:-1]):
            if i and op.startswith("call") and op.endswith("<___chkstk>"):
                m=re.fullmatch(r"mov\s+eax,\s*0x([0-9a-fA-F]+)",ins[i-1][1])
                if m:
                    self.frame_sizes[ins[i+1][0]]=int(m[1],16)
        Probe.__init__(self,raw,functions)
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._scratch_only)

    def _scratch_only(self,cpu,access,address,count,value,user):
        require(RAM<=address and address+count<=RAM+SIZE,"allocator wrote outside scratch")

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if name:
            self.last=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        sp=cpu.reg_read(self.sp)
        if name==ALLOC:
            ret,a,b=struct.unpack("<3I",cpu.mem_read(sp,12))
            require(ret==END and sp==STACK and (a,b)==(NPC,PERSON) and not self.entered,
                    "different original allocator entry")
            self.entered=True
        if pc in self.allowed:
            return Probe.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(sp,28))
        require(ret in self.callers.get(name,()),"unqualified allocator helper")
        if name==CLEANUP:
            require((a,b)==(NPC,PERSON) and not self.cleanup_calls and not self.scans,
                    "unexpected original cleanup call")
            self.cleanup_calls+=1
            result=0
        elif name=="__CHAR_getWorkInt":
            require(c==NPC and 0<=d<1024 and self.cleanup_calls==1
                    and not self.allocations,"unexpected original session scan")
            if self.base_field is None:
                self.base_field=d
            slot=d-self.base_field
            require(slot==len(self.scans) and 0<=slot<SLOTS,"nonsequential session scan")
            self.scans.append(slot)
            result=(RAM+0x8000+slot*RECORD) if slot in self.occupied else 0xffffffff
        elif name=="_calloc":
            require(self.scans and self.scans[-1] not in self.occupied
                    and not self.allocations and (a,b)==(1,RECORD),
                    "different original allocator extent or slot")
            self.allocations.append([a,b])
            if self.fail:
                result=0
            else:
                self.write(HANDLE,bytes(RECORD))
                result=HANDLE
        elif name=="_memcpy":
            require(not self.fail and self.allocations==[[1,RECORD]] and a==HANDLE
                    and c==RECORD and RAM+0x10000<=b<=STACK-RECORD
                    and not self.copy_requests,"unqualified initial session copy")
            self.copy_requests+=1
            self.write(a,bytes(cpu.mem_read(b,c)))
            result=a
        elif name=="__CHAR_setWorkInt":
            require(not self.fail and self.allocations==[[1,RECORD]] and self.scans
                    and self.scans[-1] not in self.occupied and c in (NPC,PERSON)
                    and 0<=d<1024,"unexpected original session write")
            if c==NPC:
                require(d==self.base_field+self.scans[-1] and e==HANDLE
                        and not any(r[0]=="npc" for r in self.work_writes),
                        "different NPC session association")
                self.work_writes.append(["npc",d,"scratch_session"])
            else:
                require(e in (0,self.scans[-1]) and len(self.work_writes)<5
                        and not any(r[0]=="npc" for r in self.work_writes),
                        "unexpected player session association")
                self.work_writes.append(["person",d,e])
            result=1
        elif name=="___chkstk":
            length=cpu.reg_read(self.ax)
            require(0<length<65536 and sp-length>HANDLE+RECORD,
                    "unexpected allocator frame")
            cpu.reg_write(self.ax,0)
            cpu.reg_write(self.sp,sp-length+4)
            cpu.reg_write(self.ip,ret)
            self.hooks[name]+=1
            return
        elif name=="_memset":
            require(c==RECORD and a==HANDLE and b==0 and not self.fail,
                    "unexpected allocator memset")
            self.write(a,bytes(c))
            result=a
        elif name in ("__CHAR_getChar","_CHAR_getChar"):
            actor,key=(c,d) if name.startswith("__") else (a,b)
            require(self.fail and actor==NPC and 0<=key<1024,"unexpected allocation diagnostic")
            result=TEXT
        elif name in ("___getreent","_fprintf","_fwrite"):
            require(self.fail,"unexpected diagnostic in allocator success")
            return Probe.visit(self,cpu,pc,size,user)
        else:
            raise native._Boundary(self.last)
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def sample(self,occupied,fail):
        from unicorn import UcError
        require(type(occupied) is tuple and occupied==tuple(range(len(occupied)))
                and len(occupied)<=SLOTS and type(fail) is bool,"unqualified roster fixture")
        self.reset(b"",{})
        self.occupied,self.fail=occupied,fail
        self.entered=False
        self.cleanup_calls,self.copy_requests=0,0
        self.scans,self.allocations,self.work_writes=[],[],[]
        self.base_field=None
        self.last=ALLOC
        self.write(TEXT,b"isolated\0")
        self.write(HANDLE,b"\xa5"*RECORD)
        value=None
        try:
            self.invoke(ALLOC,NPC,PERSON)
            status=self.boundary
            value=self.cpu.reg_read(self.ax)
        except (ValueError,UnicodeError,UcError,native._Boundary):
            status="unmeasured:"+self.last
        data=bytes(self.cpu.mem_read(HANDLE,RECORD))
        expected=struct.pack("<4i100iI",*initial_words())
        return dict(status=status,result=value,entered=self.entered,
                    cleanup_stub_calls=self.cleanup_calls,scanned_slots=self.scans,
                    npc_base_field=self.base_field,allocations=self.allocations,
                    work_writes=self.work_writes,copy_requests=self.copy_requests,
                    exact_initial_record=data==expected,unchanged_unallocated=data==b"\xa5"*RECORD,
                    record_size=RECORD)


def qualify(rows):
    expected=cases()
    require(len(rows)==len(expected)==11 and [r["case"] for r in rows]==[c[0] for c in expected],
            "different original allocator controls")
    accepted=[]
    fields=dict(npc_base=83,slot=87,history=88,third=89)
    matched_fields=[]
    for r,(_,occupied,fail) in zip(rows,expected,strict=True):
        success=len(occupied)<SLOTS and not fail
        scan=list(range(min(len(occupied)+1,SLOTS)))
        base=r["npc_base_field"]
        common=(r["status"]=="return" and r["entered"] and r["cleanup_stub_calls"]==1
                and r["scanned_slots"]==scan and r["result"]==int(success)
                and r["occupied"]==list(occupied) and r["injected_allocation_failure"] is fail
                and r["record_size"]==RECORD)
        writes=[]
        if success:
            slot=len(occupied)
            writes=[["person",fields[k],0] for k in ("history","slot","third")]
            writes.extend([["person",fields["slot"],slot],["npc",fields["npc_base"]+slot,"scratch_session"]])
        matched_fields.append(base==fields["npc_base"] and r["work_writes"]==writes)
        common=common and matched_fields[-1]
        if success:
            accepted.append(common and r["allocations"]==[[1,RECORD]]
                            and r["exact_initial_record"] and r["copy_requests"]==1)
        else:
            accepted.append(common and not r["work_writes"] and not r["copy_requests"]
                            and r["unchanged_unallocated"]
                            and r["allocations"]==([[1,RECORD]] if fail else []))
    stable=all(matched_fields)
    return dict(cases=len(rows),exact_controls=sum(accepted),all_original_allocator_verified=all(accepted) and stable,
                first_free_slots=sum(accepted[:SLOTS]),session_capacity=SLOTS,stable_field_roles=stable,
                session_fields=fields if stable else None,
                actual_cleanup_executed=False,actual_allocation=False,actual_session=False,
                actual_ticket_consumed=False,actual_question_generated=False,actual_warp=False)


def private_check(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["full_sequence_verified"] and receipt["original_window_to_selector_verified"]
            and receipt["summary"]["cases"]==32,"unqualified original confirmation evidence")
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    probe=_Allocator(raw,symbols(raw))
    rows=[]
    for label,occupied,fail in cases():
        actual=probe.sample(occupied,fail)
        require(actual==probe.sample(occupied,fail),"nondeterministic original allocator")
        rows.append(dict(case=label,occupied=list(occupied),injected_allocation_failure=fail,**actual))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,allocator_instruction_sha256=probe.fingerprint,
                rows=rows,summary=qualify(rows),synthetic_cleanup=True,synthetic_calloc=True,
                synthetic_work_fields=True,production_handler_enabled=False,save_modified=False)
