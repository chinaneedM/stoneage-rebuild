"""Isolated original generation time/cap gate; never create an NPC.

Replays the exact original function against synthetic records and clock
inputs. Missing time source values remain missing; no native loader claim.
"""
import argparse,json,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_source import scalar_shape,EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
from tools.stoneage_character_npc_template_registration import sections
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields

ENTRY=4772336
COUNT=0x1ff6900
ARRAY=0x1ff6910
CLOCK=0x6bf390
STRIDE=0x2bc
MASK=0xffffffff

def digest(raw):return sha256(raw).hexdigest()

def expected_gate(index,count,cap,occupied,blocked,delay,last,now):
    if index<0 or index>=count or blocked or cap<=occupied or delay<0:return 0
    elapsed=((now[0]-last[0])*1000000+now[1]-last[1])&MASK
    return int(elapsed>(delay*1000)&MASK)

def fixtures():
    cases=[]
    last=(100,999000)
    for delay in (0,1,2):
        for now in ((100,999000),(100,999001),(101,0),(101,1),(101,1000),(101,1001)):
            cases.append(dict(index=0,count=1,cap=1,occupied=0,blocked=0,delay=delay,last=last,now=now))
    base=dict(index=0,count=1,cap=1,occupied=0,blocked=0,delay=0,last=last,now=(101,1001))
    for changes in (dict(index=-1),dict(index=1),dict(count=0),dict(cap=0),dict(occupied=1),
                    dict(occupied=2),dict(blocked=1),dict(delay=-1),dict(index=1,count=2),
                    dict(index=1,count=2,occupied=1)):
        cases.append(dict(base,**changes))
    return cases

def source(npc,proof):
    rows=proof["source_rows"]
    require(len(rows)==148 and sum(r["time_status"]=="MISSING" for r in rows)==147,"exact lifecycle denominator")
    r,=[r for r in rows if r["time_status"]=="ZERO"]
    key=tuple(r["key"]);require(key==("seimu/event/event02_n.create",0) and r["birth_rect"]==[230,180,525,200]
        and (r["floor"],r["graphic"],r["direction"],r["population_cap"],r["time_value"],r["role"])==(100,16033,4,1,0,"ExChangeMan"),
        "exact original random region row")
    ix=read(next(iter(PINS)));s=indexed(ix["create_rows"])[key];files={f[0]:f for f in ix["source_files"]}
    p=owner_path(Path(npc).resolve(),key[0]);raw=p.read_bytes();pin=files[key[0]]
    require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4]==r["block_sha256"],"exact random region source")
    entries=list(iter_blocks(p))[key[1]];fields=dict(entries)
    require(scalar_shape(entries,b"time")==("ZERO",0) and scalar_shape(entries,b"createnum")==("POSITIVE",1)
        and list(_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner"))==r["birth_rect"],"exact region/time/cap fields")
    return r

def replay(raw,fn,cases):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,pieces=sections(raw)
    size=max(max(rva+n for _,rva,n,_,_ in pieces),ARRAY+4-base)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32);cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;record=scratch+0x1000;stack=scratch+0xc000;stop=scratch+0xf000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    allowed={a for a,_ in fn["instructions"]}
    def hook(uc,pc,size,user):
        require(pc in allowed,"outside exact original gate")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    def put(addr,v):cpu.mem_write(addr,struct.pack("<I",v&MASK))
    results=[]
    for case in cases:
        cpu.context_restore(ctx);cpu.mem_write(record,bytes(2*STRIDE))
        put(COUNT,case["count"]);put(ARRAY,record)
        for i in range(2):
            a=record+i*STRIDE
            for off,value in ((0x2c,case["delay"]),(0x30,case["cap"]),(0x8c,case["occupied"]),
                              (0x90,case["last"][0]),(0x94,case["last"][1]),(0x98,case["blocked"])):
                put(a+off,value)
        put(CLOCK,case["now"][0]);put(CLOCK+4,case["now"][1])
        put(stack,stop);put(stack+4,case["index"])
        cpu.reg_write(UC_X86_REG_ESP,stack)
        cpu.emu_start(ENTRY,stop,count=100)
        actual=cpu.reg_read(UC_X86_REG_EAX)
        require(cpu.reg_read(UC_X86_REG_EIP)==stop and cpu.reg_read(UC_X86_REG_ESP)==stack+4
                and actual==expected_gate(**case),"exact original generation gate result")
        results.append(dict(case,original_result=actual))
    return results

def run(npc,exe):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json","65ea22a70bad6d12b6f57e3d27950962f8ec6076")
    require((receipt["run_id"],receipt["job_id"])==(51294306735,158453096231),"exact accepted source receipt")
    proof=receipt["result"];r=source(npc,proof)
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs};old={f["symbol"]:f for f in proof["compiled_functions"]}
    for name in ("_NPC_createCheckGenerateFromTime","_NPC_generateLoop"):
        require(digest(json.dumps(byname[name]["instructions"],separators=(",",":")).encode())==old[name]["trace_sha256"],"same original compiled trace")
    fn=byname["_NPC_createCheckGenerateFromTime"]
    require(fn["va"]==ENTRY and len(fn["instructions"])==46 and dict(fn["instructions"])[4772471]=="seta   al","exact original gate extent")
    cases=replay(raw,fn,fixtures());require(len(cases)==28,"complete gate matrix")
    seq=byname["_NPC_generateLoop"]["instructions"];byva=dict(seq)
    anchors=(4759698,4760012,4760037,4760175)
    require(all(v in byva for v in anchors) and "<_rand>" in byva[anchors[0]] and "<_MAP_walkAbleFromPoint>" in byva[anchors[-1]],"exact random coordinate call anchors")
    # Bounded original windows are a follow-up for the coordinate selector,
    # not a claim that all cells are valid or the entire generator executed.
    windows=[]
    for va in anchors:
        i=next(i for i,(v,_) in enumerate(seq) if v==va)
        windows.append(dict(call_va=va,instructions=seq[max(0,i-16):i+25]))
    return dict(schema="stoneage.character-npc.generation-time-gate-replay.r1",
        source_key=r["key"],source_birth_rect=r["birth_rect"],source_explicit_delay=0,source_cap=1,
        original_gate_cases=len(cases),allowed_cases=sum(c["original_result"] for c in cases),cases=cases,
        original_gate_executed=True,clock_and_create_record_fixtures=True,
        missing_time_rows_unchanged=147,native_loader_default_verified=False,
        coordinate_selector_windows=windows,random_placement_executed=False,new_runtime_admissions=0,
        quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.exe),sort_keys=True))
