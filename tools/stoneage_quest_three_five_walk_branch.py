"""Bounded original CHAR_walk control-flow screen near the unique XYD send.

This is not a movement emulator. Authenticate the PC body, keep only derived
call offsets, argument immediates, local branch outcomes and hashes. Do not
publish instructions, claim the outer encounter gates, or execute a callback.
"""
from pathlib import Path
import re
from collections import deque
import struct

from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,RAM,SIZE,STACK,END,Probe,digest,symbols

WALK = "_CHAR_walk"
WALK_HASH = "e380364bf130528355d767b216a54d28081371c8b916bac8dc19b7cbfb0f9082"
SEND = "_lssproto_XYD_send"
SET = "__CHAR_setInt"
GET = "_CHAR_getInt"
WORK = "__CHAR_getWorkInt"
FIELDS = {GET:1, WORK:3, SET:3}
BRANCHES = frozenset(("je","jne","jz","jnz","ja","jae","jb","jbe","jg","jge",
                      "jl","jle","js","jns","jo","jno","jp","jnp"))
TARGET = re.compile(r"\s(?:0x)?([0-9a-fA-F]+)\s+<([^>]+)>$")
INTEGER = re.compile(r"(?:0x[0-9a-fA-F]+|[0-9]+)$")
STORE = re.compile(r"mov\s+(?:DWORD PTR )?\[esp(?:\+0x([0-9a-fA-F]+))?\],\s*(.+)$")


def mnemonic(op):
    return op.split(None,1)[0] if op else ""


def target(op):
    hit = TARGET.search(op)
    return (int(hit[1],16),hit[2]) if hit else (None,None)


def immediate(value):
    value=value.strip()
    return int(value,16 if value.startswith("0x") else 10) if INTEGER.fullmatch(value) else None


def argument_before(ins,index,argument):
    # Only local caller preparation; no inference across calls/branches,
    # stack adjustment, mixed push/store setup or dataflow through registers.
    prefix=[]
    for _,op in reversed(ins[max(0,index-20):index]):
        m=mnemonic(op)
        if m.startswith(("j","call","ret")) or (m in ("add","sub","and","lea","mov") and
                re.match(r"\S+\s+esp(?:,|\s)",op)):
            break
        prefix.append(op)
    pushes=[op.split(None,1)[1] for op in prefix if mnemonic(op)=="push"]
    stores=[STORE.fullmatch(op) for op in prefix if STORE.fullmatch(op)]
    if pushes and not stores and argument < len(pushes):
        return immediate(pushes[argument])
    if stores and not pushes:
        for m in stores:
            if int(m[1] or "0",16)==argument*4:
                return immediate(m[2])
    return None


def local_graph(ins):
    addresses={pc for pc,_ in ins}
    require(len(addresses)==len(ins),"duplicate walk instruction")
    result={}
    for i,(pc,op) in enumerate(ins):
        m=mnemonic(op)
        following=ins[i+1][0] if i+1<len(ins) else None
        dest,_=target(op)
        if m.startswith("ret") or m in ("ud2","int3"):
            successors=[]
        elif m=="jmp":
            successors=[dest]
        elif m in BRANCHES:
            successors=[following,dest]
        elif m.startswith("j") or m.startswith("loop"):
            # Do not silently assign semantics to unhandled control transfers.
            successors=[]
        else:
            successors=[following]
        result[pc]=tuple(dict.fromkeys(p for p in successors if p in addresses))
    return result


def reachable(graph,start,goal,stop):
    if start is None:
        return False
    q,seen=deque([start]),set()
    while q:
        p=q.popleft()
        if p==goal:
            return True
        if p==stop or p in seen:
            continue
        seen.add(p)
        q.extend(graph.get(p,()))
    return False


def predicate_after(ins,index,graph,goal,base):
    # Bounded observation of an immediate comparison on EAX (the C return
    # register) followed by a conditional branch, not an arbitrary symbolic
    # proof. Stop at other calls, EAX/flag changes and control transfers.
    compare=None
    for j in range(index+1,min(index+8,len(ins))):
        pc,op=ins[j]
        m=mnemonic(op)
        if m=="cmp":
            hit=re.fullmatch(r"cmp\s+eax,\s*(.+)",op)
            if hit and immediate(hit[1]) is not None:
                compare=immediate(hit[1])
            else:
                return None
        elif m in BRANCHES and compare is not None:
            dest,_=target(op)
            following=ins[j+1][0] if j+1<len(ins) else None
            if dest is None:
                return None
            return dict(branch_offset=pc-base,condition=m,compared_return=compare,
                        target_offset=dest-base,
                        target_reaches_local_write=reachable(graph,dest,goal,pc),
                        fallthrough_reaches_local_write=reachable(graph,following,goal,pc))
        elif m in ("nop",):
            continue
        elif compare is None and (m in ("add","lea") and
                re.match(r"\S+\s+esp,",op)):
            continue
        else:
            return None
    return None


