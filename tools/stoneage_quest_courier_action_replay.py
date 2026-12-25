"""Replay original reward dispatcher with a synthetic actor and recorded effects.

Direct call, not the original NPC window callback. Condition result is an
explicit fixture (previously replayed separately); no live actor, item, wallet,
EXP or save mutation. Unknown primitive/effect stops rather than guessing.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_quest_courier_conditions import contract,parse_sections,prove_stage
from tools.stoneage_map_world_original_117_fee_probe import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_quest_courier_action_frontier import PINS

NPC,PERSON=17,29
SCRATCH=0x20000000
SIZE=0x20000
STACK=SCRATCH+0x18000
SCRIPT=SCRATCH+0x1000
SENTINEL=SCRATCH+0x1f000
DISPATCH="_Action_RunDoEventAction"

def require(ok,reason):
    if not ok:raise ValueError(reason)

def source_cases(npc):
    root=Path(npc).resolve();out=[]
    for index,(ref,script) in enumerate(contract().items(),1):
        p=(root/ref).resolve();require(p.is_relative_to(root),"private script escape")
        raw=p.read_bytes();require(sha256(raw).hexdigest()==script["sha256"],"source identity")
        rows=parse_sections(raw)
        for stage in script["stages"]:
            n=stage["talkevent"];fields=rows[n]["fields"];prove_stage(fields,stage)
            out.append((f"S{index}:E{n}",fields))
    require(len(out)==12,"source stage extent")
    return out

def replay(raw,functions,cases,*,record_additem=False):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_EXEC,UC_PROT_WRITE
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,pieces=sections(raw);cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    size=max(rva+length for _,rva,length,_,_ in pieces)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,length,offset,_ in pieces:
        if length:cpu.mem_write(base+rva,raw[offset:offset+length])
    cpu.mem_map(SCRATCH,SIZE,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    saved=cpu.context_save();state={}
    names={f["va"]:f["symbol"] for f in functions}
    found=[f for f in functions if f["symbol"]==DISPATCH]
    require(len(found)==1,"dispatcher identity")
    fn=found[0];require(sha256(json.dumps(fn["instructions"],separators=(",",":")).encode()).hexdigest()==PINS[DISPATCH],"dispatcher fingerprint")
    allowed={pc for pc,_ in fn["instructions"]}
    def string(p):
        require(base<=p<base+size or SCRATCH<=p<SCRATCH+SIZE,"string address")
        end=base+size if p<SCRATCH else SCRATCH+SIZE
        data=bytes(cpu.mem_read(p,min(end-p,4096)));require(b"\0" in data,"string bound")
        return data.partition(b"\0")[0]
    def copy(p,value,capacity):
        require(SCRATCH<=p<SCRATCH+SIZE and len(value)<capacity and p+len(value)<SCRATCH+SIZE,"buffer bound")
        cpu.mem_write(p,value+b"\0")
    def stop(reason):
        state["boundary"]=reason;cpu.emu_stop()
    def visit(uc,pc,_size,_user):
        if pc==SENTINEL:
            state["return"]=uc.reg_read(UC_X86_REG_EAX);stop("DISPATCH_RETURN");return
        if pc in allowed:return
        sp=uc.reg_read(UC_X86_REG_ESP)
        ret,a,b,c,d,e,f,g=struct.unpack("<8I",uc.mem_read(sp,32))
        require(ret in allowed,"unexpected dispatcher caller")
        name=names.get(pc,"UNKNOWN")
        if name=="_NPC_Util_GetStrFromStrWithDelim":
            key=string(b).decode("ascii","strict");require(a==SCRIPT,"unexpected action field source")
            state["queries"].append(key)
            require(len(state["queries"])<=64,"field query bound")
            value=state["fields"].get(key.lower())
            if value is None:result=0
            else:copy(c,value,d);result=c
        elif name=="_NPC_ActionPassCheck":
            require(a==NPC and b==PERSON and string(c)==state["fields"]["free"],"condition argument drift")
            state["condition_calls"]+=1;result=state["passes"]
        elif name=="_atoi":
            value=string(a)
            if re.fullmatch(rb"[+-]?[0-9]+",value) is None:stop("UNSUPPORTED_ATOI");return
            result=int(value)
        elif name in ("_strstr","_strchr"):
            offset=string(a).find(string(b) if name=="_strstr" else bytes([b]))
            result=0 if offset<0 else a+offset
        elif name=="_strcmp":
            left,right=string(a),string(b);result=int(left>right)-int(left<right)
        elif name=="_CHAR_getInt":
            if a!=PERSON:stop("UNKNOWN_ACTOR:"+str(a));return
            state["reads"].append(b)
            if b not in state["actor"]:
                stop("UNKNOWN_ACTOR_FIELD:"+str(b));return
            result=state["actor"][b]
        elif name=="_CHAR_getMaxHaveGold":
            state["wallet_cap_calls"].append(a)
            if a!=PERSON:stop("UNKNOWN_WALLET_CAP_ACTOR:"+str(a));return
            result=1000000
        elif name=="__CHAR_setInt":
            # Record requested field/value only, do not execute original setter.
            if c!=PERSON:stop("UNKNOWN_WRITE_ACTOR:"+str(c));return
            state["effects"].append(dict(kind="SET_INT_REQUEST",field=d,value=e))
            state["actor"][d]=e;result=1
        elif name=="_CHAR_send_P_StatusString":
            if a!=PERSON:stop("UNKNOWN_STATUS_ACTOR:"+str(a));return
            state["status_requests"].append([a,b]);result=1
        elif name=="_ActionNpc_WarpPoint":
            # Explicitly suppress the warp helper only for these source
            # sections: no WARP, WARPPOINT or NPC_POINT exists.
            if any(k in state["fields"] for k in ("warp","warppoint","npc_point")):
                stop("UNSUPPORTED_WARP_FIELD");return
            state["suppressed_helpers"].append(name);result=0
        elif name=="_NPC_ActionDelItem":
            require(a==PERSON,"item deletion actor")
            operand=string(b).decode("ascii","strict")
            require(operand==state["fields"].get("delitem",b"").decode("ascii"),"unexpected item operand")
            state["effects"].append(dict(kind="DEL_ITEM_REQUEST",operand=operand))
            result=state["deletion_result"]
        elif name=="_NPC_ActionAddItem" and record_additem:
            require(a==PERSON,"item grant actor")
            operand=string(b).decode("ascii","strict")
            require(operand==state["fields"].get("additem",b"").decode("ascii"),"unexpected grant operand")
            state["effects"].append(dict(kind="ADD_ITEM_REQUEST",operand=operand))
            result=state["deletion_result"]
        elif name in ("_NPC_ActionDelPet","_NPC_ActionNewDelPet","_NPC_ActionAddPet","_NPC_ActionAddItem"):
            stop("UNEXPECTED_ACTION:"+name);return
        else:
            stop("UNSUPPORTED_CALL:"+name);return
        uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
        uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret)
    cpu.hook_add(UC_HOOK_CODE,visit)
    out=[]
    for label,fields,passes,deletion,actor in cases:
        cpu.context_restore(saved);cpu.mem_write(SCRATCH,bytes(SIZE))
        normalized={k.lower():v.encode("ascii") for k,v in fields.items()}
        copy(SCRIPT,b"|".join(k.encode()+b":"+v for k,v in normalized.items())+b"|",4096)
        cpu.mem_write(STACK,struct.pack("<4I",SENTINEL,NPC,PERSON,SCRIPT))
        cpu.reg_write(UC_X86_REG_ESP,STACK)
        state.clear();state.update(fields=normalized,passes=passes,deletion_result=deletion,actor=dict(actor),
                                  queries=[],effects=[],reads=[],wallet_cap_calls=[],condition_calls=0,status_requests=[],suppressed_helpers=[])
        cpu.emu_start(fn["va"],0,count=100000)
        require("boundary" in state,"dispatcher did not terminate")
        out.append(dict(label=label,boundary=state["boundary"],return_value=state.get("return"),
            condition_calls=state["condition_calls"],queries=state["queries"],effects=state["effects"],
            actor_reads=state["reads"],wallet_cap_calls=state["wallet_cap_calls"],status_requests=state["status_requests"],suppressed_helpers=state["suppressed_helpers"]))
    return out

def audit(exe,npc):
    raw=Path(exe).read_bytes();require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"PE identity")
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    cases=source_cases(npc)
    # Test refusal first, then allow. Discover only read fields actually
    # reached; do not guess field identities or silently execute setters.
    refused=replay(raw,functions,[(n+":REJECT",f,0,0,{9:100}) for n,f in cases])
    discovered={9};rounds=[];result=[]
    for _ in range(5):
        require(len(discovered)<=4,"actor read frontier exceeded")
        fixtures=[(n+":ALLOW",f,1,1,{k:100 for k in discovered}) for n,f in cases]
        result=replay(raw,functions,fixtures)
        new={int(x["boundary"].split(":")[1]) for x in result if x["boundary"].startswith("UNKNOWN_ACTOR_FIELD:")}
        rounds.append(dict(fields=sorted(discovered),counts=dict(Counter(x["boundary"] for x in result))))
        if not new-discovered:break
        discovered|=new
        if len(discovered)>4:break
    fail=replay(raw,functions,[(n+":DELETE_FAIL",f,1,0,{k:100 for k in discovered}) for n,f in cases if "DelItem" in f])
    return dict(schema="stoneage.quest.courier.action-replay.r3",source_stages=len(cases),refused=refused,
                discovery_rounds=rounds,observed_actor_fields=sorted(discovered),allowed=result,failed_deletion=fail,
                original_dispatcher_replayed=True,predicate_stubbed=True,actual_callback_executed=False,
                actual_item_deleted=False,actual_gold_added=False,actual_exp_added=False,save_modified=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True);p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.exe,a.npc_dir),sort_keys=True))
