"""Quest44 prerequisites: exact quiz ticket references and native read-only helpers.

No original quiz session, question/answer text export, score computation,
item deletion, reward, coordinate request, warp or player-state write.
Only the original entry predicate and threshold-index helper run against
explicit synthetic inventory or supplied numeric scores.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_item05_shop_stock as shop
from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_flag_encounters as tables
from tools import stoneage_quest_request_quiz_walk as route
from tools import stoneage_quiz_item_source as compiled
from tools.stoneage_quest_exchange_audit import NPC,read,require,indexed
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA,PERSON,RAM,SIZE,Probe,digest,symbols
from tools.stoneage_quiz_usage_probe import merge_file,field

SOURCE="STONEAGE-QUEST-STORY-MODULE-03-QUIZ-TIMEMAN-ORIGINAL-SOURCE-R1.json"
SOURCE_BLOB="f5f3581460e642c64a3dc71626cf0cba3d4a768e"
ENTRY="_NPC_EntryItemCheck"
BORDER="_NPC_QuizBorderLine"
WARP="_NPC_QuizWarpBorderLine"
TICKET=2752
MEMBER=2753
TOKEN=re.compile(rb"(?<![0-9])2752(?![0-9])")
PARSERS=frozenset(("_getStringFromIndexWithDelim_body","_getStringFromIndexWithDelim","_strcpysafe"))
STUBS=frozenset(("___chkstk","_memset","_strlen","_strcpy","_strstr","_strchr","_strcmp","_atoi"))
INVENTORY=frozenset(("__CHAR_getItemIndex","__ITEM_CHECKINDEX","__ITEM_getInt"))


def pairs(raw):
    """Preserve the original ordered threshold/payload fields, never sort."""
    tokens=raw.split(b",")
    require(len(tokens)>=2 and len(tokens)%2==0 and all(
        re.fullmatch(rb"-?[0-9]+",v) for v in tokens[::2])
        and all(tokens[1::2]),"unqualified original threshold pairs")
    return tuple((int(tokens[i]),tokens[i+1]) for i in range(0,len(tokens),2))


def expected(score,rows):
    return next((i*2+1 for i,(threshold,_) in enumerate(rows) if score>=threshold),-1)


def score_controls(rows):
    return tuple(sorted({-1,0,*(v for t,_ in rows for v in (t-1,t,t+1))}))


def inventory_controls(item):
    require(item in (TICKET,MEMBER),"unreviewed quiz entry")
    other=MEMBER if item==TICKET else TICKET
    # None means this equipment-only case must be measured, not inferred.
    return (("empty",{},0),("other_ticket",{5:other},0),
            ("unrelated",{5:2427,19:2414},0),
            ("first_carried",{5:item},1),("last_carried",{19:item},1),
            ("two_carried",{6:item,18:item},1),
            ("full_without_ticket",{i:2427 for i in range(5,20)},0),
            ("full_with_ticket",{**{i:2427 for i in range(5,20)},19:item},1),
            ("equipment_zero",{0:item},None),("equipment_four",{4:item},None))


class _Probe(Probe):
    def __init__(self,raw,functions):
        by={f["symbol"]:f for f in functions}
        require(by[ENTRY]["va"]==compiled.SYMBOLS[ENTRY]
                and by[BORDER]["va"]==compiled.SYMBOLS[BORDER],"different original helper entry")
        self.native_functions=({ENTRY,BORDER,WARP}|PARSERS)&set(by)
        require({ENTRY,BORDER}<=self.native_functions,"missing original quiz helper")
        self.fingerprints={k:digest(by[k]["instructions"]) for k in sorted(self.native_functions)}
        super().__init__(raw,functions)
        from unicorn import UC_HOOK_MEM_WRITE
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._scratch_only)

    def _scratch_only(self,cpu,access,address,size,value,user):
        require(RAM<=address and address+size<=RAM+SIZE,"quiz helper wrote outside scratch")

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if pc not in self.allowed:
            require(name in STUBS|INVENTORY,"unsupported read-only quiz helper")
            if name in INVENTORY:
                ret,a,b,c,d,e,f=struct.unpack("<7I",cpu.mem_read(cpu.reg_read(self.sp),28))
                require(self.active_entry==ENTRY and ret in self.allowed,"unexpected inventory call")
                if name=="__CHAR_getItemIndex":
                    require(c==PERSON and 0<=d<20,"unexpected quiz slot read")
                    self.slot_reads.append(d)
                elif name=="__ITEM_getInt":
                    require(c in self.items and d==0,"unexpected quiz item field")
                    self.item_reads.append(c-1000)
        self.last=name if name in self.native_functions|STUBS|INVENTORY else "unreviewed"
        super().visit(cpu,pc,size,user)

    def measure(self,entry,operand,bag,first):
        require(entry in (ENTRY,BORDER,WARP) and entry in self.native_functions
                and len(operand)<4096 and b"\0" not in operand,"unreviewed quiz helper input")
        self.reset(b"",{slot:(item,0) for slot,item in bag.items()})
        self.active_entry=entry
        self.last=entry
        self.slot_reads,self.item_reads=[],[]
        self.write(RAM+1024,operand+b"\0")
        result=None
        from unicorn import UcError
        try:
            self.invoke(entry,first&0xffffffff,RAM+1024)
            require(self.boundary=="return","incomplete quiz helper")
            value=self.cpu.reg_read(self.ax)
            result=value if value<0x80000000 else value-0x100000000
            status="returned"
        except (ValueError,UcError) as exc:
            name=self.names.get(self.cpu.reg_read(self.ip))
            status="unmeasured:"+(name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else self.last)
        require(self.slots=={i:1000+i for i in bag}
                and self.items=={1000+i:(v,0) for i,v in bag.items()}
                and not self.removed and not self.requested and not self.added and not self.work,
                "read-only helper modified synthetic actor")
        return dict(status=status,result=result,slots=self.slot_reads,item_reads=self.item_reads)


def sources(root):
    doc=_load(SOURCE,SOURCE_BLOB)
    npc=read(NPC)
    pins={p:(n,sha) for p,n,sha,*_ in npc["source_files"]}
    rows=indexed(npc["create_rows"])
    configs=[v for v in doc["source_parameter_files"] if v["family"]=="npcgen_quiz"]
    refs=[v for v in doc["source_creation_references"] if v["family"]=="npcgen_quiz"]
    require(len(pins)==2205 and len(configs)==len(refs)==22,"different original quiz scope")
    # Verify exact actual source files and all 22 CREATE blocks, retaining only
    # numeric operand summaries and hashes.
    create_cache={}
    fields={}
    for v in refs:
        name,i=v["source_create_path"],v["create_block_ordinal"]
        if name not in create_cache:
            create_cache[name]=checked(root,"data/npc/"+name,pins[name])
        r=rows[name,i]
        require(sha256(create_cache[name][r[2]:r[3]]).hexdigest()==r[4]==v["original_create_block_sha256"]
                and r[5]==v["original_floorid_numeric"] and r[11]=="npcgen_quiz"
                and r[15]==[[v["source_parameter_path"],"EXACT_SAME_NPC_SUBTREE_PATH",v["original_parameter_sha256"]]],
                "different original quiz owner")
    for v in configs:
        name=v["source_parameter_path"]
        raw=checked(root,"data/npc/"+name,pins[name])
        require(len(raw)==v["original_bytes"] and sha256(raw).hexdigest()==v["original_sha256"],
                "different original quiz argument")
        arg=merge_file(root/"data/npc"/name)
        item,count=v["original_entryitem_literal_digit_sequence"]
        require(item in (TICKET,MEMBER) and count==1 and field(arg,b"EntryItem")==f"{item}*1".encode()
                and int(field(arg,b"Quiznum"))==v["original_quiznum"],"changed quiz entry operand")
        border=field(arg,b"Border")
        require(len(pairs(border))==2 and pairs(border)[0][0]==v["original_border_first_number"],
                "changed original border")
        warp=field(arg,b"Warp")
        digits=lambda value:[int(n) for n in re.findall(rb"[0-9]+",value)]
        require((warp is not None)==v["source_has_warp_literal"]
                and (digits(warp) if warp is not None else [])==v["original_warp_literal_digit_sequence"],
                "changed original warp operands")
        if warp is not None:
            require(all(len(re.findall(rb"[0-9]+",target))==3 for _,target in pairs(warp)),
                    "unreviewed quiz destination shape")
        fields[name]=dict(item=item,entry=field(arg,b"EntryItem"),border=border,warp=warp,
                          questions=v["original_quiznum"],source_sha256=v["original_sha256"])
    require(Counter(x["item"] for x in fields.values())=={TICKET:21,MEMBER:1}
            and sum(x["warp"] is not None for x in fields.values())==21,"different quiz entry distribution")
    return fields,pins


def ticket_references(root,pins):
    doc=_load(shop.REPORT.name,stock.STOCK)
    inventories={}
    hits=[]
    for path,pin in sorted(pins.items()):
        raw=checked(root,"data/npc/"+path,pin)
        record=shop.parse_argument(raw)
        if record is not None:
            inventories[path]=record
        for line,value in enumerate(raw.splitlines(),1):
            count=len(TOKEN.findall(value))
            if not count:
                continue
            match=re.match(rb"^\s*([A-Za-z][A-Za-z0-9_]{0,40})\s*[:=]",value)
            hits.append(dict(path=path,line=line,field=match[1].decode("ascii") if match else None,
                             count=count,line_sha256=sha256(value).hexdigest()))
    require(inventories==doc["ordered_argument_tokens"] and len(inventories)==224,
            "different original shop argument population")
    occurrences=[(path,pos,kind) for path,row in inventories.items()
                 for pos,value,kind in shop.occurrences(row["tokens"]) if value==TICKET]
    require(sum(len(list(shop.occurrences(row["tokens"]))) for row in inventories.values())==2385,
            "different shop stock scope")
    item_refs=[]
    table_pins={**stock.TABLES,**stock.NO_TOKENS,"encount.txt":tables.ENCOUNTER,"enemybase.txt":tables.BASE}
    for name,pin in sorted(table_pins.items()):
        raw=checked(root,"data/"+name,pin)
        for line,value in enumerate(raw.splitlines(),1):
            count=len(TOKEN.findall(value))
            if count:
                item_refs.append(dict(table=name,line=line,count=count,
                                      exact_numeric_columns=[i for i,v in enumerate(value.split(b","),1)
                                                             if v.strip()==b"2752"],
                                      line_sha256=sha256(value).hexdigest()))
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    for key,name in ((b"enemyfile",b"enemy.txt"),(b"groupfile",b"group1.txt"),(b"encountfile",b"encount.txt")):
        require([v for v in setup.splitlines() if v.startswith(key+b"=")]==[key+b"=./data/"+name],
                "different configured table")
    # A token or stock reference alone is never a natural acquisition.
    require(len(hits)<200 and len(item_refs)<200,"ticket reference output bound")
    return dict(npc_files=len(pins),npc_hits=hits,shop_argument_files=len(inventories),
                shop_occurrences=2385,ticket_shop_occurrences=[list(v) for v in occurrences],
                examined_tables=sorted(table_pins),table_hits=item_refs,
                known_natural_acquisition_verified=False,actual_ticket_obtained=False)


def measure(raw,functions,configs):
    probe=_Probe(raw,functions)
    rows=[]
    for item in (TICKET,MEMBER):
        for label,bag,want in inventory_controls(item):
            data=f"{item}*1".encode()
            a=probe.measure(ENTRY,data,bag,PERSON)
            require(a==probe.measure(ENTRY,data,bag,PERSON),"nondeterministic entry predicate")
            rows.append(dict(item=item,case=label,bag=sorted([k,v] for k,v in bag.items()),
                             expected=want,**a))
    scores=[]
    for path,row in sorted(configs.items()):
        for key,entry in (("border",BORDER),("warp",WARP)):
            operand=row[key]
            if operand is None:
                continue
            if entry not in probe.native_functions:
                scores.append(dict(path=path,kind=key,status="unmeasured_missing_helper",rows=[]))
                continue
            values=pairs(operand)
            sampled=[]
            for score in score_controls(values):
                a=probe.measure(entry,operand,{},score)
                require(a==probe.measure(entry,operand,{},score),"nondeterministic threshold")
                sampled.append(dict(score=score,expected=expected(score,values),**a))
            scores.append(dict(path=path,kind=key,thresholds=[t for t,_ in values],
                               source_operand_sha256=sha256(operand).hexdigest(),rows=sampled))
    entry_ok=all(x["status"]=="returned" and x["result"] in (0,1)
                 and (x["expected"] is None or x["result"]==x["expected"])
                 and x["slots"] and all(0<=s<20 for s in x["slots"])
                 and set(x["item_reads"])<={slot for slot,_ in x["bag"]} for x in rows)
    threshold_ok=all(x["rows"] and all(z["status"]=="returned" and z["result"]==z["expected"]
                                      and not z["slots"] and not z["item_reads"] for z in x["rows"]) for x in scores)
    return dict(entry_cases=rows,threshold_cases=scores,fingerprints=probe.fingerprints,
                summary=dict(entry_cases=len(rows),entry_all_returned=entry_ok,
                             equipment_only=[dict(item=x["item"],case=x["case"],result=x["result"])
                                             for x in rows if x["expected"] is None],
                             threshold_fields=len(scores),threshold_cases=sum(len(x["rows"]) for x in scores),
                             threshold_all_returned=threshold_ok,
                             question_score_computation_executed=False,
                             actual_admission=False,actual_warp=False,actual_item_consumed=False,
                             actual_pet_created=False,actual_ticket_obtained=False))


def private_check(root):
    root=Path(root).resolve()
    configs,pins=sources(root)
    tickets=ticket_references(root,pins)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    static=compiled.compiled_quiz(raw)
    # Prior raw-grid source cut is still authoritative; no passing fixture.
    cuts=route.source_scope()["cuts"]
    observed=measure(raw,symbols(raw),configs)
    return dict(carrier_sha256=EXE_EXPECTED_SHA,source_blob=SOURCE_BLOB,
                source_configs=len(configs),source_ticket_refs=tickets,
                static_compiled_sha256=static["sha256"],ordinary_route_cuts=cuts,
                **observed,synthetic_inventory=True,synthetic_scores=True,
                question_text_exported=False,original_files_modified=False,save_modified=False,
                production_handler_enabled=False)
