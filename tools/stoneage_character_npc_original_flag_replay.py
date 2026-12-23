"""Execute the exact original flag getter in isolation and trace character movement.
The synthetic character array is not a native server or movement execution.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import require
from tools.stoneage_character_npc_visual_layer import exact
from tools.stoneage_character_npc_default_flag_data import EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly,witness,window

ENTRY=0x42e190
COUNT=0x5ab500
ARRAY=0x6c63f0
MASK=0x569b24
FLAG_OFFSET=0x4bc
SENTINEL=0x2000f000

def digest(raw):return sha256(raw).hexdigest()

def flag_expected(data,number):
    require(len(data)==3 and type(number) is int,"exact flag domain")
    return int(bool(data[number//8]&(1<<(number%8)))) if 0<=number<=16 else 0

def movement_trace(functions):
    selected=[f for f in functions if re.search(r"^_?CHAR_.*(?:walk|samecoordinateobjects)|^_?MAP_walkAble",f["symbol"],re.I)]
    require(0<len(selected)<=80,"bounded original walk symbol scope")
    out=[]
    for f in selected:
        seq=f["instructions"];sites=[];calls=[]
        for i,(va,op) in enumerate(seq):
            m=re.match(r"call\s+([0-9a-fA-F]+)\s+<([^>]+)>",op)
            if m:
                target=int(m[1],16);name=m[2]
                calls.append([va,target,name])
                if target==ENTRY or re.search(r"CHAR_getFlg|SameCoordinateObjects|OBJECT_get(?:Index|Type)|MAP_walkAble|CHAR_.*walk",name,re.I):
                    sites.append(dict(va=va,kind="CALL",target=name,window=window(seq,i,12,14)))
            if re.search(r"(?:test|and)\s+.*(?:0x8|0x4bc)\b",op,re.I):
                sites.append(dict(va=va,kind="BIT_CANDIDATE",window=window(seq,i,6,8)))
        require(len(sites)<=200,"bounded original walk trace")
        out.append(dict(witness(f),calls=calls,sites=sites))
    return out

def replay(raw,fn,table):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP
    base,pieces=sections(raw)
    size=max(max(rva+n for _,rva,n,_,_ in pieces),ARRAY+4-base)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    require(bytes(cpu.mem_read(MASK,8))==bytes([1,2,4,8,16,32,64,128]),"exact original bit masks")
    scratch=0x20000000;actor=scratch+0x1000;stack=scratch+0xc000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    cpu.mem_write(COUNT,struct.pack("<I",1));cpu.mem_write(ARRAY,struct.pack("<I",actor))
    allowed={a for a,_ in fn["instructions"]}
    state={}
    def check(uc,pc,size,user):
        if pc==SENTINEL:
            state["result"]=uc.reg_read(UC_X86_REG_EAX);uc.emu_stop();return
        require(pc in allowed,"execution left exact original getter")
    cpu.hook_add(UC_HOOK_CODE,check)
    context=cpu.context_save()
    def one(data,number,index=0,active=1):
        cpu.context_restore(context);state.clear()
        cpu.mem_write(actor,struct.pack("<I",active));cpu.mem_write(actor+FLAG_OFFSET,data)
        # return address, diagnostic filename, line, index, flag
        cpu.mem_write(stack,struct.pack("<5I",SENTINEL,0,0,index&0xffffffff,number&0xffffffff))
        cpu.reg_write(UC_X86_REG_ESP,stack)
        cpu.emu_start(ENTRY,SENTINEL+1,count=200)
        require("result" in state,"original getter did not return")
        return state["result"]
    tested=0
    for row in table:
        original=bytes.fromhex(row["flag_bytes"])
        require(original==b"\x3f\x80\x00","exact original default")
        toggled=bytes([original[0]^8])+original[1:]
        for data in (original,toggled):
            for number in range(17):
                require(one(data,number)==flag_expected(data,number),"original flag result mismatch")
                tested+=1
    negative=0
    for index,active,number in ((-1,1,3),(1,1,3),(0,0,3),(0,1,17),(0,1,0xffffffff)):
        require(one(b"\x3f\x80\x00",number,index,active)==0,"invalid original getter request")
        negative+=1
    return tested,negative

def run(exe,types,scan):
    prior=exact(Path(types).read_bytes(),10205,"e83526bd6df117637c2fbf769f446d3ecaca886c3bbdfa11ee710cc90975b411")
    old=exact(Path(scan).read_bytes(),9355,"4d673acedd2948c05d8ec7af9db65c0b0123cda0168682280387c3324af822f8")
    require(len(prior["table_rows"])==53 and old["default_bit3"] and not old["native_overability_verified"],"accepted default and scan scope")
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    fn,=(f for f in functions if f["symbol"]=="__CHAR_getFlg")
    require(fn["va"]==ENTRY and len(fn["instructions"])==43 and
            any(a==4383216 and "0x4bc" in op for a,op in fn["instructions"]),"original flag accessor identity")
    tested,negative=replay(raw,fn,prior["table_rows"]+[prior["fallback"]])
    require(tested==1836 and negative==5,"exact replay scope")
    traces=movement_trace(functions)
    return dict(schema="stoneage.character-npc.original-flag-replay.r1",default_records=54,
                original_getter_cases=tested,invalid_getter_cases=negative,original_getter_replayed=True,
                movement_trace_count=len(traces),movement_traces=traces,
                native_collision_execution_verified=False,native_overability_verified=False,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("exe","types","scan","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.exe,a.types,a.scan);raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k!="movement_traces"},
                      "movement_summary":[dict(symbol=x["symbol"],entry=x["entry"],instruction_count=x["instruction_count"],
                                               call_count=len(x["calls"]),site_count=len(x["sites"])) for x in r["movement_traces"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
