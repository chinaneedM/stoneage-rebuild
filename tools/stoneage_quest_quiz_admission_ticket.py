"""Original outside-corridor ticket issuers and numeric purchase callbacks.

The two exact scripts have four existing CREATE owners. Observe the original
dialogue and price/credit order on a scratch CPU, without exposing original
message text. The original item factory/insertion and purse writes are bounded
substitutes. No actual ticket, player state, route or production activation.
"""
from dataclasses import dataclass,asdict
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_request_probe as request
from tools import stoneage_quest_exchange_remaining_probe as remaining
from tools import stoneage_quest_quiz_ticket_origin as origin
from tools.stoneage_quest_exchange_audit import require,frozen_catalogue
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_handoff_probe import inventory,slots
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,PERSON,symbols

A,B="quiz/uketuke","quiz/uketuke2"
CREATE="quiz/quiz.create"
NPC_INDEX="STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
NPC_BLOB="a088b61a3212f7049e7793f587123ffb29bebad7"
PINS={A:(1482,"54ea4f0ec5650514b25e7ff7bc3143f64867b0465a0244ea37deda5659321e35"),
      B:(1065,"6411691500837aaf6f13d6915836ac58942243788a558de3774cf13c20dcab05"),
      CREATE:(1705,"364951c326a4d4dac81e2d1162ddc06af91ced0b01992a3234d052fabb355eb6")}
# Independent physical source order. A's >=70 MESSAGE masks its paid tiers.
SECTIONS={
 A:(("MESSAGE","LV>69",None,None),("ACCEPT","LV>49",40,2756),
    ("ACCEPT","LV>29",20,2755),("MESSAGE","LV>0",None,None)),
 B:(("ACCEPT","LV>69",40,2757),("MESSAGE","LV>29&LV<70",None,None),
    ("MESSAGE","LV>0",None,None))}
LEVELS=(0,1,29,30,49,50,69,70,99)
PAID=((A,30),(A,50),(B,70))
ITEM_SHA={
    2755:"3348b5bad4774e55ae6e6729e292dda6babd514444d2fd632a2408b8fb17e9f9",
    2756:"7d7c449f379f05fc858a294cdd0b3350897c2f8bb9d14a0efa1ea680f4bef2e3",
    2757:"526bc1b27927d5cc9ebc9b85f3d25c6dbf3f2058f28515b1fd73180976f138e4"}
CONTROL={b"TYPE",b"EVENT",b"DelStone",b"GetItem",b"GetStone",b"DelItem",b"GetPet",
         b"GetRandItem",b"DelPet",b"EndSetFlg",b"CleanFlg",b"NotDel"}
YES,NO=4,8
OFFER=[0,12,235]
FINAL=[0,1,430]
NOTICE=[0,1,231]
MESSAGE=[0,4,231]


def branch(path,level):
    require(path in SECTIONS and type(level) is int and 0<=level<=99,"invalid issuer level")
    if level==0:return -1,None,0
    if path==A:
        return (0,None,0) if level>=70 else (1,2756,40*level) if level>=50 else (
            (2,2755,20*level) if level>=30 else (3,None,0))
    return (0,2757,40*level) if level>=70 else (1,None,0) if level>=30 else (2,None,0)


def source_sections(raw,path):
    seen=[]
    for part in raw.split(b"EventEnd"):
        values={}
        for line in part.splitlines():
            key,sep,value=line.strip().partition(b":")
            if sep and key in CONTROL:
                require(key not in values,"duplicate original ticket control")
                values[key]=value.strip().rstrip(b"|")
        if not values:continue
        require(len(seen)<len(SECTIONS[path]),"too many original issuer sections")
        kind,condition,multiplier,item=SECTIONS[path][len(seen)]
        expected={b"TYPE":kind.encode(),b"EVENT":condition.encode()}
        if item is not None:
            expected.update({b"DelStone":f"LV*{multiplier}".encode(),b"GetItem":str(item).encode()})
        require(values==expected,"different original issuer control fields")
        seen.append(dict(ordinal=len(seen),type=kind,condition=condition,
                         multiplier=multiplier,item=item))
    require(len(seen)==len(SECTIONS[path]),"incomplete original issuer sections")
    return seen


