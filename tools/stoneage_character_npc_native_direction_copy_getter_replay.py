"""Execute exact original character initialization and direction get/set.

The memory primitives and function-name lookup are explicit isolated
fixtures. No actual INITFUNC callback runs. The result is direction in
the generic character shell, not necessarily the final NPC direction.
"""
import argparse,json,struct,subprocess
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_direction_parser_replay import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,require

INIT=4388400
GET=4381584
SET=4381936
STRIDE=0x24a4
DIRECTION=7
OFFSET=0x20
PTR=0x6c63f0
COUNT=0x5ab500
RANGES=0x569b00
MEMSET=0x55af60
MEMCPY=0x55b150
LOOKUP=0x4177f0
INIT_SHA="b01ffbe8adc707f7fab76f767d3f402416f5aef32e37f770361da555d931a789"

def digest(raw):return sha256(raw).hexdigest()

def offset(field):
    require(type(field) is int and 0<=field<=125,"bounded integer field")
    return 4+field*4

def replay(raw,funcs,values):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_ESP,UC_X86_REG_EAX,UC_X86_REG_EIP
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;source=scratch+0x1000;array=scratch+0x8000;sp=scratch+0x1f000;stop=scratch+0x1fff0
    cpu.mem_map(scratch,0x20000,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    allowed={a for fn in funcs for a,_ in fn["instructions"]}
    state={}
    def put(addr,v):cpu.mem_write(addr,struct.pack("<I",v&0xffffffff))
    def get(addr):return struct.unpack("<I",cpu.mem_read(addr,4))[0]
    def signed(v):return struct.unpack("<i",struct.pack("<I",v&0xffffffff))[0]
    def hook(uc,pc,n,user):
        if pc in (MEMSET,MEMCPY,LOOKUP):
            stack=uc.reg_read(UC_X86_REG_ESP);ret=get(stack)
            if pc==LOOKUP:
                a=get(stack+4)
                require(a==0 or source+0x1d14<=a<source+STRIDE or array+STRIDE+0x1d14<=a<array+2*STRIDE,"bounded callback name fixture")
                require(ret in allowed,"original lookup return")
                state["lookups"]+=1;result=0
            else:
                dst,a,extent=struct.unpack("<III",uc.mem_read(stack+4,12))
                require(dst==array+STRIDE and extent==STRIDE,"exact original full structure copy destination/extent")
                if pc==MEMSET:
                    require(a==0 and ret==4388728,"exact memset call")
                    uc.mem_write(dst,bytes(extent));state["clears"]+=1
                else:
                    require(a==source and ret==4388760,"exact memcpy call")
                    uc.mem_write(dst,bytes(uc.mem_read(a,extent)));state["copies"]+=1
                result=dst
            uc.reg_write(UC_X86_REG_EAX,result);uc.reg_write(UC_X86_REG_ESP,stack+4);uc.reg_write(UC_X86_REG_EIP,ret);return
        require(pc in allowed,"outside exact initializer/accessor routes: "+hex(pc))
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    def invoke(entry,args):
        cpu.mem_write(sp,struct.pack("<"+"I"*(len(args)+1),stop,*[v&0xffffffff for v in args]))
        cpu.reg_write(UC_X86_REG_ESP,sp);cpu.emu_start(entry,stop,count=3000)
        require(cpu.reg_read(UC_X86_REG_EIP)==stop,"bounded original routine return")
        return signed(cpu.reg_read(UC_X86_REG_EAX))
    rows=[]
    for value in values:
        cpu.context_restore(ctx);cpu.mem_write(scratch,bytes(0x20000))
        put(PTR,array);put(COUNT,4)
        # Nonempty initialized pool; type3 chooses category1, slot1.
        for i in range(3):
            for off,v in ((0,1),(4,1),(8,2)):put(RANGES+i*12+off,v)
        put(0x5ab4f0,100);put(source+0xdc,3);put(source,1);put(source+OFFSET,value)
        state.clear();state.update(clears=0,copies=0,lookups=0)
        index=invoke(INIT,[source])
        require(index==1 and state["clears"]==state["copies"]==1 and state["lookups"]==20,"exact initializer and no callback fixture")
        require(get(array+STRIDE)==1 and signed(get(array+STRIDE+OFFSET))==value,"generic shell retains source integer")
        got=invoke(GET,[index,DIRECTION]);require(got==value,"exact native getter retains integer")
        # Exercise ordinary field setter with the opposite control, then restore.
        other=46 if value!=46 else 8
        previous=invoke(SET,[0,0,index,DIRECTION,other])
        require(previous==value and invoke(GET,[index,DIRECTION])==other,"exact native setter and getter without normalization")
        require(invoke(SET,[0,0,index,DIRECTION,value])==other and invoke(GET,[index,DIRECTION])==value,"exact restore")
        rows.append(dict(input=value,init_index=index,read_after_copy=got,setter_control=other,read_after_restore=value,
                         copy_bytes=STRIDE,callback_lookup_fixtures=state["lookups"]))
    return rows

def run(exe):
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original binary")
    fs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in fs};names=("_CHAR_initCharOneArray","_CHAR_getInt","__CHAR_setInt")
    funcs=[byname[n] for n in names]
    require([(f["va"],len(f["instructions"])) for f in funcs]==[(INIT,183),(GET,11),(SET,65)],"exact routine boundaries")
    require(digest(json.dumps(funcs[0]["instructions"],separators=(",",":")).encode())==INIT_SHA,"exact initializer fingerprint")
    get=dict(funcs[1]["instructions"]);sett=dict(funcs[2]["instructions"])
    require(offset(DIRECTION)==OFFSET and get[4381608]=="mov    eax,DWORD PTR [edx+0x4]" and sett[4382015]=="mov    DWORD PTR [edi+0x4],edx","exact integer slot field7")
    vals=[8,8,6,6,4,46,0,8]+list(range(8))+[-1,46]
    rows=replay(raw,funcs,vals)
    return dict(schema="stoneage.character-npc.native-direction-copy-getter-replay.r1",source_values=vals[:8],case_count=len(rows),
                rows=rows,original_initializer_executed=True,original_getter_setter_executed=True,
                memory_primitives_fixture=True,callback_lookup_fixture=True,native_role_callbacks_executed=False,
                generic_shell_direction_verified=True,native_final_direction_verified=False,normalized_directions=0,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.exe),sort_keys=True))
