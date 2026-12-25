"""Replay original role initialization instructions with bounded helper fixtures.

The argument parser, map checks and work fields are explicit controlled
fixtures; this is not a native argument or callback-chain execution proof.
Execute actual integer setter and getter on an isolated character record.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from hashlib import sha256
from collections import Counter
from tools.stoneage_character_npc_direction_parser_replay import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,require
from tools.stoneage_character_npc_raw8_role_init_callback import source_rows
from tools.stoneage_character_npc_native_direction_copy_getter_replay import GET,SET,STRIDE,PTR,COUNT

PINS={"WarpMan":(4868416,280,"28f75968c29869513fa2f368aa289790f7f531cad3dc8bc41fdb3df8999666ff"),
      "ExChangeMan":(4881824,309,"ce8cdc05504aa0929efacc00fe06f9c20cc938eea885f3b3ef42911afdd03d00")}
PROFILES=((False,False,False),(True,False,False),(True,True,False),(True,True,True))
def digest(raw):return sha256(raw).hexdigest()

def replay(raw,fs):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_ESP,UC_X86_REG_EAX,UC_X86_REG_EIP
    byname={f["symbol"]:f for f in fs};base,pieces=sections(raw)
    size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32);cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;array=scratch+0x1000;fake=scratch+0x9000;sp=scratch+0x3e000;stop=scratch+0x3fff0
    cpu.mem_map(scratch,0x40000,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    names={f["va"]:f["symbol"] for f in fs}
    helpers=("_CHAR_getInt","__CHAR_setInt","___chkstk")
    allowed_common={a for n in helpers for a,_ in byname[n]["instructions"]}
    chk=byname["___chkstk"]["va"]
    for f in fs:
        if f["symbol"] in {"probe","done","last"} and chk<f["va"]<chk+128:
            require(all(chk<a<chk+128 and not o.startswith("call") for a,o in f["instructions"]),"exact stack helper scope")
            allowed_common.update(a for a,_ in f["instructions"])
    state={}
    def put(a,v):cpu.mem_write(a,struct.pack("<I",v&0xffffffff))
    def get(a):return struct.unpack("<I",cpu.mem_read(a,4))[0]
    def hook(uc,pc,n,user):
        name=names.get(pc);stack=uc.reg_read(UC_X86_REG_ESP)
        if pc==SET:
            args=struct.unpack("<6I",uc.mem_read(stack,24))
            require(args[3]==1 and args[4]<=125,"bounded original integer setter arguments")
            state["sets"].append([args[0],args[4],args[5]])
        if pc in state["allowed"]:return
        require(name in state["fixtures"],"unexpected original callback route "+str(name or hex(pc)))
        ret=get(stack);require(ret in state["allowed"],"bounded helper return")
        args=[get(stack+4*i) for i in range(1,5)]
        state["calls"][name]+=1
        arg_ok,match,parse=state["profile"];result=0
        if name=="_NPC_Util_GetArgStr":
            require(args[0]==1 and 1<=args[2]<=0x8000,"bounded arg fixture")
            uc.mem_write(args[1],b"\x00");result=int(arg_ok)
        elif name=="_strstr":
            result=args[0] if match else 0
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            require(1<=args[3]<=0x400,"bounded delimiter fixture")
            uc.mem_write(args[2],b"1\x00" if parse else b"\x00");result=int(parse)
        elif name=="_getStringFromIndexWithDelim_body":
            # Terminate exchange record enumeration; WarpMan numeric tokens
            # are an explicit synthetic 1, never a native target assertion.
            if state["role"]=="WarpMan":
                uc.mem_write(args[3],b"1\x00");result=1
            else:result=0
        elif name=="__CHAR_setWorkInt":
            state["work_writes"]+=1
        elif name=="_atoi":result=1
        elif name=="_MAP_IsValidCoordinate":result=int(parse)
        elif name=="_NPC_Util_CheckAssignArgFile":result=0
        elif name=="__CHAR_getChar":result=fake+0x100
        elif name=="___getreent":result=fake
        elif name in ("_fprintf","_fwrite"):result=0
        else:raise ValueError("unmodeled helper")
        uc.reg_write(UC_X86_REG_EAX,result);uc.reg_write(UC_X86_REG_ESP,stack+4);uc.reg_write(UC_X86_REG_EIP,ret)
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    def invoke(entry,args):
        cpu.mem_write(sp,struct.pack("<"+"I"*(len(args)+1),stop,*args))
        cpu.reg_write(UC_X86_REG_ESP,sp);cpu.emu_start(entry,stop,count=10000)
        require(cpu.reg_read(UC_X86_REG_EIP)==stop,"bounded callback return")
        return uc_signed(cpu.reg_read(UC_X86_REG_EAX))
    rows=[]
    for role,(entry,count,sha) in PINS.items():
        fn=byname["_NPC_"+role+"Init"];seq=fn["instructions"]
        require((fn["va"],len(seq),digest(json.dumps(seq,separators=(",",":")).encode()))==(entry,count,sha),"exact accepted callback identity")
        allowed=allowed_common|set(dict(seq))
        fixtures=set()
        for _,op in seq:
            if op.startswith("call") and "<" in op:
                name=op.split("<",1)[1].split(">",1)[0]
                if name not in helpers:fixtures.add(name)
        for profile in PROFILES:
            for raw_dir in (8,0,7,46):
                cpu.context_restore(ctx);cpu.mem_write(scratch,bytes(0x40000))
                put(PTR,array);put(COUNT,4);put(array+STRIDE,1);put(array+STRIDE+32,raw_dir);put(fake+12,fake+0x100)
                state.clear();state.update(role=role,profile=profile,allowed=allowed,fixtures=fixtures,sets=[],calls=Counter(),work_writes=0)
                result=invoke(entry,[1]);value=invoke(GET,[1,7])
                require(value==raw_dir,"observed original direction field remains intact")
                require(all(f!=7 for _,f,_ in state["sets"]),"observed callback integer setter direction untouched")
                rows.append(dict(role=role,profile=list(profile),input=raw_dir,result=result,read_direction=value,
                                 integer_set_calls=state["sets"],work_write_fixtures=state["work_writes"],helper_fixture_calls=dict(state["calls"])))
    return rows

def uc_signed(x):return struct.unpack("<i",struct.pack("<I",x&0xffffffff))[0]

def run(npc,exe):
    sources=source_rows(npc);raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    fs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    rows=replay(raw,fs)
    return dict(schema="stoneage.character-npc.raw8-role-init-execution.r1",source_rows=sources,case_count=len(rows),rows=rows,
                observed_setter_sites=sorted({(r["role"],va,f) for r in rows for va,f,_ in r["integer_set_calls"]}),
                callback_instruction_execution=True,argument_parser_fixtures=True,actual_original_argument_execution=False,
                native_final_direction_verified=False,new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.exe),sort_keys=True))
