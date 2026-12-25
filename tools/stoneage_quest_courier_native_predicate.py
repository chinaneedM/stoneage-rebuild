"""Exact recovered25 PE, bounded original condition function probe.

The old selector's already accepted call site is only a harness for the original
PassCheck; it is NOT proof of NEWWARPMAN's actual branch priority/callback.
Synthetic level and inventory fields; unknown actor fields and calls stop
rather than being assigned invented semantics. No action or window executed.
"""
import argparse
from collections import Counter
from hashlib import sha256,sha1
import json
from pathlib import Path
import re
import struct
import subprocess

from tools.stoneage_map_world_10202_predicate import PREDICATES, inventory
from tools.stoneage_map_world_original_117_fee_probe import EXE_BYTES,EXE_EXPECTED_SHA,parse_disassembly
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_recovered25_shop_price_binary_screen import locate_literals

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
SOURCE="STONEAGE-QUEST06-FOUR-VILLAGE-MAMMOTH-COURIER-SOURCE-R1.json"
SOURCE_BLOB="4590822c125c070a443fd710ce87a2c3a0854d72"
NPC,PERSON,FD=17,29,31
START,RETURN=0x4a5576,0x4a55b7
SCRATCH=0x20000000
FRAME=SCRATCH+65536
STACK=FRAME-0x5000
BUF=FRAME-0x3018
MARKERS=("NOFREE",)+tuple("TALKEVENT"+str(n) for n in range(1,7))

def require(ok,why):
    if not ok:raise ValueError(why)

def extract_free(raw):
    """Use only actual private FREE tokens; no original dialogue returned."""
    result={};current=None
    for line in raw.decode("cp950","strict").splitlines():
        for token in line.split("|"):
            token=token.strip()
            if not token or token.startswith(("#","//",";")):continue
            marker=token.rstrip(":").strip()
            if marker in MARKERS:
                require(current is None and marker not in result,"unexpected marker")
                current=marker
            elif marker=="OVER":
                require(current in result,"section missing FREE");current=None
            elif current and token.startswith("FREE:"):
                require(current not in result,"duplicate FREE")
                result[current]=token.partition(":")[2].strip().encode("ascii","strict")
    require(current is None and tuple(result)==MARKERS,"source FREE extent")
    return result

def source_rows(npc_dir):
    raw=(ROOT/SOURCE).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==SOURCE_BLOB,"source receipt changed")
    root=Path(npc_dir).resolve();out=[]
    for row in json.loads(raw)["source_village_scripts"]:
        p=(root/row["original_source_script_file"]).resolve()
        require(p.is_relative_to(root),"private root escape")
        data=p.read_bytes();require(sha256(data).hexdigest()==row["original_source_script_sha256"],"private script changed")
        out.append((row,extract_free(data)))
    require(len(out)==4,"exact four script extent")
    return out

def compiled_scope(raw,functions):
    """Bounded symbol/literal inventory to locate the actual new selector and action path."""
    base,pieces=sections(raw)
    literals=locate_literals(raw,base,pieces,keys=(b"NEWWARPMAN",b"TALKEVENT",b"TRANS",b"PET",b"DelItem",b"AddGold",b"AddExps",b"DelPet"))
    scopes=[]
    for f in functions:
        name=f["symbol"]
        if not re.search(r"warpman|NPC_Action.*(?:Check|Item|Gold|Exp|Pet)|Action_RunDoEventAction",name,re.I):continue
        ins=f["instructions"]
        if not ins:continue
        refs=Counter();calls=Counter()
        for _,op in ins:
            operands={int(x,16) for x in re.findall(r"(?<![0-9a-fA-F])0x([0-9a-fA-F]+)(?![0-9a-fA-F])",op)}
            for key,hits in literals.items():
                if operands&{v["va"] for v in hits}:refs[key]+=1
            m=re.fullmatch(r"call\s+[0-9a-f]+\s+<([^>]+)>",op,re.I)
            if m and re.search(r"Action|Gold|Exp|Item|Pet|getInt|setInt|GetStrFromStr|WarpMan",m[1],re.I):calls[m[1]]+=1
        scopes.append(dict(symbol=name,entry=f["va"],instructions=len(ins),sha256=sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest(),literal_references=dict(refs),calls=dict(calls)))
    require(0<len(scopes)<=100,"unexpected compiled scope")
    return dict(literal_counts={k:len(v) for k,v in literals.items()},functions=scopes)

