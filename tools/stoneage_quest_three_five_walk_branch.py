"""Bounded original CHAR_walk control-flow screen near the unique XYD send.

This is not a movement emulator. Authenticate the PC body, keep only derived
call offsets, argument immediates, local branch outcomes and hashes. Do not
publish instructions, claim the outer encounter gates, or execute a callback.
"""
from pathlib import Path
import re
from collections import deque

from tools import stoneage_quest_request_crossing as crossing
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,digest,symbols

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


def private_check(root):
    root=Path(root).resolve()
    crossing.private_check(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    original,=[f for f in symbols(raw) if f["symbol"]==WALK]
    return dict(carrier_sha256=EXE_EXPECTED_SHA,**screen(original["instructions"],original["va"]))
