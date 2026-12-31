"""Read-only provenance audit of the two internal corridor tickets.

Read the pinned original NPC and configured/alternate PC data tables.
Distinguish actual item slots from coincidental numeric cells, conditions
from grants, and positive literal encounter chains from actual acquisition.
The accepted 2752 result is an independent positive control. No battle,
randomness, commerce or player-state effects are executed.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_quiz_ticket_origin as previous
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_janken_world as janken
from tools import stoneage_item05_shop_stock as shop
from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_flag_encounters as pinned
from tools import stoneage_quest_request_two_inputs as birth
from tools.stoneage_quest_exchange_audit import NPC,read,require,frozen_catalogue
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED,check_setup
from tools.stoneage_quest_exchange_sites import _load

IDS=(2751,2752)
PATTERN=re.compile(rb"(?<![0-9])(2751|2752)(?![0-9])")
HASHES={2751:janken.ITEM_SHA,2752:previous.ITEM_HASH}
PAIRS=(("enemy.txt","group1.txt"),("enemy2.txt","group.txt"))
TABLE_PINS={**stock.TABLES,**stock.NO_TOKENS,
            "encount.txt":pinned.ENCOUNTER,"enemybase.txt":pinned.BASE}


def numeric_hits(raw):
    result=[]
    for line,value in enumerate(raw.splitlines(),1):
        found=Counter(map(int,PATTERN.findall(value)))
        if not found:continue
        columns={n:[j for j,v in enumerate(value.split(b","),1) if v.strip()==str(n).encode()]
                 for n in IDS if n in found}
        require(all(len(columns[n])<=found[n] for n in columns),"different numeric token counts")
        result.append(dict(line=line,line_sha256=sha256(value).hexdigest(),
                           tokens=[[n,found[n]] for n in IDS if n in found],
                           exact_cells=[[n,columns[n]] for n in IDS if n in found]))
    return result


def variant_rows(raw,name,item):
    require(name in previous.SCHEMAS and item in IDS,"unqualified variant table")
    prefix=previous.SCHEMAS[name];data=previous.rows(raw,prefix+31)
    selected=[]
    for line,fields,h in data:
        for slot,v in enumerate(fields[prefix+11:prefix+21],1):
            if v.strip()!=str(item).encode():continue
            n=[previous.num(v) for v in fields[prefix:]]
            require(type(n[0]) is int and type(n[1]) is int
                    and type(n[20+slot]) is int and n[20+slot]>=0,
                    "unqualified item/companion literal")
            selected.append(dict(line=line,row_sha256=h,variant=n[0],template=n[1],
                level_min=n[2],level_max=n[3],create_max=n[4],create_min=n[5],
                item_slot=slot,item_column=prefix+11+slot,companion_column=prefix+21+slot,
                item_id=item,companion_value=n[20+slot]))
    # Multiple item slots are distinct observations. Duplicate physical
    # rows for a variant would invalidate a unique encounter join.
    wanted={v["variant"] for v in selected}
    require(Counter(previous.num(f[prefix]) for _,f,_ in data
                    if previous.num(f[prefix]) in wanted)==Counter(wanted),
            "ambiguous original variant identity")
    return selected


def table_chain(raw,name,group_raw,base,enc,item):
    v=variant_rows(raw,name,item)
    t=previous.templates(base,{r["template"] for r in v})
    g=previous.groups(group_raw,{r["variant"] for r in v})
    e=previous.encounters(enc,{r["group"] for r in g})
    result=previous.join(v,t,g,e)
    if item!=previous.TICKET:
        # Distinguish repeated slots in one physical variant, even if the
        # companion literals agree. Preserve the actual per-slot identity
        # while matching the original join helper's numeric path order.
        for k in ("paths","positive_weight_paths"):
            paths=[]
            for row in v:
                for p in previous.join([row],t,g,e)[k]:
                    paths.append(dict(p,item_id=item,item_slot=row["item_slot"],
                                      item_column=row["item_column"],companion_column=row["companion_column"]))
            projection=[{key:value for key,value in p.items()
                         if key not in ("item_slot","item_column","companion_column")} for p in paths]
            require(projection==[dict(p,item_id=item) for p in result[k]],
                    "different per-slot encounter projection")
            result[k]=paths
    else:
        require(len(v)==len({r["variant"] for r in v}),"different accepted 2752 slot uniqueness")
    return dict(variants=v,configured_base_templates=t,groups=g,encounters=e,**result)


def npc_and_stock(root):
    index=read(NPC)
    pins={r[0]:(r[1],r[2]) for r in index["source_files"]}
    require(len(pins)==2205,"different original NPC subtree")
    archived=_load(shop.REPORT.name,stock.STOCK)
    require(archived["source_archive_sha256"]==stock.CARRIER
            and len(archived["ordered_argument_tokens"])==224,"different shop receipt")
    inventory={};hits=[]
    for path,pin in sorted(pins.items()):
        raw=checked(root,"data/npc/"+path,pin)
        a=shop.parse_argument(raw)
        if a is not None:inventory[path]=a
        for line,value in enumerate(raw.splitlines(),1):
            found=Counter(map(int,PATTERN.findall(value)))
            if not found:continue
            m=re.match(rb"^\s*([A-Za-z][A-Za-z0-9_]{0,40})\s*[:=]",value)
            for n in IDS:
                if n in found:
                    hits.append(dict(item=n,path=path,line=line,count=found[n],
                        field=m[1].decode("ascii") if m else None,
                        line_sha256=sha256(value).hexdigest()))
    require(inventory==archived["ordered_argument_tokens"],"different exact shop arguments")
    expanded=[];count=0
    for path,row in sorted(inventory.items()):
        for pos,value,kind in shop.occurrences(row["tokens"]):
            count+=1
            if value in IDS:expanded.append(dict(item=value,path=path,position=pos,kind=kind))
    require(count==2385,"different shop occurrence population")
    cat=frozen_catalogue()
    require(len(cat["source_scripts"])==295 and len(cat["source_event_blocks"])==1349,
            "different original exchange catalogue")
    grants=[];unresolved=[]
    for row in cat["source_event_blocks"]:
        for op in ("GetItem","GetRandItem"):
            if op in row["has_noninteger_operation_arguments"]:
                unresolved.append([row["script_path"],row["script_block_ordinal"],op])
            for n in row["item_numeric_refs"].get(op,[]):
                if n in IDS:grants.append([row["script_path"],row["script_block_ordinal"],op,n])
    require(unresolved==[["quiz/equiz_03",0,"GetRandItem"]],"different unresolved grant extent")
    require(len(hits)<400 and len(expanded)<400 and len(grants)<400,"unbounded reference receipt")
    return dict(npc_files=len(pins),npc_hits=hits,
        field_counts={str(n):dict(Counter(x["field"] or "unclassified" for x in hits if x["item"]==n)) for n in IDS},
        shop_arguments=len(inventory),shop_occurrences=count,shop_hits=expanded,
        numeric_grant_hits=grants,unresolved_grant_operands=unresolved)


def private_check(root,quiz_entry,ticket_origin):
    root=Path(root).resolve()
    require(quiz_entry["summary"]["entry_all_returned"] and quiz_entry["summary"]["threshold_all_returned"]
            and ticket_origin["ticket"]==2752 and not ticket_origin["actual_ticket_obtained"]
            and not ticket_origin["actual_battle"],"different accepted 2752 positive control")
    pinned._pins()
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"]);check_setup(setup)
    for key,name in ((b"enemyfile",b"enemy.txt"),(b"enemybasefile",b"enemybase.txt"),
                     (b"groupfile",b"group1.txt"),(b"encountfile",b"encount.txt")):
        require([r for r in setup.splitlines() if r.startswith(key+b"=")]==
                [key+b"=./data/"+name],"different configured encounter source")
    definitions=[]
    shard=_load(previous.ITEM_SHARD,previous.ITEM_SHARD_BLOB)
    for n in IDS:
        row,=[r for r in shard["rows"] if r[0]==n]
        require(row[1:5]==[HASHES[n],HASHES[n],24314,24314] and not row[-1],
                "different internal ticket definition")
    for table,pin in stock.ITEM_TABLES.items():
        raw=checked(root,"data/"+table,pin)
        rows=previous.rows(raw,94)
        for n in IDS:
            matches=[(i,h) for i,f,h in rows if previous.num(f[16])==n]
            require(len(matches)==1 and matches[0][1]==HASHES[n],
                    "different exact original ticket definition")
            definitions.append(dict(item=n,table=table,line=matches[0][0],row_sha256=matches[0][1]))
    scope=npc_and_stock(root)
    # Independently repeat the earlier positive NPC and shop projection.
    earlier=quiz_entry["source_ticket_refs"]
    projected=[{k:v for k,v in x.items() if k!="item"} for x in scope["npc_hits"] if x["item"]==2752]
    require(projected==earlier["npc_hits"]
            and [[x["path"],x["position"],x["kind"]] for x in scope["shop_hits"] if x["item"]==2752]
              ==earlier["ticket_shop_occurrences"],"different accepted 2752 reference projection")
    data={name:checked(root,"data/"+name,pin) for name,pin in TABLE_PINS.items()}
    table_refs={name:numeric_hits(raw) for name,raw in sorted(data.items())}
    require(sum(len(v) for v in table_refs.values())<400,"unbounded original table references")
    chains={}
    for n in IDS:
        result={}
        for name,group in PAIRS:
            result[name]=table_chain(data[name],name,data[group],data["enemybase.txt"],data["encount.txt"],n)
        chains[str(n)]=result
    require(chains["2752"]==ticket_origin["source_tables"],"different exact accepted 2752 encounter chains")
    starter=birth.report()
    require(not set(IDS)&(set(starter["configured"])|set(birth.PRESENT)),
            "different configured initial inventory")
    return dict(verified=True,definitions=definitions,scope=scope,table_refs=table_refs,
                chains=chains,configured=["enemy.txt","enemybase.txt","group1.txt","encount.txt"],
                alternate_compared_against_configured_base=True,positive_control_2752_exact=True,
                raw_probability_not_scaled=True,starter_ids=list(birth.PRESENT),
                actual_battle=False,actual_drop=False,actual_ticket_obtained=False,
                natural_route_verified=False,production_handler_enabled=False,
                player_save_modified=False,private_text_exported=False)
