"""Execute the original object-character collision accumulator with real getter.
Synthetic object lookup and index-check boundaries are explicitly reported.
Stop at the loop successor: this is not full movement or server execution.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_original_flag_replay import EXE_BYTES,EXE_EXPECTED_SHA,ENTRY,COUNT,ARRAY,MASK,FLAG_OFFSET,sections,parse_disassembly,witness

START=4605554
STOP=4605513
INDEX_LOOKUP=0x416f50
CHECK_INDEX=0x42d960
GETTER_RETURN=4605588
INDEX_RETURN=4605600
CHECK_RETURN=4605625

def digest(raw):return sha256(raw).hexdigest()

def expected_accumulator(bit3,initial):
    require(type(bit3) is int and bit3 in (0,1) and initial in (0,1),"bounded fixture")
    return initial if bit3 else 1

def replay(raw,walk,getter,defaults):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ESP,UC_X86_REG_EIP,UC_X86_REG_EDI
    base,pieces=sections(raw);size=max(max(rva+n for _,rva,n,_,_ in pieces),ARRAY+4-base)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32);cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    require(bytes(cpu.mem_read(MASK,8))==bytes([1,2,4,8,16,32,64,128]),"original masks")
    scratch=0x20000000;actor=scratch+0x1000;stack=scratch+0xc000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE)
    cpu.mem_write(COUNT,struct.pack("<I",1));cpu.mem_write(ARRAY,struct.pack("<I",actor))
    allowed={a for a,_ in walk["instructions"] if START<=a<=4605634}|{a for a,_ in getter["instructions"]}
    state={}
    def hook(uc,pc,size,user):
        if pc==STOP:
            state["accumulator"]=uc.reg_read(UC_X86_REG_EDI);uc.emu_stop();return
        if pc==ENTRY:
            sp=uc.reg_read(UC_X86_REG_ESP)
            ret,_,line,index,flag=struct.unpack("<5I",uc.mem_read(sp,20))
            require((ret,line,index,flag)==(GETTER_RETURN,0x11b,0,3),"exact original getter arguments")
            state["getter_calls"]+=1
        elif pc==GETTER_RETURN:state["getter_result"]=uc.reg_read(UC_X86_REG_EAX)
        if pc in (INDEX_LOOKUP,CHECK_INDEX):
            sp=uc.reg_read(UC_X86_REG_ESP)
            ret=struct.unpack("<I",uc.mem_read(sp,4))[0]
            if pc==INDEX_LOOKUP:
                require(ret==INDEX_RETURN and struct.unpack("<I",uc.mem_read(sp+4,4))[0]==7,"exact object lookup fixture")
                state["index_calls"]+=1;result=0
            else:
                require(ret==CHECK_RETURN and struct.unpack("<I",uc.mem_read(sp+12,4))[0]==0,"exact valid actor index fixture")
                state["check_calls"]+=1;result=1
            uc.reg_write(UC_X86_REG_EAX,result);uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret);return
        require(pc in allowed,"outside bounded original object flag slice")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    cases=0;counts={}
    for row in defaults:
        original=bytes.fromhex(row["flag_bytes"]);require(original==b"\x3f\x80\x00","exact original default")
        for bit,data in ((1,original),(0,bytes([original[0]^8])+original[1:])):
            for initial in (0,1):
                cpu.context_restore(ctx);state.clear();state.update(getter_calls=0,index_calls=0,check_calls=0)
                cpu.mem_write(actor,struct.pack("<I",1));cpu.mem_write(actor+FLAG_OFFSET,data)
                for reg,val in ((UC_X86_REG_EAX,0),(UC_X86_REG_EBX,7),(UC_X86_REG_ESP,stack),(UC_X86_REG_EDI,initial)):
                    cpu.reg_write(reg,val)
                cpu.emu_start(START,base+size,count=300)
                require(state.get("accumulator")==expected_accumulator(bit,initial) and state.get("getter_result")==bit
                        and state["getter_calls"]==1 and state["index_calls"]==1-bit and state["check_calls"]==1-bit,
                        "original accumulator result and exact fixture call path")
                key=f"bit{bit}_initial{initial}_acc{state['accumulator']}"
                counts[key]=counts.get(key,0)+1;cases+=1
    return cases,counts

def run(exe,report,types):
    prior=exact(Path(report).read_bytes(),11512,"7e96f1fb06c583d77f64b2e6eeebf2de4c70cc6776a2c0026a1f787d97335fc7")
    t=exact(Path(types).read_bytes(),10205,"e83526bd6df117637c2fbf769f446d3ecaca886c3bbdfa11ee710cc90975b411")
    require(prior["dependent_branch_sites"]==3 and prior["focus_call_va"]==4605583 and prior["focus_replay_status"]=="DISTINCT_GETTER_DEPENDENT_SUCCESSORS","accepted original focus")
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs};walk=byname["_CHAR_walk"];getter=byname["__CHAR_getFlg"]
    seq=dict(walk["instructions"])
    require(len(walk["instructions"])==1851 and getter["va"]==ENTRY and
            seq[START]=="mov    DWORD PTR [esp+0x8],eax" and seq[4605629]=="mov    edi,0x1" and
            seq[4605568]=="mov    DWORD PTR [esp+0xc],edx" and seq[4605558]=="mov    edx,0x3",
            "exact original accumulator anchors")
    focus,=(r for r in prior["rows"] if r["call_va"]==4605583)
    require(all(seq[a]==op for a,op in focus["argument_window"]+focus["successor_window"]),"same original focus trace")
    defaults=t["table_rows"]+[t["fallback"]];require(len(defaults)==54,"exact default scope")
    cases,counts=replay(raw,walk,getter,defaults)
    require(cases==216,"complete original accumulator cases")
    return dict(schema="stoneage.character-npc.walk-object-flag-replay.r1",default_records=54,
                original_combined_getter_accumulator_cases=cases,case_counts=counts,
                object_lookup_fixture=True,index_check_fixture=True,
                original_getter_executed=True,original_accumulator_executed=True,
                complete_movement_executed=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","report","types"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.exe,a.report,a.types),sort_keys=True))
