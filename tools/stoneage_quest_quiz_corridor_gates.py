"""Exact source corridor gates and original FREE selector controls.

Separate the five external voucher ingress gates, three exits, three
internal cleanup gates and three event-dependent 812 paths. Only the
eleven simple gates run their native FREE selector in a scratch CPU.
No deletion, confirmation, coordinate validation, warp, or real actor.
Do not infer an exit destination from its source floor number.
"""
from pathlib import Path
from hashlib import sha256
import re
import struct

from tools.stoneage_map_world_10202_gate_replay import (
    NPC, PERSON, FD, START, RETURN, SCRATCH, FRAME, STACK, BUF,
)
from tools.stoneage_map_world_10202_predicate import (
    PASS, SELECT, PREDICATES, inventory, require, EXE_BYTES, EXE_EXPECTED_SHA,
)
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_transport_usage_probe import merge_file

INDEX="STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
INDEX_BLOB="a088b61a3212f7049e7793f587123ffb29bebad7"
CREATE="genout/quiz.create"
CREATE_PIN=(26005,"337b3d1997cf2407b10ece9722cf45e92e495af332c88839aa2b749a980ba7e1")
SPECIAL="LV>0&ENDEV=44&NOWEV=47&ITEM=2753,LV>0&ENDEV=44&NOWEV=47&ITEM=2759"
CLEAN="2751,2752,2754"
A_FLOORS=list(range(800,811))
# Retain the original odd final 810 in the B return-floor list.
B_FLOORS=[*range(820,830),810]
C_FLOORS=list(range(840,851))
# order: exact CREATE ordinal, source point, graphic, byte length,
# source SHA, kind, target, FREE, literal DelItem, original Floor list.
SPECS=(
 (12,(811,30,20),16202,755,"1423d6b5edfd53062a8cec5c9a63c0c22b059ad721cdbb022f12eefe10233f75","entrance",(800,14,26),"LV>29&LV<50&ITEM=2755","2755*1",A_FLOORS),
 (13,(811,28,20),16202,755,"52535980470856d009d9545677aa13fdc3eec8aa9c9f5d010dfa34a440abd778","entrance",(820,14,26),"LV>49&LV<70&ITEM=2756","2756*1",B_FLOORS),
 (14,(811,32,15),16206,202,"94aa6bfe9a796b22b0921266793bef64dd08448dcf2259b0b121a000596b3402","cleanup",(811,34,15),"LV>0",CLEAN,None),
 (16,(810,28,13),16011,278,"3f4d619f4193cc66e6fd90b76bded1d5da292eba53d77c9a4371abfbd6eb61b2","event_held",(812,29,20),SPECIAL,None,None),
 (17,(810,33,17),16009,207,"1d1cd0a971c956d1934655f6b83d19c432e46c12bb2fc51e0d470b7cd940f68d","exit",(811,32,26),"LV>0",CLEAN,None),
 (73,(831,30,20),16202,753,"adbf4b37d47fecb3f61aed05b5104736706f2b6a4efaf22b4e7eb22536a27330","entrance",(800,14,26),"LV>29&LV<50&ITEM=2755","2755*1",A_FLOORS),
 (74,(831,28,20),16202,753,"58e915eaba9d2e0c5aed5c943e3969de0805dd01292edfbecfe305deba8a6335","entrance",(820,14,26),"LV>49&LV<70&ITEM=2756","2756*1",B_FLOORS),
 (75,(831,32,15),16206,202,"94aa6bfe9a796b22b0921266793bef64dd08448dcf2259b0b121a000596b3402","cleanup",(811,34,15),"LV>0",CLEAN,None),
 (77,(830,28,13),16011,278,"3f4d619f4193cc66e6fd90b76bded1d5da292eba53d77c9a4371abfbd6eb61b2","event_held",(812,29,20),SPECIAL,None,None),
 (78,(830,33,17),16009,195,"66a2671a10de906580250f699658d3554b163a3f81fa065198de64542279db4a","exit",(811,32,26),"LV>0",CLEAN,None),
 (134,(851,29,20),16202,749,"134be1c82b042cab7108d1be1893be8f082d7b8a28de8fd3e4e593054b4da6c6","entrance",(840,14,26),"LV>69&ITEM=2757","2757*1",C_FLOORS),
 (135,(851,32,15),16206,202,"3669158d6399a76bf50e2c552d832d99f4b7194ee57879f30228526678bda8df","cleanup",(851,34,15),"LV>0",CLEAN,None),
 (137,(850,28,13),16011,278,"3f4d619f4193cc66e6fd90b76bded1d5da292eba53d77c9a4371abfbd6eb61b2","event_held",(812,29,20),SPECIAL,None,None),
 (138,(850,33,17),16009,195,"fff06dc0077b19b4cd0c977c95ef28eb3c362b644ef3a76d99ef6481b11a8f7f","exit",(851,32,26),"LV>0",CLEAN,None),
)
CONTROLS={b"warp",b"floor",b"free",b"money",b"delitem",b"getitem",b"additem",
          b"delstone",b"getstone",b"endsflg",b"endsetflg",b"cleanflg",b"pet",b"delpet",b"getpet"}