def screen(ins,base,*,expected_hash=WALK_HASH):
    require(digest(ins)==expected_hash and len(ins)>0 and ins[0][0]==base,
            "different original walk body")
    calls=[(i,pc,target(op)[1]) for i,(pc,op) in enumerate(ins)
           if mnemonic(op)=="call" and target(op)[1] is not None]
    sends=[r for r in calls if r[2]==SEND]
    require(len(sends)==1,"ambiguous original coordinate notification")
    send_i,send_pc,_=sends[0]
    preceding=[r for r in calls if r[0]<send_i]
    sets=[r for r in preceding if r[2]==SET][-2:]
    require(len(sets)==2,"missing coordinate write candidates")
    first_i,first_pc,_=sets[0]
    require(send_i-first_i<=140,"write candidates not local")
    # Limit the graph to the last 150 instructions before the first write
    # through the send. Escaping paths are not taken as proof of a return.
    low=max(0,first_i-150)
    local=ins[low:send_i+1]
    graph=local_graph(local)
    relevant=[r for r in calls if low<=r[0]<=send_i]
    rows=[]
    for i,pc,name in relevant:
        row=dict(offset=pc-base,target=name)
        if name in FIELDS:
            row["immediate_field_argument"]=argument_before(ins,i,FIELDS[name])
        if i<first_i and name in (GET,WORK):
            row["local_return_predicate"]=predicate_after(ins,i,graph,first_pc,base)
        rows.append(row)
    fields=[argument_before(ins,i,FIELDS[SET]) for i,_,_ in sets]
    reads=[r for r in rows if r["target"] in (GET,WORK) and r.get("local_return_predicate")]
    local_writes_linked=(reachable(graph,sets[0][1],sets[1][1],send_pc)
                         and reachable(graph,sets[1][1],send_pc,-1))
    return dict(walk_instruction_sha256=expected_hash,walk_instructions=len(ins),
                local_window_sha256=digest(local),local_instruction_count=len(local),
                notification_offset=send_pc-base,calls=rows,
                last_two_write_fields=fields,local_writes_reach_notification=local_writes_linked,
                direct_return_predicates=len(reads),
                coordinate_field_pair_identified=fields==[5,6] and local_writes_linked,
                complete_outer_encounter_gate_verified=False,
                native_walk_executed=False,actual_guard_clearance_verified=False)



TYPE_CALL, TYPE_BRANCH, EXIT, EVENT_BRANCH, SEND_OFFSET = 6873, 6881, 6883, 6983, 7171
REG_MARKERS = (11001,11002,11003,11004,11005)
FRAME, SP = RAM+0x20000, RAM+0x1f000
FRAME_BYTES=0x3000
MEM_MARKER=20000