def replay(raw,functions,cases,*,field79_enabled=False,pet_enabled=False):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32,UC_HOOK_CODE,UC_PROT_READ,UC_PROT_EXEC,UC_PROT_WRITE
    from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EDX,UC_X86_REG_EDI,UC_X86_REG_EBP,UC_X86_REG_ESP,UC_X86_REG_EIP
    # Reuse the exact previous function identity and caller boundary proof.
    inventory(functions)
    base,pieces=sections(raw);cpu=Uc(UC_ARCH_X86,UC_MODE_32)
    size=max(rva+length for _,rva,length,_,_ in pieces)
    cpu.mem_map(base,(size+4095)&~4095,UC_PROT_READ|UC_PROT_EXEC)
    for _,rva,length,offset,_ in pieces:
        if length:cpu.mem_write(base+rva,raw[offset:offset+length])
    cpu.mem_map(SCRATCH,0x11000,UC_PROT_READ|UC_PROT_WRITE)
    saved=cpu.context_save();state={}
    names={f["va"]:f["symbol"] for f in functions}
    # No generic native function execution: only prior predicates, plus
    # specifically named condition functions. Unknown calls stop at boundary.
    predicate_names=set(PREDICATES)|{f["symbol"] for f in functions if re.fullmatch(r"_NPC_Action(?:Trans|Pet|Rebirth)Check",f["symbol"],re.I)}
    allowed={pc for fn in functions if fn["symbol"] in predicate_names or fn["symbol"]=="_NPC_WarpMan_selectWindow" for pc,_ in fn["instructions"]}
    def string(p):
        require(base<=p<base+size or SCRATCH<=p<FRAME,"unexpected string pointer")
        n=min(2048,(base+size if p<SCRATCH else FRAME)-p)
        data=bytes(cpu.mem_read(p,n));require(b"\0" in data,"unbounded string")
        return data.partition(b"\0")[0]
    def copy(p,value,capacity):
        require(SCRATCH<=p<FRAME and len(value)<capacity and p+len(value)<FRAME,"unexpected buffer")
        cpu.mem_write(p,value+b"\0")
    def stop(reason):
        state["boundary"]=reason;cpu.emu_stop()
    def visit(uc,pc,_size,_user):
        if pc==RETURN:
            state["passed"]=uc.reg_read(UC_X86_REG_EAX);stop("PREDICATE_RETURN");return
        if pc in allowed:return
        sp=uc.reg_read(UC_X86_REG_ESP)
        ret,a,b,c,d,e,f,g=struct.unpack("<8I",uc.mem_read(sp,32))
        require(ret in allowed,"unexpected caller boundary")
        name=names.get(pc,"UNKNOWN")
        if name=="_NPC_Util_GetStrFromStrWithDelim":
            key=string(b).lower()
            if a!=BUF or key!=b"free":stop("UNSUPPORTED_SELECTOR_FIELD");return
            copy(c,state["free"],d);result=c
        elif name=="_getStringFromIndexWithDelim_body":
            delimiter=string(b)
            if delimiter not in (b",",b"&",b"=",b">",b"<",b"-",b"*",b"^",b"!",b"!=") or not 1<=c<=16:
                stop("UNSUPPORTED_TOKEN_PRIMITIVE:"+delimiter.hex()+":"+str(c));return
            parts=string(a).split(delimiter);part=parts[c-1] if c<=len(parts) else None
            copy(d,part or b"",e);result=int(part is not None)
        elif name in ("_strstr","_strchr"):
            offset=string(a).find(string(b) if name=="_strstr" else bytes([b]))
            result=0 if offset<0 else a+offset
        elif name=="_strcmp":
            left,right=string(a),string(b);result=int(left>right)-int(left<right)
        elif name=="_atoi":
            value=string(a)
            if re.fullmatch(rb"[+-]?[0-9]+",value) is None:stop("UNSUPPORTED_ATOI");return
            result=int(value)
        elif name=="_strcpy":
            copy(a,string(b),2048);result=a
        elif name=="_CHAR_getInt":
            if pet_enabled and a-2000 in state["pets"]:
                state["pet_reads"].append([a-2000,b])
                if b not in state["pets"][a-2000]:
                    stop("UNKNOWN_PET_FIELD:"+str(b));return
                result=state["pets"][a-2000][b]
                uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
                uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret)
                return
            require(a==PERSON,"unexpected actor identity")
            state["actor_fields"].append(b)
            if b==79 and field79_enabled:
                # Synthetic differential input, not yet a runtime field binding.
                result=state["field79"]
            elif b in (4,8):
                result=state["level"] if b==8 else state["floor"]
            else:
                stop("UNKNOWN_ACTOR_FIELD:"+str(b));return
        elif name=="_CHAR_getCharPet" and pet_enabled:
            state["pet_slots"].append([a,b])
            if a!=PERSON or not 0<=b<5:
                stop("UNSUPPORTED_PET_SLOT_CALL:"+str(a)+":"+str(b));return
            result=2000+b if b in state["pets"] else -1
        elif name=="__CHAR_setWorkInt":
            # Existing 10202 receipt records this synthetic work-state call
            # (slot 96) before the old selector's predicate-return boundary.
            if c not in (PERSON,NPC) or d!=96:stop("UNKNOWN_WORK_WRITE:"+str(d));return
            state["work"].append([c,d,e if e<0x80000000 else e-0x100000000])
            result=1
        elif name=="__CHAR_getItemIndex":
            require(c==PERSON and d<128,"unexpected inventory slot")
            state["slots"].append(d);result=1000+d if d in state["items"] else -1
        elif name=="__ITEM_CHECKINDEX":
            require(c==0xffffffff or c-1000 in state["items"],"unexpected item handle")
            result=int(c!=0xffffffff)
        elif name=="__ITEM_getInt":
            require(c-1000 in state["items"] and d==0,"unexpected item read")
            result=state["items"][c-1000]
        else:
            stop("UNSUPPORTED_CALL:"+name);return
        uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
        uc.reg_write(UC_X86_REG_ESP,sp+4);uc.reg_write(UC_X86_REG_EIP,ret)
    cpu.hook_add(UC_HOOK_CODE,visit)
    outcomes=[]
    for case in cases:
        require(len(case) in (5,6,7),"unexpected fixture shape")
        label,expr,level,items,floor=case[:5]
        field79=case[5] if len(case)>=6 else 0
        pets=case[6] if len(case)==7 else {}
        require(all(type(k) is int and 0<=k<5 and all(type(i) is int and 0<=i<256 and type(v) is int and 0<=v<=999999 for i,v in fields.items()) for k,fields in pets.items()),"bounded synthetic pet fields")
        require(type(field79) is int and field79 in (0,1),"bounded field79 fixture")
        cpu.context_restore(saved);cpu.mem_write(SCRATCH,bytes(0x11000))
        cpu.mem_write(FRAME-0x3aa4,struct.pack("<I",NPC));cpu.mem_write(FRAME-0x3ab0,struct.pack("<I",FD))
        copy(BUF,b"FREE:"+expr+b"|MONEY:-1|",0x3000)
        for reg,value in ((UC_X86_REG_EDX,0x400),(UC_X86_REG_EDI,PERSON),(UC_X86_REG_EBP,FRAME),(UC_X86_REG_ESP,STACK)):
            cpu.reg_write(reg,value)
        state.clear();state.update(free=expr,level=level,items=items,floor=floor,field79=field79,actor_fields=[],slots=[],work=[],pets=pets,pet_slots=[],pet_reads=[])
        cpu.emu_start(START,0,count=50000)
        require("boundary" in state,"predicate did not terminate")
        if state["boundary"]=="PREDICATE_RETURN":require(state["passed"] in (0,1),"invalid original predicate return")
        row=dict(label=label,boundary=state["boundary"],passed=state.get("passed"),actor_fields=sorted(set(state["actor_fields"])),slot_count=len(state["slots"]),work=state["work"])
        if pet_enabled:row.update(pet_slots=state["pet_slots"],pet_reads=state["pet_reads"])
        outcomes.append(row)
    return outcomes