def config(spec):
    i,pos,g,n,h,kind,target,free,delete,floors=spec
    return dict(key=[CREATE,i],position=list(pos),graphic=g,source_sha256=h,
                source_bytes=n,path="genout/wpm_{}_{}_{}".format(*pos),
                kind=kind,target=list(target),free=free,money=-1,
                delitem=delete,floor_list=floors)


def check_fields(raw,c):
    fields={}
    for line in raw.splitlines():
        k,sep,v=line.partition(b":")
        k=k.lower()
        if sep and k in CONTROLS:
            require(k not in fields,"duplicate numeric gate field")
            fields[k]=v.strip()
    expected={b"warp":",".join(map(str,c["target"])).encode("ascii"),
              b"free":c["free"].encode("ascii"),b"money":b"-1"}
    if c["delitem"] is not None:expected[b"delitem"]=c["delitem"].encode("ascii")
    if c["floor_list"] is not None:expected[b"floor"]=",".join(map(str,c["floor_list"])).encode("ascii")
    require(fields==expected,"different original gate numeric fields")


# Keep this separately bound exit out of the archived 14-gate population.
EXIT_812=(0,(812,29,28),16003,203,"cf2807c12d693903754d0383265794ca07fc54813f9e8eaeca58d93f875788c3",
          "exit",(811,32,26),"LV>0",CLEAN,None)


def _sources(root,specs):
    root=Path(root).resolve()
    doc=_load(INDEX,INDEX_BLOB)
    files={r[0]:tuple(r[1:3]) for r in doc["source_files"]}
    create=checked(root,"data/npc/"+CREATE,CREATE_PIN)
    require(files[CREATE]==CREATE_PIN,"different original corridor CREATE")
    source={(r[0],r[1]):r for r in doc["create_rows"]}
    out=[]
    for spec in specs:
        c=config(spec)
        r=source[tuple(c["key"])]
        pin=(c["source_bytes"],c["source_sha256"])
        require(files[c["path"]]==pin
                and sha256(create[r[2]:r[3]]).hexdigest()==r[4]
                and r[5]==c["position"][0] and r[7]==c["position"][1:]*2
                and r[6]==c["graphic"] and r[11]=="npcgen_warpman"
                and r[15]==[[c["path"],"EXACT_SAME_NPC_SUBTREE_PATH",pin[1]]],
                "different exact gate owner")
        raw=checked(root,"data/npc/"+c["path"],pin)
        check_fields(raw,c)
        c["create_sha256"]=r[4]
        script=merge_file(root/"data/npc"/c["path"])
        require(0<len(script)<4096 and b"\0" not in script,"different gate script extent")
        out.append((c,script))
    return out