class _LocalWalk(Probe):
    """Execute the authenticated local gate only, with synthetic frame lanes.

    EAX is the supplied earlier character-type return. The original function
    prologue and all outer gates are not executed. The frame lanes are distinct
    synthetic values, not a real character or claimed original frame layout.
    All writes are confined to scratch; all external calls except a numeric
    work read/character read-write/connection stub stop.
    """
    native_functions=frozenset((WALK,))

    def __init__(self,raw,funcs):
        from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE
        from unicorn.x86_const import (UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,
            UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP)
        original,=[f for f in funcs if f["symbol"]==WALK]
        ins=original["instructions"]
        observed=screen(ins,original["va"])
        require(observed["notification_offset"]==SEND_OFFSET and
                any(x["offset"]==TYPE_CALL and x.get("local_return_predicate",{}).get("branch_offset")==TYPE_BRANCH
                    for x in observed["calls"] if x.get("local_return_predicate")) and
                any(x.get("local_return_predicate",{}).get("branch_offset")==EVENT_BRANCH
                    for x in observed["calls"] if x.get("local_return_predicate")),
                "different authenticated local gate")
        self.origin=original["va"]
        k,=[i for i,(pc,_) in enumerate(ins) if pc-self.origin==TYPE_CALL]
        self.start=ins[k+1][0]
        self.stop=self.origin+EXIT
        self.local={pc for pc,_ in ins if self.start<=pc<=self.origin+SEND_OFFSET}
        self.return_sites={ins[i+1][0]:target(op)[1] for i,(pc,op) in enumerate(ins[:-1])
                           if pc in self.local and mnemonic(op)=="call"}
        self.regs=(UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI)
        self.bp=UC_X86_REG_EBP
        super().__init__(raw,funcs)
        self.cpu.hook_add(UC_HOOK_CODE,self._check_instruction)
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._check_write)

    def _check_instruction(self,cpu,pc,size,user):
        if pc==self.stop:
            self.boundary="local_rejection_exit"
            cpu.emu_stop()
            return
        require(pc in self.local,"walk escaped authenticated local instructions")

    def _check_write(self,cpu,access,address,size,value,user):
        require(RAM<=address and address+size<=RAM+SIZE,"local walk write outside scratch")

    def _lane(self,v):
        if v in REG_MARKERS:
            return ["reg",REG_MARKERS.index(v)]
        if MEM_MARKER<=v<MEM_MARKER+FRAME_BYTES//4:
            return ["frame",v-MEM_MARKER]
        # Do not publish arbitrary pointer values from the original program.
        if 0<=v<1024:
            return ["small",v]
        return ["unreviewed"]

    def visit(self,cpu,pc,size,user):
        if pc in self.local:
            if pc==self.stop:
                self.boundary="local_rejection_exit"
                cpu.emu_stop()
            return
        name=self.names.get(pc)
        self.last=name if name in (WORK,SET,GET,"_getfdFromCharaIndex",SEND) else "other"
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(cpu.reg_read(self.sp),24))
        require(self.return_sites.get(ret)==name and name in (WORK,SET,GET,"_getfdFromCharaIndex",SEND),
                "unreviewed local call")
        if name==WORK:
            self.work_reads.append([self._lane(c),d])
            require(d==76 and self._lane(c)[0] in ("reg","frame"),"different local event read")
            self.npc=c
            value=self.event
        elif name==SET:
            self.writes.append([self._lane(c),d,self._lane(e)])
            require(d in (5,6) and self._lane(c)[0] in ("reg","frame") and
                    self._lane(e)[0] in ("reg","frame"),"unreviewed local write operand")
            require(c!=self.npc,"coordinate write targets event actor")
            if self.player is None:
                self.player=c
            require(c==self.player and d not in self.fields,"changed coordinate write actor")
            self.fields[d]=e
            value=1
        elif name==GET:
            self.reads.append([self._lane(a),b])
            require(a==self.player and b in (5,6,7),"different post-write character read")
            value=self.fields.get(b,3)
        elif name=="_getfdFromCharaIndex":
            require(a==self.player,"different notification actor")
            value=1
        else:
            require(set(self.fields)=={5,6} and (a,b,c,d)==(1,self.fields[5],self.fields[6],3),
                    "different local coordinate notification")
            self.notification=[a,self._lane(b),self._lane(c),d]
            self.boundary="before_coordinate_notification"
            cpu.emu_stop()
            return
        cpu.reg_write(self.ax,value & 0xffffffff)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)

    def measure(self,kind,event):
        from unicorn import UcError
        require(kind in (19,20,21) and event in (2,5),"unreviewed gate input")
        self.reset(b"",{})
        cpu=self.cpu
        cpu.context_restore(self.saved)
        self.write(SP-4096,b"".join(struct.pack("<I",MEM_MARKER+n) for n in range(FRAME_BYTES//4)))
        for reg,val in zip(self.regs,REG_MARKERS,strict=True):
            cpu.reg_write(reg,val)
        cpu.reg_write(self.bp,FRAME)
        cpu.reg_write(self.sp,SP)
        cpu.reg_write(self.ax,kind)
        self.event=event
        self.player,self.npc=None,None
        self.fields={}
        self.work_reads,self.writes,self.reads=[],[],[]
        self.notification,self.last=None,"entry"
        try:
            cpu.emu_start(self.start,END,count=3000)
            require(self.boundary in ("local_rejection_exit","before_coordinate_notification"),
                    "incomplete local walk")
            status=self.boundary
        except UcError:
            status="unmeasured_cpu_boundary:"+self.last
        except (ValueError,UnicodeError):
            status="unmeasured_contract_boundary:"+self.last
        return dict(kind=kind,event=event,status=status,work_reads=self.work_reads,
                    character_writes=self.writes,character_reads=self.reads,
                    notification=self.notification)


def local_observation(raw,funcs):
    probe=_LocalWalk(raw,funcs)
    cases=((19,2),(20,2),(20,5),(21,2))
    rows=[probe.measure(*v) for v in cases]
    require(rows==[probe.measure(*v) for v in cases],"nondeterministic local gate")
    return dict(rows=rows,synthetic_frame_lanes=True,outer_prologue_executed=False,
                local_coordinate_notification_verified=rows[1]["status"]=="before_coordinate_notification",
                other_cases_rejected=all(r["status"]=="local_rejection_exit" and not r["character_writes"]
                                         for i,r in enumerate(rows) if i!=1),
                full_walk_executed=False,actual_clearance_verified=False,network_send=False)


def private_check(root):
    root=Path(root).resolve()
    crossing.private_check(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    original,=[f for f in funcs if f["symbol"]==WALK]
    return dict(carrier_sha256=EXE_EXPECTED_SHA,**screen(original["instructions"],original["va"]),
                local_execution=local_observation(raw,funcs))