def pet_frontier(raw,functions,cases):
    # Discover the fields from original predicate reads, not from guessed
    # names. Explore only observed field numbers with bounded numeric fixtures.
    from itertools import product
    empty=[("PET13_EMPTY",b"PET=1-13",20,{},10202,0,{}),
           ("PET292_EMPTY",b"PET=1-292",20,{},10202,0,{})]
    empty_result=replay(raw,functions,empty,field79_enabled=True,pet_enabled=True)
    discovered=set();rounds=[];probes=[]
    for _ in range(4):
        fields=sorted(discovered)
        require(len(fields)<=3,"pet field frontier exceeds bounded scope")
        probes=[(f"PET13:{','.join(map(str,values))}",b"PET=1-13",20,{},10202,0,{0:dict(zip(fields,values))})
                for values in product((0,1,13,292),repeat=len(fields))]
        result=replay(raw,functions,probes,field79_enabled=True,pet_enabled=True)
        newly={int(x["boundary"].split(":")[1]) for x in result if x["boundary"].startswith("UNKNOWN_PET_FIELD:")}
        rounds.append(dict(fields=fields,fixtures=len(result),boundaries=dict(Counter(x["boundary"] for x in result)),
                           examples=[next(x for x in result if x["boundary"]==b) for b in sorted({x["boundary"] for x in result})]))
        if not newly-discovered:break
        discovered|=newly
        if len(discovered)>3:break
    matched=[(case[-1][0],out) for case,out in zip(probes,result,strict=True) if out["boundary"]=="PREDICATE_RETURN" and out["passed"]==1]
    direct=[];stages=[]
    if matched:
        for target in (13,292):
            candidates=[(f"PET{target}:{','.join(map(str,values))}",f"PET=1-{target}".encode(),20,{},10202,0,{0:dict(zip(fields,values))})
                        for values in product((0,1,13,292),repeat=len(fields))]
            answers=replay(raw,functions,candidates,field79_enabled=True,pet_enabled=True)
            positive=[case[-1][0] for case,out in zip(candidates,answers,strict=True) if out["boundary"]=="PREDICATE_RETURN" and out["passed"]==1]
            direct.append(dict(target=target,positive_maps=positive,counts=[dict(boundary=k[0],passed=k[1],count=v) for k,v in Counter((x["boundary"],x["passed"]) for x in answers).items()]))
            if positive:
                chosen=positive[0]
                selected=[(label+":PET"+str(target),expr,level,bag,floor,0,{0:chosen}) for label,expr,level,bag,floor in cases if not bag and f"PET=1-{target}".encode() in expr]
                stages.extend(replay(raw,functions,selected,field79_enabled=True,pet_enabled=True))
    return dict(empty=empty_result,discovery_rounds=rounds,observed_fields=sorted(discovered),direct=direct,
                stage_fixtures=len(stages),stage_counts=[dict(boundary=k[0],passed=k[1],count=v) for k,v in Counter((x["boundary"],x["passed"]) for x in stages).items()],
                stage_examples=[next(x for x in stages if (x["boundary"],x["passed"])==k) for k in {(x["boundary"],x["passed"]) for x in stages}])

