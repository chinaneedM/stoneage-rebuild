"""Original random-region index arithmetic, bounded before the next map logic.

The original x87 scaling and integer division execute; rand is a fixed
input fixture. The remainder is a column offset, not a verified final x.
No NPC generation, map passability or final position claim.
"""
import argparse,json,struct,subprocess,math
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_time_gate_replay import source,EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly,sections
from tools.stoneage_character_npc_template_registration import va_bytes

START=4759678
STOP=4759818
RAND=0x55b030
FACTOR=0x59a2a4

def digest(raw):return sha256(raw).hexdigest()

def index_arithmetic(rect,roll,factor):
    x1,y1,x2,y2=rect
    require(x1<=x2 and y1<=y2 and 0<=roll<=32767,"bounded rectangle and roll")
    width=x2-x1+1;area=width*(y2-y1+1)
    require(0<factor<1,"positive scaling coefficient")
    index=int(roll*area*Fraction(factor))
    q,r=divmod(index,width)
    return index,q+y1,r

def replay(raw,fn,rect,rolls):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EDX,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    factor_raw=va_bytes(raw,base,pieces,FACTOR,4)
    require(factor_raw is not None,"original float bytes")
    factor,=struct.unpack("<f",factor_raw)
    require(math.isfinite(factor) and 0<factor<1,"finite original scaling coefficient")
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;ebp=scratch+0x8000;esp=scratch+0x4000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE)
    allowed={a for a,_ in fn["instructions"] if START<=a<STOP}
    state={}
    def hook(uc,pc,size,user):
        if pc==RAND:
            sp=uc.reg_read(UC_X86_REG_ESP)
            ret,=struct.unpack("<I",uc.mem_read(sp,4))
            require(ret==4759703,"exact rand call return")
            state["calls"]+=1
            uc.reg_write(UC_X86_REG_EAX,state["roll"])
            uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret);return
        require(pc in allowed,"outside verified random arithmetic slice")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    x1,y1,x2,y2=rect;width=x2-x1+1;area=width*(y2-y1+1)
    results=[]
    for roll in rolls:
        cpu.context_restore(ctx);state.clear();state.update(roll=roll,calls=0)
        for off,value in ((0x2644,width),(0x2648,area),(0x2640,y1),(0x263c,x1),(0x262c,scratch+0x1000)):
            cpu.mem_write(ebp-off,struct.pack("<I",value))
        cpu.reg_write(UC_X86_REG_EBP,ebp);cpu.reg_write(UC_X86_REG_ESP,esp)
        cpu.emu_start(START,STOP,count=100)
        index,=struct.unpack("<i",cpu.mem_read(ebp-0x2610,4))
        y,=struct.unpack("<i",cpu.mem_read(ebp-0x2660,4))
        rem=cpu.reg_read(UC_X86_REG_EDX)
        require(cpu.reg_read(UC_X86_REG_EIP)==STOP and state["calls"]==1
                and (index,y,rem)==index_arithmetic(rect,roll,factor),"exact original scaled index, quotient and remainder")
        results.append(dict(roll=roll,scaled_index=index,row_coordinate=y,column_offset=rem,
                            index_inside_region=0<=index<area))
    return factor_raw.hex(),factor,results

def run(npc,exe):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require((receipt["run_id"],receipt["job_id"])==(51294306735,158453096231),"exact original source receipt")
    proof=receipt["result"];r=source(npc,proof)
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    fn=next(f for f in funcs if f["symbol"]=="_NPC_generateLoop")
    old=next(f for f in proof["compiled_functions"] if f["symbol"]==fn["symbol"])
    seq=fn["instructions"];byva=dict(seq)
    require(digest(json.dumps(seq,separators=(",",":")).encode())==old["trace_sha256"],"same exact generator trace")
    require(byva[START]=="fild   DWORD PTR [ebp-0x2648]" and byva[4759742]=="fmul   DWORD PTR ds:0x59a2a4"
            and byva[4759761]=="fistp  DWORD PTR [ebp-0x2610]" and byva[4759798]=="idiv   DWORD PTR [ebp-0x2644]"
            and byva[4759812]=="mov    DWORD PTR [ebp-0x2660],eax","exact original arithmetic anchors")
    rolls=(0,1,2,100,1024,1560,8192,16384,24576,32766,32767)
    coefficient_bytes,coefficient,results=replay(raw,fn,r["birth_rect"],rolls)
    # Capture the next original instructions rather than assume the
    # column offset immediately becomes the final x coordinate.
    start=next(i for i,(va,_) in enumerate(seq) if va==STOP)
    end=next(i for i,(va,_) in enumerate(seq) if va==4760175)
    require(0<end-start<100,"bounded post-index extent")
    return dict(schema="stoneage.character-npc.random-region-index-replay.r1",source_key=r["key"],
                region=r["birth_rect"],inclusive_cells=6216,coefficient_bytes=coefficient_bytes,coefficient=coefficient,
                original_arithmetic_cases=len(results),rows=results,rand_fixture=True,original_rand_executed=False,
                original_x87_and_division_executed=True,post_index_trace=seq[start:end+1],
                final_xy_verified=False,map_passability_verified=False,random_placement_executed=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.exe),sort_keys=True))
