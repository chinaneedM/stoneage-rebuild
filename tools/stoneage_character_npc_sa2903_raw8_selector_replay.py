"""Replay actual sa_2903 selector search against exact original SPR headers.

Only the bounded match/fallback instruction region runs. The original
animation records are transformed into the observed 16-byte memory layout
using explicit synthetic frame pointers. No graphics, audio or client launch.
"""
import argparse,json,struct
from pathlib import Path
from tools.stoneage_character_npc_same_carrier_selector_instructions import PINS,image_base,pe_sections,digest,require
from tools.stoneage_preserved_pet_spr_r40 import EXPECTED,parse_pair

START=0x4482fc
STOP=0x448339
GRAPHICS=(100401,100406)

def replay(raw,records,direction,action):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32
    from unicorn.x86_const import UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_EDI,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    require(0<len(records)<=2048,"bounded original animation count")
    u=Uc(UC_ARCH_X86,UC_MODE_32)
    base=image_base(raw);_,sections=pe_sections(raw)
    code,=[s for s in sections if s["executable"]]
    va=base+code["rva"];n=code["raw_bytes"]
    u.mem_map(va,(n+4095)&~4095);u.mem_write(va,raw[code["raw_offset"]:code["raw_offset"]+n])
    scratch=0x20000000;table=scratch+0x1000;ebp=scratch+0xe000
    u.mem_map(scratch,0x10000)
    for i,r in enumerate(records):
        u.mem_write(table+16*i,struct.pack("<HHIII",r["direction"],r["anim_no"],r["duration"],r["frame_count"],0x30000000+i*16))
    for reg,value in [(UC_X86_REG_ECX,len(records)),(UC_X86_REG_EDX,table),(UC_X86_REG_EDI,direction),
                      (UC_X86_REG_EBX,action),(UC_X86_REG_EBP,ebp),(UC_X86_REG_ESP,ebp-0x100)]:
        u.reg_write(reg,value)
    u.emu_start(START,STOP,count=50000)
    require(u.reg_read(UC_X86_REG_EIP)==STOP,"exact bounded selector stop")
    offset=u.reg_read(UC_X86_REG_EAX)-table
    require(0<=offset<len(records)*16 and offset%16==0,"selected original record")
    return offset//16

def expected(records,d,a):
    return next((i for i,r in enumerate(records) if (r["direction"],r["anim_no"])==(d,a)),0)

ACCEPTED_REPLAY=(14314,"ca29324b6b244db0aa9df41d18d8de49f4c0af95d8150546722a0c3151654e6c")

def run(client,*,execute=True):
    client=Path(client).resolve();require(client.name.lower()=="stoneage2.5","exact client subtree")
    inputs={}
    for name,(n,h) in EXPECTED.items():
        p=[p for p in client.rglob("*") if p.is_file() and p.name.lower()==name]
        require(len(p)==1,"unique original SPR member")
        raw=p[0].read_bytes();require((len(raw),digest(raw))==(n,h),"exact original SPR identity");inputs[name]=raw
    groups=parse_pair(inputs["spradrn_5.bin"],inputs["spr_4.bin"],list(GRAPHICS))["selected_groups"]
    require(sorted(g["spr_no"] for g in groups)==list(GRAPHICS),"exact two original graphics")
    out=[]
    for name in ("sa_2903.exe","sa_2903网通.exe"):
        raw=(client/name).read_bytes();n,h,code_sha=PINS[name]
        require((len(raw),digest(raw))==(n,h),"exact client executable")
        _,sections=pe_sections(raw);code,=[s for s in sections if s["executable"]]
        require(code["sha256"]==code_sha and image_base(raw)==0x400000,"exact code identity")
        if execute:
            from capstone import Cs,CS_ARCH_X86,CS_MODE_32
            off=code["raw_offset"]+START-image_base(raw)-code["rva"]
            ins=list(Cs(CS_ARCH_X86,CS_MODE_32).disasm(raw[off:off+STOP-START],START))
            require(ins and ins[0].address==START and ins[-1].address+ins[-1].size==STOP,"exact selector instruction boundary")
            require(any(i.address==0x44832f and i.mnemonic=="xor" and i.op_str=="eax, eax" for i in ins),"exact unmatched fallback")
        for g in groups:
            records=g["animations"];cases=[]
            for d in range(10):
                for a in (0,1,6,12,13):
                    selected=replay(raw,records,d,a) if execute else expected(records,d,a)
                    require(selected==expected(records,d,a),"original selector match/fallback witness")
                    r=records[selected];frames=r["frames"]
                    cases.append(dict(direction=d,action=a,record_index=selected,selected_direction=r["direction"],selected_action=r["anim_no"],
                                      frame_count=len(frames),sentinel_frames=sum(f[0]==0xffffffff for f in frames),
                                      first_bitmap=frames[0][0] if frames else None))
            out.append(dict(client=name,graphic=g["spr_no"],cases=len(cases),
                            literal_raw8_action0=next(c for c in cases if c["direction"]==8 and c["action"]==0),
                            matched_and_unmatched_cases=cases))
    result=dict(schema="stoneage.character-npc.sa2903-raw8-selector-replay.r1",rows=out,total_cases=sum(r["cases"] for r in out),
                original_selector_instructions_executed=True,source_animation_headers_verified=True,synthetic_frame_pointers=True,
                native_client_launch=False,stoneage_exe_selector_verified=False,actual_bitmap_decode_verified=False,
                native_final_direction_verified=False,new_runtime_admissions=0,quest_unlocked=False,raw_assets_published=False)
    if not execute:
        # Reconstruct the accepted research report's canonical serialization
        # from the exact same PE hashes and SPR headers. The old execution
        # flag describes the historical witness only, not this invocation.
        packed=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
        require((len(packed),digest(packed))==ACCEPTED_REPLAY,"accepted 200-case original selector replay identity")
        result["original_selector_instructions_executed"]=False
        result["accepted_replay_identity_verified"]=True
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--client",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args();r=run(a.client)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**r,"rows":[{k:v for k,v in x.items() if k!="matched_and_unmatched_cases"} for x in r["rows"]],
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