def sources(root):
    root=Path(root).resolve()
    idx=_load(NPC_INDEX,NPC_BLOB)
    pins={r[0]:tuple(r[1:3]) for r in idx["source_files"]}
    require(all(pins[k]==v for k,v in PINS.items()),"different original issuer pins")
    create=checked(root,"data/npc/"+CREATE,PINS[CREATE])
    catalogue=frozen_catalogue()
    owners=[]
    for r in idx["create_rows"]:
        if not any(x[0] in (A,B) for x in r[15]):continue
        path=r[15][0][0]
        require(r[0]==CREATE and r[1] in range(7,11)
                and path==(A if r[1]<9 else B)
                and r[5]==(2020 if path==A else 4020)
                and r[7]==([18,13]*2 if r[1]%2 else [18,11]*2)
                and r[6]==16065 and r[11]=="changeevent"
                and r[15]==[[path,"EXACT_SAME_NPC_SUBTREE_PATH",PINS[path][1]]]
                and sha256(create[r[2]:r[3]]).hexdigest()==r[4],"different issuer CREATE block")
        owners.append(dict(key=[r[0],r[1]],position=[r[5],*r[7][:2]],graphic=r[6],
                           create_sha256=r[4],script=path,source_sha256=PINS[path][1]))
    require(len(owners)==4 and [r["key"][1] for r in owners]==list(range(7,11)),
            "different exact four issuer owners")
    scripts={}
    sections=[]
    for path in (A,B):
        raw=checked(root,"data/npc/"+path,PINS[path])
        actual=source_sections(raw,path)
        for a in actual:
            row,=[r for r in catalogue["source_event_blocks"] if r["script_path"]==path
                  and r["script_block_ordinal"]==a["ordinal"]]
            require(row["source_file_sha"]==PINS[path][1] and row["raw_type"]==a["type"]
                    and row["event_number"]==-1
                    and row["condition_expression_decoded_cp950_UTF8_sha256"]==
                        sha256(a["condition"].encode()).hexdigest()
                    and row["item_numeric_refs"].get("GetItem",[])==([a["item"]] if a["item"] else []),
                    "different source catalogue section")
            sections.append(dict(script=path,source_sha256=PINS[path][1],**a))
    raw,scripts=request.sources(root,(A,B))
    itemset=checked(root,"data/itemset.txt",EXPECTED["data/itemset.txt"])
    from tools.stoneage_preserved_item_shop_r44 import parse_items
    from tools.stoneage_itemset_schema_probe import INDEX
    items,count=parse_items(itemset)
    require(len(items)==count==13252,"different configured item population")
    shard=_load(origin.ITEM_SHARD,origin.ITEM_SHARD_BLOB)
    item_rows=[]
    for item,h in ITEM_SHA.items():
        old,=[r for r in shard["rows"] if r[0]==item]
        _,_,body,cells=items[item]
        require(sha256(body).hexdigest()==h and old[1:8]==[h,h,24314,24314,"500","16","0"]
                and not old[-1] and not any(cells[INDEX[k]] for k in ("initfunc","upinums","campile"))
                and {k:int(cells[INDEX[k]]) for k in ("id","imagenumber","type","level")
                     if cells[INDEX[k]].isdigit()}==dict(id=item,imagenumber=24314,type=16,level=0),
                "different original external ticket unit")
        item_rows.append(dict(item=item,source_row_sha256=h,graphic=24314,type=16,level=0,table_price=500))
    return raw,scripts,dict(owners=owners,sections=sections,items=item_rows)


@dataclass(frozen=True)
class Case:
    path:str
    label:str
    level:int
    gold:int
    ids:tuple=()
    decline:bool=False
    fault:str|None=None
    drift:int|None=None
    drift_at:int|None=None


