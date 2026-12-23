"""Replay the immediate original movement decisions after character flag reads.

Only execute bounded register/stack-cleanup instructions and the first
conditional branch. Inject the getter return value, not a synthetic native
movement outcome. Preserve the exact argument setup and both successors.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_original_flag_replay import EXE_BYTES,EXE_EXPECTED_SHA,ENTRY,sections,parse_disassembly,witness,window

WALK_ENTRY=4604320
TARGET=4605583
GETTER_CALLS=(4604416,4605294,4605583,4611911,4611969)

def digest(raw):return sha256(raw).hexdigest()

def branch_slice(seq,i):
    """Find the first direct conditional jump within a strict instruction allowlist."""
    allowed=[]
    for va,op in seq[i+1:i+13]:
        m=re.fullmatch(r"(j(?:e|ne|z|nz|s|ns|g|ge|l|le|a|ae|b|be|c|nc|o|no|p|np))\s+([0-9a-fA-F]+)(?:\s+<[^>]+>)?",op)
        if m:
            return dict(status="DIRECT_CONDITIONAL",instructions=allowed+[(va,op)],branch_va=va,target=int(m[2],16))
        # Do not execute any memory store, external call, pop, unknown branch,
        # or memory load. Stack adjustment and register-only tests are safe.
        if not re.fullmatch(r"(?:add|sub)\s+esp,0x[0-9a-fA-F]+|(?:test|cmp|or|and|mov|xor)\s+e(?:ax|bx|cx|dx|si|di),e(?:ax|bx|cx|dx|si|di)|(?:test|cmp|and)\s+e(?:ax|bx|cx|dx|si|di),(?:0x[0-9a-fA-F]+|[0-9]+)|nop",op):
            return dict(status="UNSUPPORTED_PREFIX",instructions=allowed,blocked=[va,op])
        allowed.append((va,op))
    return dict(status="NO_BOUNDED_CONDITIONAL",instructions=allowed)

def replay(raw,branch,fallthrough):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP,UC_X86_REG_EFLAGS
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32);cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE)
    allowed={a for a,_ in branch["instructions"]}
    require(fallthrough not in allowed and branch["target"] not in allowed,"bounded forward execution exits")
    state={}
    def hook(uc,pc,size,user):
        if pc in (fallthrough,branch["target"]):
            state["exit"]=pc;uc.emu_stop();return
        require(pc in allowed,"left bounded original decision slice")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    out=[]
    # Two distinct initial arithmetic flag patterns prevent stale EFLAGS
    # from masquerading as dependence on the injected getter return.
    for val in (0,1):
        exits=[]
        for flags in (0x2,0x8d7):
            cpu.context_restore(ctx);state.clear()
            cpu.reg_write(UC_X86_REG_EAX,val);cpu.reg_write(UC_X86_REG_ESP,scratch+0x8000)
            cpu.reg_write(UC_X86_REG_EFLAGS,flags)
            cpu.emu_start(branch["instructions"][0][0],base+size,count=32)
            require("exit" in state,"original conditional did not reach a recorded successor")
            exits.append(state["exit"])
        out.append(dict(getter_return=val,successors=exits))
    return out

def run(exe,report):
    prior=exact(Path(report).read_bytes(),183819,"bd89bc72d444b0d2ecf292ee59c5b578f3028f45bffd5fdf4c4a167a177dfdb2")
    require(prior["walk_entry"]==WALK_ENTRY and prior["walk_instructions"]==1851 and len(prior["walk_direct_calls"])==209 and prior["direct_callee_count"]==54,"exact accepted walk")
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    walk,=(f for f in funcs if f["symbol"]=="_CHAR_walk");seq=walk["instructions"]
    prev,=(f for f in prior["selected_functions"] if f["symbol"]=="_CHAR_walk")
    require(witness(walk)["trace_sha256"]==prev["trace_sha256"],"unchanged original walk")
    sites=[i for i,(va,op) in enumerate(seq) if re.fullmatch(r"call\s+42e190\s+<__CHAR_getFlg>",op)]
    require(tuple(seq[i][0] for i in sites)==GETTER_CALLS,"exact five original getter calls")
    rows=[]
    for i in sites:
        va=seq[i][0];branch=branch_slice(seq,i)
        row=dict(call_va=va,argument_window=seq[max(0,i-24):i+1],successor_window=window(seq,i,0,25),branch=branch)
        if branch["status"]=="DIRECT_CONDITIONAL":
            j=next(k for k,(a,_) in enumerate(seq) if a==branch["branch_va"])
            fallthrough=seq[j+1][0];row["fallthrough"]=fallthrough
            if branch["target"] not in {a for a,_ in seq} or branch["target"] in {a for a,_ in branch["instructions"]}:
                row["replay_status"]="UNSUPPORTED_BRANCH_TARGET"
            else:
                row["result"]=replay(raw,branch,fallthrough)
                z,o=row["result"]
                row["replay_status"]="DISTINCT_GETTER_DEPENDENT_SUCCESSORS" if len(set(z["successors"]))==len(set(o["successors"]))==1 and z["successors"]!=o["successors"] else "NOT_PROVEN_GETTER_DEPENDENT"
        else:row["replay_status"]=branch["status"]
        rows.append(row)
    focus,=(r for r in rows if r["call_va"]==TARGET)
    return dict(schema="stoneage.character-npc.walk-flag-branch-replay.r1",getter_call_sites=len(rows),
                focus_call_va=TARGET,focus_replay_status=focus["replay_status"],
                dependent_branch_sites=sum(r["replay_status"]=="DISTINCT_GETTER_DEPENDENT_SUCCESSORS" for r in rows),
                rows=rows,native_collision_execution_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.report);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k!="rows"},
                      "focus":next(x for x in r["rows"] if x["call_va"]==TARGET),
                      "site_summary":[{k:v for k,v in x.items() if k not in ("argument_window","successor_window","branch")} for x in r["rows"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
