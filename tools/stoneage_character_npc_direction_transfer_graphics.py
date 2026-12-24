"""Verify original direction transfer into the character initialization buffer.

The original create-record direction is a fixture from the accepted parser
replay. Execute the two exact generator instructions; inspect later writes
and native initializer reads. Graphic decode is conditional on parsed range,
not an assertion of final character direction or runtime placement.
"""
import argparse,json,struct,subprocess,re
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_direction_parser_replay import originals,replay,EXE_BYTES,EXE_EXPECTED_SHA,sections,parse_disassembly
from tools.stoneage_character_npc_graphic_qualification import decode_pairs,require
from tools.stoneage_character_npc_world_census import ROOT
from tools.stoneage_map_world_gate_facing_replay import pinned

START=4760301
STOP=4760310
INIT_CALL=4761548

def digest(raw):return sha256(raw).hexdigest()

def transfer(raw,fn,values):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_WRITE,UC_PROT_EXEC
    from unicorn.x86_const import UC_X86_REG_EBP,UC_X86_REG_EBX,UC_X86_REG_EIP
    base,pieces=sections(raw);size=max(rva+n for _,rva,n,_,_ in pieces)
    cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_WRITE|UC_PROT_EXEC)
    for _,rva,n,ptr,_ in pieces:
        if n:cpu.mem_write(base+rva,raw[ptr:ptr+n])
    scratch=0x20000000;record=scratch+0x1000;ebp=scratch+0x8000
    cpu.mem_map(scratch,0x10000,UC_PROT_READ|UC_PROT_WRITE)
    allowed={a for a,_ in fn["instructions"] if START<=a<STOP}
    require(allowed=={4760301,4760304},"exact two original transfer instructions")
    def hook(uc,pc,size,user):
        require(pc in allowed,"outside exact direction transfer")
    cpu.hook_add(UC_HOOK_CODE,hook);ctx=cpu.context_save()
    rows=[]
    for v in values:
        cpu.context_restore(ctx)
        cpu.mem_write(record+0x24,struct.pack("<i",v))
        cpu.mem_write(ebp-0x24a8,struct.pack("<I",0x76543210))
        cpu.reg_write(UC_X86_REG_EBP,ebp);cpu.reg_write(UC_X86_REG_EBX,record)
        cpu.emu_start(START,STOP,count=10)
        stored,=struct.unpack("<i",cpu.mem_read(ebp-0x24a8,4))
        require(cpu.reg_read(UC_X86_REG_EIP)==STOP and stored==v,"original direction transfer retains integer")
        rows.append(stored)
    return rows

def conditional_pairs(rows,values):
    require(len(rows)==len(values)==8,"exact held direction extent")
    return [dict(key=r["key"],floor=r["floor"],graphic=r["graphic"],direction=v,raw_direction=r["direction"])
            for r,v in zip(rows,values) if 0<=v<8]

def run(npc,exe,adrn,real,palette,spr_index,spr):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((receipt["run_id"],receipt["job_id"])==(51334278692,158589086743),"exact accepted source receipt")
    proof=receipt["result"];cases=originals(npc,proof)
    raw=Path(exe).read_bytes();require((len(raw),digest(raw))==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original binary")
    funcs=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    byname={f["symbol"]:f for f in funcs}
    loader=byname["_NPC_readNPCCreateFiles"];gen=byname["_NPC_generateLoop"]
    for f in (loader,gen):
        require(digest(json.dumps(f["instructions"],separators=(",",":")).encode())==proof["trace_summary"][f["symbol"]]["trace_sha256"],"exact prior trace")
    parsed=replay(raw,loader,cases);values=[r["stored_integer"] for r in parsed]
    require(values==[8,8,6,6,4,46,0,8],"exact prior parser result")
    seq=gen["instructions"];op=dict(seq)
    require(op[START]=="mov    ecx,DWORD PTR [ebx+0x24]" and op[4760304]=="mov    DWORD PTR [ebp-0x24a8],ecx"
            and op[4761539]=="lea    esi,[ebp-0x24c8]" and op[INIT_CALL]=="call   42f630 <_CHAR_initCharOneArray>","exact transfer and init anchors")
    controls=list(range(8))+[-1,46]
    transferred=transfer(raw,gen,values+controls)
    require(transferred==values+controls,"exact transfer and controls")
    # The destination field is +0x20 from the initialization buffer base.
    # Inspect all direct later frame references and initializer candidates;
    # aliases/callback writes and the actual final character remain unproven.
    later=[dict(va=a,op=t) for a,t in seq if START<a<INIT_CALL and "[ebp-0x24a8]" in t]
    init=byname["_CHAR_initCharOneArray"];ins=init["instructions"]
    windows=[]
    for i,(a,t) in enumerate(ins):
        if re.search(r"\[[^\]]+\+0x20\]|_CHAR_setInt|_CHAR_getInt|_memcpy|_CHAR_setDefaultChar",t):
            windows.append(dict(va=a,instructions=ins[max(0,i-3):i+4]))
    require(len(windows)<=100,"bounded initializer candidate extent")
    wanted=conditional_pairs(proof["direction_rows"],values)
    require(len(wanted)==4,"four parsed in-range candidates")
    mats,status,images,groups,_=decode_pairs(wanted,adrn,real,palette,spr_index,spr)
    require(set(status)=={(r["graphic"],r["direction"]) for r in wanted},"exact conditional graphics scope")
    return dict(schema="stoneage.character-npc.direction-transfer-graphics.r1",
                original_transfer_cases=len(transferred),source_values=values,transferred_values=transferred[:8],
                synthetic_controls=len(controls),create_record_fixture=True,original_parser_and_transfer_executed=True,
                later_direct_frame_references=later,initializer_symbol=init["symbol"],initializer_entry=init["va"],
                initializer_instruction_count=len(ins),initializer_trace_sha256=digest(json.dumps(ins,separators=(",",":")).encode()),
                initializer_candidates=windows,
                conditional_graphic_rows=[dict(r,status=status[r["graphic"],r["direction"]],material=mats.get((r["graphic"],r["direction"]))) for r in wanted],
                strict_conditional_rows=sum((r["graphic"],r["direction"]) in mats for r in wanted),
                images=images,sprite_groups=groups,native_final_direction_verified=False,
                normalized_directions=0,new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","exe","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.exe,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("images","sprite_groups")},
                      "strict_image_records":len(r["images"]),"report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