def cases():
    for path in (A,B):
        for level in LEVELS:
            _,item,price=branch(path,level)
            if item is None:
                yield Case(path,f"level-{level}",level,10000)
            else:
                for name,gold in (("short",price-1),("exact",price),("extra",price+1)):
                    yield Case(path,f"level-{level}-{name}",level,gold)
    for path,level in PAID:
        _,item,price=branch(path,level)
        for tag,kw in (
            ("decline",dict(decline=True)),
            ("factory",dict(fault="factory")),
            ("insert",dict(fault="insert")),
            ("full",dict(ids=(2479,)*15)),
            ("duplicate",dict(ids=(item,2479))),
            ("short-before-yes",dict(drift=price-1,drift_at=1)),
            ("short-before-final",dict(drift=price-1,drift_at=2))):
            yield Case(path,f"{item}-{tag}",level,price+1,**kw)


class TicketProbe(request.RequestProbe):
    allowed_flags=frozenset()

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if name:self.last_symbol=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        if name=="_sprintf":
            sp=cpu.reg_read(self.sp)
            ret,a,b,c=struct.unpack("<4I",cpu.mem_read(sp,16))
            fmt=self.string(b)
            if re.findall(rb"%[0-9]*[A-Za-z]",fmt) in ([b"%d"],[b"%8d"]) and not re.fullmatch(rb"[A-Za-z]+%d",fmt):
                require(ret in self.allowed and self.price>0 and c==self.price,
                        "different source-bound level fee display")
                self.prices.append(c);self.write(a,b"\0")
                cpu.reg_write(self.ax,0);cpu.reg_write(self.sp,sp+4);cpu.reg_write(self.ip,ret)
                return
        return super().visit(cpu,pc,size,user)

    def phase_record(self,script,bag,work,header,reply,fault):
        before=slots(bag);gold=self.gold
        row,post,carry=self.step(script,bag,work,header,reply,fault)
        require(self.now==self.end==set() and self.field17==20,"unexpected issuer event state")
        return dict(response=reply,header=row["header"],selected=_selected(row),stop=row["stop"],
                    fields=row["fields"],prices=row["prices"],writes=row["writes"],gold_before=gold,
                    gold_after=self.gold,before=before,after=slots(post),requested=row["requested"],
                    inserted=row["inserted"],cleared=row["cleared"],retired=row["retired"],
                    returns=row["returns"],ops=self.ops,modes=row["modes"],work=row["work"]),post,carry

    def measure(self,script,case):
        _,_,self.price=branch(case.path,case.level)
        self.fixture_gold=case.gold
        bag,work=self.start(request.Start(case.ids,level=case.level))
        phases=[];header=reply=None;applied=False
        for _ in range(6):
            if case.drift_at==len(phases):
                require(not applied and case.drift is not None,"repeated wallet fixture")
                self.gold=case.drift;applied=True
            fault=case.fault if header==FINAL and reply==1 else None
            from unicorn import UcError
            self.last_symbol="entry"
            try:
                row,bag,work=self.phase_record(script,bag,work,header,reply,fault)
            except (ValueError,UnicodeError,UcError):
                # Preserve bounded numeric diagnostic without exception text,
                # private format strings, or unsupported callback effects.
                partial=dict(symbol=self.last_symbol,response=reply,
                             previous_header=header,prices=list(self.prices),
                             writes=list(self.writes),requested=list(self.requested),
                             inserted=list(self.added),cleared=list(self.removed),
                             scratch_gold=self.gold,
                             scratch_after=[[i,self.items[h][0]] for i,h in sorted(self.slots.items())])
                return dict(phases=phases,terminated=False,drift_applied=applied,partial=partial)
            phases.append(row)
            header=row["header"]
            if header is None:break
            if header==OFFER:
                require(len(phases)==1,"repeated issuer offer")
                reply=NO if case.decline else YES
            elif header in (FINAL,NOTICE,MESSAGE):reply=header[1]
            else:break # Retain numeric unknown window rather than invent a response.
        return dict(phases=phases,after=slots(bag),gold=self.gold,drift_applied=applied,
                    terminated=header is None)