def terminal_source(root):
    row,=_sources(root,(EXIT_812,))
    return row


def sources(root):
    out=_sources(root,SPECS)
    require(len(out)==14 and len({tuple(c["key"]) for c,_ in out})==14,
            "different corridor gate population")
    return out


def expected(c,level,bag):
    require(c["kind"]!="event_held","event-dependent gate intentionally held")
    if c["kind"]!="entrance":return int(level>0)
    ticket=int(c["delitem"].split("*")[0])
    lower,upper={2755:(30,49),2756:(50,69),2757:(70,None)}[ticket]
    return int(level>=lower and (upper is None or level<=upper)
               and any(5<=k<=19 and v==ticket for k,v in bag.items()))


def cases(c):
    if c["kind"]!="entrance":
        require(c["kind"] in ("exit","cleanup"),"event-dependent gate held")
        rows=[("zero",0,{}),("empty",1,{}),("mixed",99,{5:2751,7:2752,13:2754,19:2751})]
    else:
        ticket=int(c["delitem"].split("*")[0])
        lower,upper={2755:(30,49),2756:(50,69),2757:(70,99)}[ticket]
        rows=[("below",lower-1,{5:ticket}),("lower",lower,{5:ticket}),
              ("upper_control",upper,{5:ticket}),("above_control",upper+1,{5:ticket}),
              ("missing",lower,{}),("wrong",lower,{5:2752}),("equipment_only",lower,{4:ticket}),
              ("tail",lower,{19:ticket}),("duplicate",lower,{6:ticket,19:ticket}),
              ("mixed",lower,{5:2752,6:ticket,19:2751}),
              ("full",lower,{**{i:2752 for i in range(5,20)},19:ticket})]
    return [(tag,lv,bag,expected(c,lv,bag)) for tag,lv,bag in rows]


def verify_cases(c,rows):
    controls=cases(c)
    if len(rows)!=len(controls):return False
    for row,(tag,lv,bag,want) in zip(rows,controls,strict=True):
        if not (row["case"]==tag and row["level"]==lv and row["status"]=="returned"
                and row.get("result")==want
                and row["items"]==[[k,v] for k,v in sorted(bag.items())]
                and row["fields"]==["free"] and PASS in row["visited"]
                and row["work"]==[[PERSON,96,want]]
                and row["actor_reads"] and set(row["actor_reads"])=={8}
                and all(5<=s<=19 for s in row["slots"])
                and all(s in bag and 5<=s<=19 for s in row["item_reads"])):
            return False
        if c["kind"]!="entrance" and (row["slots"] or row["item_reads"]):return False
    return True


