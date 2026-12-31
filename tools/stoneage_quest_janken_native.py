"""Exact nine original Janken owners and original helper observations.

Do not activate a live handler, infer an admission callback from isolated
entry helpers, or reproduce the descendant missing-ticket fallthrough as
modern behavior. All inventory services are bounded scratch replacements.
The original binary SHA is the authority; only named helper bodies and
pure string parsers execute. Unknown native calls fail closed.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_station_three_five_native as native
from tools import stoneage_quest_quiz_entry_threshold as quiz
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,NPC,PERSON,RAM,SIZE,STACK,Probe,digest,symbols

HISTORY="STONEAGE-INTEGRATION81-JANKEN-NINE-ORIGINAL-PARTIAL-2D-SOURCE-R1.json"
HISTORY_BLOB="a316d16cf7de2aad769368ad5f3dcfe51de531ff"
NPC_INDEX="STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
NPC_BLOB="a088b61a3212f7049e7793f587123ffb29bebad7"
COLLISION="STONEAGE-MAP-WORLD-QUIZ-JANKEN-AND-20301-COLLISION-20261218.json"
CREATE="genout/janken.create"
CREATE_PIN=(1619,"1514521d52ebb2db139bf51e32e835b24db9b05187b54817497257afea6dce24")
FLOORS=(802,804,807,822,824,827,842,844,847)
TICKET=2751
OPERAND=b"2751*1"
KEYS={b"MainMsg",b"EntryItem",b"NoItem",b"WinWarp",b"LoseWarp"}
CHECK="_NPC_JankenEntryItemCheck"
DELETE="_NPC_JankenEntryItemDel"
WARP="_NPC_WarpPointGet"
ENTRIES=frozenset((CHECK,DELETE,WARP))
TEXT=RAM+35000
OUT=RAM+36000
PIXEL_RECEIPT="STONEAGE-QUEST-QUIZ-FROZEN-PIXEL-20261231.json"
PIXEL_BLOB="c98f0d8990242c168babc6754dbdcbcfce48c925"


def accepted_pixel():
    r=_load(PIXEL_RECEIPT,PIXEL_BLOB)
    o=r["observation"];p=o["pixel_proof"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==6
            and o["verified"] and o["frozen"] and o["pixel_viewport_rendered"]
            and o["rounds"]==len(o["rows"])==44 and o["answers"]==398
            and o["reward_credits"]==4 and o["position_changes"]==36
            and o["temporary_save_readbacks"]==44
            and p["positions"]==len(p["rows"])==len(o["verified_pixel_positions"])==61
            and p["map_floors"]==28 and p["source_images"]==50
            and p["prior_map09_images"]==45 and p["strict_gap_images"]==5
            and p["independent_composition_matched"]==61
            and p["local_812_frames_matched"]==4 and p["production_renderer"]
            and p["restricted_test_source"] and p["player_marker_only"]
            and not any(o[k] for k in ("natural_route_verified","natural_ticket_obtained",
                         "player_save_modified","raw_published","question_text_exported"))
            and not any(p[k] for k in ("original_renderer","full_owner_pack_verified","raw_published")),
            "different accepted frozen quiz view receipt")
    return o


def fields(raw):
    result={}
    for line in raw.splitlines():
        if not line or line.startswith(b"#"):continue
        key,sep,value=line.partition(b":")
        require(sep and key in KEYS and key not in result and value and b"\0" not in value,
                "different original Janken field")
        result[key]=value
    require(set(result)==KEYS and result[b"EntryItem"]==OPERAND,"different Janken field set")
    for k in (b"MainMsg",b"NoItem"):
        result[k].decode("cp950","strict")
    return result


def warp(value):
    require(re.fullmatch(rb"[0-9]+,[0-9]+,[0-9]+",value) is not None,"different original warp literal")
    return list(map(int,value.split(b",")))


def sources(root):
    original=_load(HISTORY,HISTORY_BLOB)["janken_original_source_records"]
    index=_load(NPC_INDEX,NPC_BLOB)
    cfile,=[r for r in index["source_files"] if r[0]==CREATE]
    require(tuple(cfile[1:3])==CREATE_PIN,"different original create identity")
    create=checked(root,"data/npc/"+CREATE,CREATE_PIN)
    rows=[r for r in index["create_rows"] if r[0]==CREATE]
    require(len(rows)==len(original)==9 and [r[5] for r in rows]==list(FLOORS),
            "different original Janken owner population")
    out=[]
    for i,(r,h) in enumerate(zip(rows,original,strict=True)):
        floor=r[5]
        path=f"genout/jan_{floor}_{r[7][0]}_{r[7][1]}"
        require(r[1]==i and h["source_index"]==i+1 and
                (r[2],r[3],r[4])==(h["source_offset_start"],h["source_offset_end_exclusive"],
                                   h["source_block_sha256"])
                and sha256(create[r[2]:r[3]]).hexdigest()==r[4]
                and floor==h["floor"] and r[7]==h["borncorner"]
                and r[6]==h["graphicname"] and r[11]=="npcgen_janken"
                and r[15]==[[path,"EXACT_SAME_NPC_SUBTREE_PATH",h["parameter_sha256"]]]
                and h["npc_parameter_path"]=="npc/"+path and h["entry_item_literal"]=="2751*1"
                and not h["has_win_item"] and not h["has_lose_item"],
                "different original Janken owner/argument")
        raw=checked(root,"data/npc/"+path,(h["parameter_bytes"],h["parameter_sha256"]))
        f=fields(raw)
        win,lose=warp(f[b"WinWarp"]),warp(f[b"LoseWarp"])
        require((win,lose)==(h["winwarp"],h["losewarp"]),"different exact source targets")
        script=b"|".join(raw.splitlines())
        require(len(script)<1024 and b"\0" not in script,"unqualified original argument extent")
        out.append((dict(floor=floor,ordinal=i,path=path,source_sha256=h["parameter_sha256"],
                    create_sha256=r[4],position=[floor,*r[7][:2]],graphic=r[6],entry_item=TICKET,
                    quantity=1,win=win,lose=lose,has_win_item=False,has_lose_item=False),script,f))
    return out


def cases():
    return (("missing",{},False),("wrong",{5:2752},False),
            ("first",{5:TICKET},False),("tail",{19:TICKET},False),
            ("equipped_zero",{0:TICKET},False),("equipped_four",{4:TICKET},False),
            ("duplicate",{6:TICKET,18:TICKET},False),
            ("mixed",{4:TICKET,5:TICKET},False),
            ("full",{**{i:2752 for i in range(20)},19:TICKET},False),
            ("service_failure",{5:TICKET},True))


def screen(funcs):
    selected=[f for f in funcs if "janken" in f["symbol"].lower()
              or "jnaken" in f["symbol"].lower() or f["symbol"]==WARP]
    require(len({f["symbol"] for f in selected})==len(selected),"ambiguous native Janken symbol")
    rows=[]
    for f in selected:
        calls=Counter()
        for _,op in f["instructions"]:
            hit=re.search(r"<([^>]+)>$",op)
            if hit and op.startswith(("call","jmp")):calls[hit[1]]+=1
        rows.append(dict(symbol=f["symbol"],va=f["va"],instructions_count=len(f["instructions"]),
            instruction_sha256=digest(f["instructions"]),direct_targets=dict(sorted(calls.items()))))
    return sorted(rows,key=lambda r:r["va"])


class _Helpers(quiz._Quiz):
    def __init__(self,raw,funcs):
        by={f["symbol"]:f for f in funcs}
        self.native_functions=(ENTRIES|native.PURE)&set(by)
        require(ENTRIES<=self.native_functions,"missing original named Janken helpers")
        # The binary SHA pins every body; record hashes and call-site scope
        # independently for later comparisons, no instruction text leaves.
        self.direct={}
        for name in self.native_functions:
            ins=by[name]["instructions"]
            for i,(_,op) in enumerate(ins[:-1]):
                hit=re.search(r"<([^>]+)>$",op)
                if hit and op.startswith("call"):
                    self.direct.setdefault(hit[1],set()).add(ins[i+1][0])
        Probe.__init__(self,raw,funcs)
        from unicorn import UC_HOOK_MEM_WRITE
        def check(cpu,access,address,size,value,user):
            require(RAM<=address and address+size<=RAM+SIZE,"Janken write outside scratch")
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,check)

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if pc in self.allowed or name in native.STUBS or name in (
                "__CHAR_getItemIndex","__ITEM_CHECKINDEX","__ITEM_getInt"):
            return quiz._Quiz.visit(self,cpu,pc,size,user)
        self.last=name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown_symbol"
        sp=cpu.reg_read(self.sp)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(sp,24))
        require(ret in self.direct.get(name,()),"unqualified original Janken external caller")
        value=0
        if name=="__CHAR_DelItem":
            require(self.active==DELETE and c==PERSON and d in self.slots
                    and self.items[self.slots[d]][0]==TICKET and not self.deletion_requests,
                    "unexpected Janken deletion service")
            self.deletion_requests.append(d)
            if not self.fault:
                self.removed.append(d);del self.slots[d];value=1
        elif name=="_CHAR_getInt":
            require(self.active==DELETE and a==PERSON and b in (4,5,6),"unqualified actor log")
            value={4:802,5:29,6:20}[b]
        elif name in ("__CHAR_getChar","_CHAR_getChar","__ITEM_getChar","_ITEM_getChar"):
            index,key=(c,d) if name.startswith("__") else (a,b)
            require(self.active==DELETE and 0<=key<1024 and
                    (index==PERSON if "CHAR" in name else index in self.items),"unqualified text log")
            value=TEXT
        elif name=="_LogItem":
            require(self.active==DELETE and self.log_calls==0,"unexpected Janken log")
            self.log_calls+=1
        elif name=="_NPC_Util_GetArgStr":
            require(self.active==WARP and a==NPC and len(self.script)<c,
                    "unexpected Janken source read")
            self.write(b,self.script+b"\0");value=b
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            key=self.string(b)
            require(self.active==WARP and self.string(a)==self.script and
                    key==self.warp_key and not self.field_reads and 0<d<=32768,
                    "unqualified original warp field")
            data=self.fields[key]
            require(len(data)<d,"different warp field extent")
            self.field_reads.append(key.decode("ascii"))
            self.write(c,data+b"\0");value=c
        else:
            raise native._Boundary(self.last)
        cpu.reg_write(self.ax,value&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def begin(self,name,bag,script=b"",fault=False):
        self.reset(script,{i:(v,0) for i,v in bag.items()})
        self.active,self.fault,self.last=name,fault,name
        self.slot_reads,self.item_reads,self.deletion_requests=[],[],[]
        self.log_calls=0
        self.field_reads=[]
        self.write(TEXT,b"isolated\0")
        self.write(RAM+1024,OPERAND+b"\0")
        self.write(OUT,b"\xff"*12)

    def execute(self,name,*args):
        from unicorn import UcError
        try:
            self.invoke(name,*args)
            require(self.boundary=="return","incomplete native helper")
            return "returned"
        except native._Boundary as exc:return "unmeasured_external:"+str(exc)
        except UcError:return "unmeasured_cpu:"+self.last
        except (ValueError,UnicodeError):return "unmeasured_contract:"+self.last

    def inventory(self,name,bag,fault=False):
        self.begin(name,bag,fault=fault)
        status=self.execute(name,PERSON,RAM+1024)
        result=self.cpu.reg_read(self.ax) if status=="returned" else None
        after={i:self.items[h][0] for i,h in self.slots.items()}
        require(not self.added and not self.requested and not self.work and
                after=={k:v for k,v in bag.items() if k not in self.removed},
                "unexpected isolated inventory effect")
        return dict(status=status,result=result,slot_reads=self.slot_reads,
                    item_reads=self.item_reads,requests=self.deletion_requests,
                    removed=self.removed,after=[list(v) for v in sorted(after.items())],log_calls=self.log_calls)

    def destination(self,script,fields,judge):
        self.begin(WARP,{},script=script)
        self.fields=fields
        self.warp_key=(b"WinWarp",b"LoseWarp")[judge]
        status=self.execute(WARP,NPC,PERSON,OUT,OUT+4,OUT+8,judge)
        out=list(struct.unpack("<3i",self.cpu.mem_read(OUT,12)))
        require(not self.removed and not self.work and not self.added and not self.requested,
                "warp helper altered scratch inventory")
        return dict(status=status,fields=self.field_reads,target=out)


def qualify(rows,targets,configs):
    if len(rows)!=10 or len(targets)!=18 or len(configs)!=9:return False
    for row,(case,bag,fault) in zip(rows,cases(),strict=True):
        if row["case"]!=case or row["bag"]!=[list(v) for v in sorted(bag.items())] or row["fault"] is not fault:
            return False
        pred,deletion=row["predicate"],row["deletion"]
        matching=sorted(k for k,v in bag.items() if v==TICKET)
        removed=[] if fault else matching[:1]
        # These are test hypotheses from the fixed descendant common core,
        # not a claim about the unmeasured original callback. Any original
        # difference is recorded and must be reconciled before acceptance.
        if not (pred["status"]==deletion["status"]=="returned" and pred["result"]==int(bool(matching))
                and not pred["requests"] and not pred["removed"] and pred["after"]==row["bag"]
                and deletion["result"]==1 and deletion["requests"]==matching[:1]
                and deletion["removed"]==removed
                and deletion["after"]==[list(v) for v in sorted(bag.items()) if v[0] not in removed]):
            return False
    for r,(c,judge) in zip(targets,[(c,j) for c in configs for j in (0,1)],strict=True):
        field_name=("WinWarp","LoseWarp")[judge]
        if not (r["floor"]==c["floor"] and r["judge"]==judge and
                r["source_sha256"]==c["source_sha256"] and r["status"]=="returned"
                and r["fields"]==[field_name] and r["target"]==c[("win","lose")[judge]]):
            return False
    return True


def private_check(root):
    accepted_pixel()
    root=Path(root).resolve()
    specs=sources(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    symbols_receipt=screen(funcs)
    probe=_Helpers(raw,funcs)
    rows,targets=[],[]
    for label,bag,fault in cases():
        predicate=probe.inventory(CHECK,bag)
        deletion=probe.inventory(DELETE,bag,fault)
        require(predicate==probe.inventory(CHECK,bag) and deletion==probe.inventory(DELETE,bag,fault),
                "nondeterministic isolated Janken helper")
        rows.append(dict(case=label,bag=[list(v) for v in sorted(bag.items())],fault=fault,
                         predicate=predicate,deletion=deletion))
    configs=[r for r,_,_ in specs]
    for row,script,f in specs:
        for judge in (0,1):
            result=probe.destination(script,f,judge)
            require(result==probe.destination(script,f,judge),"nondeterministic original warp tuple")
            targets.append(dict(floor=row["floor"],source_sha256=row["source_sha256"],judge=judge,**result))
    return dict(verified=qualify(rows,targets,configs),carrier_sha256=EXE_EXPECTED_SHA,
                configurations=configs,native_functions=symbols_receipt,inventory_controls=rows,
                destination_controls=targets,synthetic_inventory=True,original_callback_executed=False,
                actual_ticket_consumed=False,actual_warp=False,actual_random_draw=False,
                actual_network=False,production_handler_enabled=False,save_modified=False,
                private_text_exported=False)