def verify_row(case,row):
    phases=row["phases"]
    ordinal,item,fee=branch(case.path,case.level)
    before=slots(inventory(case.ids))
    if ("partial" in row or not phases or phases[0]["selected"]!=[ordinal,1 if ordinal>=0 else -1]
            or not row["terminated"] or phases[-1]["header"] is not None
            or row["drift_applied"]!=(case.drift is not None)):
        return False
    def flat(k):return [v for p in phases for v in p[k]]
    def returns(k):return [v for p in phases for v in p["returns"].get(k,[])]
    # Exact carried state and wallet continuity, with a single explicit
    # synthetic external wallet change at the specified callback boundary.
    bag=before
    balance=case.gold
    for i,p in enumerate(phases):
        if i==case.drift_at:balance=case.drift
        if p["before"]!=bag or p["gold_before"]!=balance or p["cleared"]:
            return False
        bag,balance=p["after"],p["gold_after"]
    if row["after"]!=bag or row["gold"]!=balance:return False
    if any(p["stop"]!="return" for p in phases) and not (
            ordinal==-1 and len(phases)==1 and phases[0]["stop"]=="_rand"):
        return False
    headers=[p["header"] for p in phases[:-1]]
    replies=[p["response"] for p in phases]
    if item is None:
        want=[] if ordinal==-1 else [MESSAGE]
        return (headers==want and replies==([None] if ordinal==-1 else [None,4])
                and row["after"]==before and row["gold"]==case.gold
                and not any(flat(k) for k in ("writes","prices","requested","inserted","ops","retired"))
                and returns("ItemFullCheck")==returns("AcceptDel")==([] if ordinal==-1 else [1])
                and not returns("EventAddItem")
                and all(p["before"]==p["after"] and p["gold_before"]==p["gold_after"] for p in phases))
    if not (headers and headers[0]==OFFER and phases[0]["prices"]==[fee]
            and phases[0]["before"]==phases[0]["after"] and phases[0]["gold_before"]==phases[0]["gold_after"]):
        return False
    if case.decline:
        return (headers==[OFFER] and replies==[None,NO]
                and not any(flat(k) for k in ("writes","requested","inserted","ops","retired"))
                and not any(returns(k) for k in ("ItemFullCheck","AcceptDel","EventAddItem"))
                and flat("prices")==[fee] and row["after"]==before and row["gold"]==case.gold)
    if not (len(headers)>=2 and headers[1]==FINAL and phases[1]["response"]==YES
            and phases[2]["response"]==1 and phases[2]["selected"]==[ordinal,1]
            and not any(p[k] for p in phases[:2] for k in ("writes","requested","inserted","retired","ops"))
            and all(p["before"]==p["after"] and p["gold_before"]==p["gold_after"] for p in phases[:2])):
        return False
    initial_balance=case.drift if case.drift is not None else case.gold
    space=len(case.ids)<15
    if initial_balance<fee or not space:
        return (headers==[OFFER,FINAL,NOTICE] and replies==[None,YES,1,1]
                and row["after"]==before and row["gold"]==initial_balance
                and not any(flat(k) for k in ("writes","requested","inserted","retired","ops"))
                and returns("ItemFullCheck")==[int(space)] and returns("AcceptDel")==[0]
                and not returns("EventAddItem") and flat("prices")==[fee])
    expected_slot=5+len(case.ids)
    granted=case.fault is None
    want=before+([[expected_slot,item]] if granted else [])
    # Original single-item purchase checks capacity before the fee, but a
    # later factory/insert failure leaves the debit. Failed insertion
    # retires only the synthetic new handle; it is not a player item.
    return (headers==[OFFER,FINAL] and replies==[None,YES,1]
            and flat("writes")==[initial_balance-fee] and flat("requested")==[item]
            and flat("inserted")==([expected_slot] if granted else [])
            and flat("retired")==([2001] if case.fault=="insert" else [])
            and flat("ops")==([["create"]] if case.fault=="factory" else [["create"],["insert"]])
            and row["after"]==want and row["gold"]==initial_balance-fee
            and returns("ItemFullCheck")==[1] and returns("EventAddItem")==[int(granted)]
            and returns("AcceptDel")==[1] and flat("prices")==[fee,fee])