def replay(raw, funcs, script, config):
    from unicorn import (Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE,
                         UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE)
    from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EDX, UC_X86_REG_EDI,
                                   UC_X86_REG_EBP, UC_X86_REG_ESP, UC_X86_REG_EIP)
    records = inventory(funcs)
    fields = key_fields(script)
    free=config["free"].encode("ascii")
    target=",".join(map(str,config["target"])).encode("ascii")
    require(fields.get(b"free")==[free] and fields.get(b"warp")==[target]
            and fields.get(b"money")==[b"-1"],"different original gate")
    base, parts = sections(raw)
    size = max(rva+n for _,rva,n,_,_ in parts)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(base, (size+4095)&~4095, UC_PROT_READ|UC_PROT_EXEC)
    for _, rva, n, offset, _ in parts:
        if n:
            cpu.mem_write(base+rva, raw[offset:offset+n])
    cpu.mem_map(SCRATCH, 0x11000, UC_PROT_READ|UC_PROT_WRITE)
    context = cpu.context_save()
    names = {f["va"]:f["symbol"] for f in funcs}
    allowed = {pc for f in funcs for pc,_ in f["instructions"]
               if f["symbol"] in PREDICATES or
               (f["symbol"] == SELECT and START <= pc <= RETURN)}
    require({START, RETURN} <= allowed, "selector frame boundary drift")
    state = {}

    def string(p):
        require(base <= p < base+size or SCRATCH <= p < FRAME, "unexpected string pointer")
        end = base+size if p < SCRATCH else FRAME
        raw_string = bytes(cpu.mem_read(p, min(4096,end-p)))
        require(b"\0" in raw_string, "unbounded string")
        return raw_string.partition(b"\0")[0]

    def copy(p, value, capacity):
        require(SCRATCH <= p < FRAME and len(value) < capacity and p+len(value) < FRAME,
                "scratch copy extent")
        cpu.mem_write(p,value+b"\0")

    def check_write(uc, access, address, count, value, user):
        require(SCRATCH <= address and address+count <= SCRATCH+0x11000,
                "write outside synthetic memory")

    def visit(uc,pc,size,user):
        if pc == RETURN:
            state["result"] = uc.reg_read(UC_X86_REG_EAX)
            uc.emu_stop()
            return
        name = names.get(pc)
        if name:state["last"]=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        if pc in allowed:
            if name in PREDICATES:
                state["visited"].append(name)
            return
        sp=uc.reg_read(UC_X86_REG_ESP)
        ret,a,b,c,d,e,f,g = struct.unpack("<8I",uc.mem_read(sp,32))
        require(ret in allowed, "unexpected predicate call")
        if name == "_NPC_Util_GetStrFromStrWithDelim":
            key=string(b).lower()
            require(a==BUF and key==b"free", "outside FREE field")
            state["fields"].append("free")
            copy(c,free,d)
            result=c
        elif name == "_getStringFromIndexWithDelim_body":
            sep=string(b)
            require(sep in (b",",b"&",b"=",b">",b"<") and 1<=c<=4,
                    "unexpected predicate token")
            tokens=string(a).split(sep)
            part=tokens[c-1] if c<=len(tokens) else None
            copy(d,part or b"",e)
            result=int(part is not None)
        elif name in ("_strstr","_strchr"):
            i=string(a).find(string(b) if name=="_strstr" else bytes([b]))
            result=0 if i<0 else a+i
        elif name == "_strcmp":
            left,right=string(a),string(b)
            result=int(left>right)-int(left<right)
        elif name == "_atoi":
            result=int(string(a))
        elif name == "_strcpy":
            copy(a,string(b),1024)
            result=a
        elif name == "__CHAR_setWorkInt":
            # Previous exact PC 10202 selector observations established
            # the FREE result field 96 on the synthetic player. No other
            # work fields or any live mutation are admitted here.
            require(c==PERSON and d==96 and e in (0,1) and not state["work"],
                    "unexpected FREE result work write")
            state["work"].append([c,d,e])
            result=1
        elif name == "_CHAR_getInt":
            require(a==PERSON and b==8,"different source level read")
            state["actor_reads"].append(b)
            result=state["level"]
        elif name == "__CHAR_getItemIndex":
            require(c==PERSON and 0<=d<20, "unexpected synthetic actor or slot")
            state["slots"].append(d)
            result=1000+d if d in state["bag"] else -1
        elif name == "__ITEM_CHECKINDEX":
            require(c==0xffffffff or c-1000 in state["bag"], "unexpected item handle")
            result=int(c!=0xffffffff)
        elif name == "__ITEM_getInt":
            require(c-1000 in state["bag"] and d==0, "unexpected item field")
            state["item_reads"].append(c-1000)
            result=state["bag"][c-1000]
        else:
            raise ValueError("unqualified original corridor predicate call")
        uc.reg_write(UC_X86_REG_EAX,result&0xffffffff)
        uc.reg_write(UC_X86_REG_ESP,sp+4)
        uc.reg_write(UC_X86_REG_EIP,ret)

    cpu.hook_add(UC_HOOK_MEM_WRITE,check_write)
    cpu.hook_add(UC_HOOK_CODE,visit)

    def sample(label,level,bag):
        cpu.context_restore(context)
        cpu.mem_write(SCRATCH,bytes(0x11000))
        cpu.mem_write(FRAME-0x3aa4,struct.pack("<I",NPC))
        cpu.mem_write(FRAME-0x3ab0,struct.pack("<I",FD))
        copy(BUF,script,0x3000)
        for reg,value in ((UC_X86_REG_EDX,0x400),(UC_X86_REG_EDI,PERSON),
                          (UC_X86_REG_EBP,FRAME),(UC_X86_REG_ESP,STACK)):
            cpu.reg_write(reg,value)
        state.clear()
        state.update(bag=bag,level=level,fields=[],visited=[],slots=[],item_reads=[],
                     work=[],actor_reads=[],last=SELECT)
        try:
            from unicorn import UcError
            cpu.emu_start(START,0,count=100000)
            require(state.get("result") in (0,1),"original FREE did not return")
            status="returned"
        except (ValueError,UnicodeError,UcError):
            status="unmeasured:"+state["last"]
        return dict(case=label,items=[[k,v] for k,v in sorted(bag.items())],status=status,
                    **{k:v for k,v in state.items() if k not in ("bag","last")})

    controls=list(cases(config))
    rows=[sample(label,level,bag) for label,level,bag,_ in controls]
    require(rows==[sample(label,level,bag) for label,level,bag,_ in controls],
            "predicate replay drift")
    return dict(rows=rows,verified=verify_cases(config,rows),
                fingerprints={k:records[k]["sha256"] for k in sorted(PREDICATES)},
                selector_sha256=records[SELECT]["sha256"])


