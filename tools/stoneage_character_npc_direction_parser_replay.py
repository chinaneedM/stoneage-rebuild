"""Replay the original direction-parser store at the exact verified boundary.

The two C-runtime imports are explicit fixtures, not original CRT execution.
No direction normalization or generation, sprite selection, or admission.
"""
import argparse,json,re,struct,subprocess
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_residual_direction import shape,EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks

START=4770942
MATCHED=0x48c33b
UNMATCHED=4770993
STRCASECMP=0x55b040
ATOI=0x55afe0
SENTINEL=0x76543210

def digest(raw):return sha256(raw).hexdigest()

def c_atoi_fixture(raw):
    m=re.match(rb"^[ \t\r\n\v\f]*([+-]?[0-9]+)",raw)
    result=int(m[1]) if m else 0
    require(-2147483648<=result<=2147483647,"bounded C integer fixture")
    return result

def originals(npc,proof):
    require(len(proof["direction_rows"])==8,"exact held direction scope")
    ix=read(next(iter(PINS)));source=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    cases=[]
    for row in proof["direction_rows"]:
        key=tuple(row["key"]);s=source[key];p=owner_path(Path(npc).resolve(),key[0])
        raw=p.read_bytes();pin=files[key[0]]
        require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4],"exact source file and block")
        entries=list(iter_blocks(p))[key[1]]
        require(shape(entries)=={k:row[k] for k in ("field_status","occurrences")},"accepted direction shape")
        values=[v for k,v in entries if k==b"dir"]
        require(len(values)==1 and b"\0" not in values[0] and len(values[0])<128,"one bounded raw source value")
        cases.append((key,b"dir",values[0]))
    return cases

def replay(raw,loader,cases):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;ebp=scratch+0x8000;esp=scratch+0x4000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE)
    require(bytes(cpu.mem_read(0x59b72c,4))==b"dir\0","original parser literal")
    allowed={a for a,_ in loader["instructions"] if START<=a<UNMATCHED}
    state={}
    def cstr(uc,addr):
        data=bytes(uc.mem_read(addr,128));require(b"\0" in data,"bounded C string")
        return data.split(b"\0",1)[0]
    def hook(uc,pc,size,user):
        if pc in (MATCHED,UNMATCHED):
            state["successor"]=pc;uc.emu_stop();return
        if pc in (STRCASECMP,ATOI):
            sp=uc.reg_read(UC_X86_REG_ESP)
            ret,a,b=struct.unpack("<III",uc.mem_read(sp,12))
            if pc==STRCASECMP:
                require((ret,a,b)==(4770964,0x59b72c,ebp-0x618),"exact original comparison arguments")
                result=int(cstr(uc,a).lower()!=cstr(uc,b).lower());state["comparisons"]+=1
            else:
                require((ret,a)==(4770982,ebp-0x718),"exact original integer import argument")
                result=c_atoi_fixture(cstr(uc,a));state["integer_calls"]+=1
            uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
            uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret);return
        require(pc in allowed,"outside verified direction parser slice")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    results=[]
    for key,field,value in cases:
        require(len(field)<128 and len(value)<128,"bounded parser input")
        cpu.context_restore(ctx);state.clear();state.update(comparisons=0,integer_calls=0)
        cpu.mem_write(ebp-0x618,field.ljust(128,b"\0"))
        cpu.mem_write(ebp-0x718,value.ljust(128,b"\0"))
        cpu.mem_write(ebp-0x4b4,struct.pack("<I",SENTINEL))
        cpu.reg_write(UC_X86_REG_EBP,ebp);cpu.reg_write(UC_X86_REG_ESP,esp)
        cpu.emu_start(START,base+size,count=80)
        matched=field.lower()==b"dir";stored=struct.unpack("<i",cpu.mem_read(ebp-0x4b4,4))[0]
        require(state.get("successor")== (MATCHED if matched else UNMATCHED) and
                state["comparisons"]==1 and state["integer_calls"]==int(matched) and
                stored==(c_atoi_fixture(value) if matched else SENTINEL),"exact original parser store and branch")
        results.append(dict(key=list(key),stored_integer=stored,matched=matched,value_sha256=digest(value)))
    return results

def run(npc,exe):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((receipt["run_id"],receipt["job_id"])==(51334278692,158589086743),"exact prior source receipt")
    proof=receipt["result"];cases=originals(npc,proof)
    raw=Path(exe).read_bytes()
    require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original executable")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs};loader=byname["_NPC_readNPCCreateFiles"];seq=dict(loader["instructions"])
    require(digest(json.dumps(loader["instructions"],separators=(",",":")).encode())==proof["trace_summary"][loader["symbol"]]["trace_sha256"],"accepted original parser trace")
    require(seq[START]=="mov    DWORD PTR [esp],0x59b72c" and seq[4770982]=="mov    DWORD PTR [ebp-0x4b4],eax" and seq[4770988]=="jmp    48c33b <_NPC_readNPCCreateFiles+0x38b>","exact direction store anchors")
    fixtures=[(("fixture",0),b"DIR",b"-1"),(("fixture",1),b"dir",b"7"),(("fixture",2),b"other",b"6")]
    results=replay(raw,loader,cases+fixtures)
    require(len(results)==11 and [r["stored_integer"] for r in results[-3:]]==[-1,7,SENTINEL],"complete parser fixture extent")
    require([r["stored_integer"] for r in results[:8]]==[8,8,6,6,4,46,0,8],"exact raw held direction store results")
    # The structure's local direction offset is 0x24; do not infer how a
    # later generator handles a number merely because a matching offset exists.
    gen=byname["_NPC_generateLoop"];gs=gen["instructions"]
    require(digest(json.dumps(gs,separators=(",",":")).encode())==proof["trace_summary"][gen["symbol"]]["trace_sha256"],"accepted original generator trace")
    sites=[]
    for i,(va,op) in enumerate(gs):
        if re.search(r"\[[^\]]+\+0x24\]|_NPC_getCreateInt|_CHAR_initCharOneArray",op):
            sites.append(dict(va=va,instructions=gs[max(0,i-4):i+5]))
    require(len(sites)<=40,"bounded generator followup")
    return dict(schema="stoneage.character-npc.direction-parser-replay.r1",source_cases=8,synthetic_cases=3,
                rows=results,original_parser_instructions_executed=True,crt_comparison_fixture=True,crt_atoi_fixture=True,
                generator_transfer_candidates=sites,native_final_direction_verified=False,normalized_directions=0,
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.exe),sort_keys=True))