def verify(rows):
    controls=list(cases())
    if len(rows)!=len(controls) or len(controls)!=51:return False
    for row,case in zip(rows,controls,strict=True):
        expected=asdict(case);expected["ids"]=list(expected["ids"])
        if row["case"]!=expected or not verify_row(case,row["observation"]):return False
    return True


WORLD_ARCHIVE="STONEAGE-QUEST-JANKEN-WORLD-20261231.json"
WORLD_BLOB="8b7cee32d341ef9c84e78a9852001df487633806"


def accepted_world():
    r=_load(WORLD_ARCHIVE,WORLD_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7 and o["verified"]
            and o["qualified_sites"]==o["live"]["qualified_contacts"]==9
            and o["live"]["qualified_targets"]==len(o["live"]["landings"])==18
            and o["modern_admissions"]==len(o["rows"])==81 and o["controlled_hands"]==162
            and o["temporary_save_readbacks"]==54
            and sum(x["status"]=="tie_cancelled" for x in o["rows"])==27
            and sum(x["readback"] for x in o["rows"])==54
            and all(x["remaining_tickets"]==1 and x["prior_save_unchanged"] for x in o["rows"])
            and not any(o[k] for k in ("modern_missing_ticket_bypass","actual_ticket_consumed",
                "actual_random_draw","actual_action","natural_ticket_obtained","natural_route_verified",
                "production_handler_enabled","map_modified","registry_modified","player_save_modified",
                "private_text_exported")),"different accepted Janken world")
    return o


DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-QUIZ-EXTERNAL-TICKET-DIAGNOSTIC-20261231.json"
DIAGNOSTIC_BLOB="133919ce9d8bdec3d8c5c90e2245b99e610b0989"


def diagnostic():
    r=_load(DIAGNOSTIC_ARCHIVE,DIAGNOSTIC_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="failure" and o["verified"] is False
            and o["mismatches"]==[32,33,39,40,46,47]
            and o["carrier_sha256"]==EXE_EXPECTED_SHA
            and verify(o["rows"]) and len(o["scope"]["owners"])==4
            and len(o["scope"]["sections"])==7 and len(o["scope"]["items"])==3
            and not any(o[k] for k in ("actual_ticket_issued","actual_currency_debited",
                "actual_network","actual_warp","production_handler_enabled","player_save_modified",
                "private_text_exported")),"different archived issuer diagnostic")
    return o


def private_check(root,world):
    require(world==accepted_world(),"different accepted world replay")
    raw,scripts,scope=sources(root)
    probe=TicketProbe(raw,symbols(raw))
    rows=[]
    for case in cases():
        row=probe.measure(scripts[case.path],case)
        require(row==probe.measure(scripts[case.path],case),"nondeterministic original issuer callback")
        data=asdict(case);data["ids"]=list(data["ids"])
        rows.append(dict(case=data,observation=row))
    o=dict(verified=False,carrier_sha256=EXE_EXPECTED_SHA,scope=scope,rows=rows,
                mismatches=[i for i,(r,c) in enumerate(zip(rows,cases(),strict=True))
                            if not verify_row(c,r["observation"])],
                original_public_callbacks_executed=True,synthetic_inventory=True,synthetic_wallet=True,
                actual_ticket_issued=False,actual_currency_debited=False,actual_network=False,
                actual_warp=False,production_handler_enabled=False,player_save_modified=False,
                private_text_exported=False)
    old=diagnostic()
    o["verified"]=(not o["mismatches"] and verify(rows)
                   and o==dict(old,mismatches=[]))
    return o