ISSUER_ARCHIVE="STONEAGE-QUEST-QUIZ-EXTERNAL-TICKET-CALLBACKS-20261231.json"
ISSUER_BLOB="95b517e2d9fa332aab523f44ee5d264582cd3c75"


def accepted_issuer():
    from tools import stoneage_quest_quiz_admission_ticket as issuer
    r=_load(ISSUER_ARCHIVE,ISSUER_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o["verified"] and not o["mismatches"] and issuer.verify(o["rows"])
            and o==dict(issuer.diagnostic(),verified=True,mismatches=[])
            and o["carrier_sha256"]==EXE_EXPECTED_SHA
            and not any(o[k] for k in ("actual_ticket_issued","actual_currency_debited",
                "actual_network","actual_warp","production_handler_enabled","player_save_modified",
                "private_text_exported")),"different accepted original issuer receipt")
    return o


def private_check(root,issuer):
    require(issuer==accepted_issuer(),"different accepted original issuer replay")
    root=Path(root).resolve()
    raw=checked(root,"gmsv.exe",(EXE_BYTES,EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    configs,observations=[],[]
    for c,script in sources(root):
        configs.append(c)
        if c["kind"]=="event_held":continue
        result=replay(raw,funcs,script,c)
        observations.append(dict(key=c["key"],source_sha256=c["source_sha256"],**result))
    counts={kind:sum(c["kind"]==kind for c in configs) for kind in ("entrance","exit","cleanup","event_held")}
    return dict(verified=counts==dict(entrance=5,exit=3,cleanup=3,event_held=3)
                and len(observations)==11 and sum(len(r["rows"]) for r in observations)==73
                and all(r["verified"] for r in observations),
                carrier_sha256=EXE_EXPECTED_SHA,configurations=configs,counts=counts,
                observations=observations,controls=sum(len(r["rows"]) for r in observations),
                synthetic_actor=True,synthetic_inventory=True,original_free_selector_executed=True,
                confirmation_callback_executed=False,actual_ticket_consumed=False,
                actual_transfer_executed=False,actual_currency_debited=False,
                event_gate_executed=False,production_handler_enabled=False,player_save_modified=False,
                private_text_exported=False)