def audit(exe,npc):
    raw=Path(exe).read_bytes()
    require((len(raw),sha256(raw).hexdigest())==(EXE_BYTES,EXE_EXPECTED_SHA),"exact original PE required")
    functions=parse_disassembly(subprocess.check_output(["objdump","-d","-Mintel","--no-show-raw-insn",str(exe)],text=True,errors="replace",timeout=60))
    static=compiled_scope(raw,functions)
    # Known LV control before any courier-specific interpretation.
    controls=[("LV_POSITIVE",b"LV>29",30,{},10202),("LV_NEGATIVE",b"LV>29",29,{},10202)]
    observed=replay(raw,functions,controls)
    require([(x["boundary"],x["passed"]) for x in observed]==[("PREDICATE_RETURN",1),("PREDICATE_RETURN",0)],
            "original predicate controls failed: "+json.dumps(observed,sort_keys=True))
    cases=[]
    for i,(row,free) in enumerate(source_rows(npc)):
        floor=row["linked_CREATE_floor_ids"][0]
        for stage in row["source_quest_stages"]:
            n=stage["talkevent"];lo,hi=stage["source_level_literal_range"]
            item=stage.get("source_required_ITEM");bag={9:item} if item is not None else {}
            expr=free["TALKEVENT"+str(n)]
            for level in range(lo,hi+1):
                cases.append((f"S{i+1}:E{n}:L{level}",expr,level,bag,floor))
    require(len(cases)==116,"native fixture extent")
    outcomes=replay(raw,functions,cases)
    summary=Counter((x["boundary"],x["passed"]) for x in outcomes)
    # First reproduce the old boundary unchanged. Then vary the one new field.
    require(summary==Counter({("UNKNOWN_ACTOR_FIELD:79",None):116}),"accepted unknown field frontier drift")
    trans=[x for x in static["functions"] if x["symbol"]=="_NPC_ActionCheckTrans"]
    require(len(trans)==1 and trans[0]["sha256"]=="e4df029bdf45ff7b5bdc7120d4ef337e68caced047e11f9e5341b7c21871026b"
            and trans[0]["calls"]=={"_CHAR_getInt":1},"original CheckTrans fingerprint")
    # The actual predicate uses FreeIfCheck, not necessarily CheckTrans itself.
    # These exact controls distinguish TRANS from LV and other actor fields.
    field_controls=[("TRANS_EQ0_F0",b"TRANS=0",1,{},10202,0),
                    ("TRANS_EQ0_F1",b"TRANS=0",1,{},10202,1),
                    ("TRANS_EQ1_F0",b"TRANS=1",1,{},10202,0),
                    ("TRANS_EQ1_F1",b"TRANS=1",1,{},10202,1)]
    field_observed=replay(raw,functions,field_controls,field79_enabled=True)
    require([(x["boundary"],x["passed"]) for x in field_observed]==[
        ("PREDICATE_RETURN",1),("PREDICATE_RETURN",0),("PREDICATE_RETURN",0),("PREDICATE_RETURN",1)],
        "field79 differential controls failed: "+json.dumps(field_observed,sort_keys=True))
    require(all(x["actor_fields"]==[79] for x in field_observed),"unexpected TRANS actor field")
    varied=[]
    for label,expr,level,bag,floor in cases:
        varied.extend([(label+":F0",expr,level,bag,floor,0),(label+":F1",expr,level,bag,floor,1)])
        if bag:
            varied.append((label+":EMPTY",expr,level,{},floor,0))
            varied.append((label+":WRONG",expr,level,{9:999999},floor,0))
    measured=replay(raw,functions,varied,field79_enabled=True)
    groups=Counter((x["label"].rsplit(":",1)[1],x["boundary"],x["passed"]) for x in measured)
    require(len(measured)==384,"differential fixture extent")
    require(groups==Counter({("F0","PREDICATE_RETURN",1):76,("F1","PREDICATE_RETURN",0):116,
                             ("EMPTY","PREDICATE_RETURN",0):76,("WRONG","PREDICATE_RETURN",0):76,
                             ("F0","UNSUPPORTED_CALL:_CHAR_getCharPet",None):40}),"accepted differential frontier changed")
    pet=pet_frontier(raw,functions,cases)
    return dict(schema="stoneage.quest.courier.native-predicate-boundary.r3",compiled_scope=static,controls=observed,pet_frontier=pet,
                field79_controls=field_observed,differential_fixtures=len(measured),
                differential_counts=[dict(variant=k[0],boundary=k[1],passed=k[2],count=v) for k,v in sorted(groups.items(),key=lambda x:str(x[0]))],
                differential_examples=[next(x for x in measured if (x["label"].rsplit(":",1)[1],x["boundary"],x["passed"])==k) for k in groups],
                fixtures=len(outcomes),boundary_counts=[dict(boundary=k[0],passed=k[1],count=v) for k,v in sorted(summary.items(),key=lambda x:str(x[0]))],
                actor_fields=sorted({f for x in outcomes for f in x["actor_fields"]}),
                examples=[next(x for x in outcomes if (x["boundary"],x["passed"])==k) for k in summary],
                actual_new_warpman_selector=False,pet_semantics_verified=False,actions_executed=False,save_modified=False,original_source_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--exe",type=Path,required=True);p.add_argument("--npc-dir",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.exe,a.npc_dir),sort_keys=True))
