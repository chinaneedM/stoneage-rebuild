"""Source-bound ticket2752 drop/encounter links, no combat or acquisition.

Read only the pinned recovered PC tables. Join by exact variant/template/
group IDs in their respective columns; same numbers in other columns are
not a reference. Keep configured and alternate numeric operands separate.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_flag_encounters as pinned
from tools import stoneage_quest_request_flag_materials as columns
from tools import stoneage_quest_request_two_inputs as birth
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED,checked,check_setup
from tools.stoneage_quest_exchange_sites import _load

TICKET=2752
LINES=tuple(range(919,936,2))
SCHEMAS={"enemy.txt":3,"enemy2.txt":2}
ROW_HASHES={
    "enemy.txt":(
        "05071d0ce6186d6fd61862931e4514d85737bf45e9a05bd268337217cab750c8",
        "42d78270ed628038ce8727b7441b5f770b8aa0fda3772bcc900e59f77e57c044",
        "88007ecd07a94151d2116bdddf5f840de313a10edfbe08794747509bc1318340",
        "fd89c889fad31b27d07d9cafcfec9f67658a0474071c2c8577076c9754f96125",
        "276a02b2adaa32de089499e11e5c19ac9905af03878090b5b0f304abbb48c277",
        "d48ae3280f4e45340b86861232ac85ca48e32ac0fedeb3e2bff0384a8f95b9eb",
        "d16e011579269fff402357256fd1a5289c3ae10627b7f8c42daed37b5efb88bf",
        "6613b32f8143b1c1064322a57e8057eac43f85d4075883a24bfb7b378eedf1e9",
        "85a0158c908a550c4483fd20570f98fcf7deebd7ff44fc35ba8d0dc78abf85b1"),
    "enemy2.txt":(
        "e95d77e5091f9515e6f520b0b59e8e4ebb2e0cfe6314a83cf5f7fe94ac2f8f8d",
        "e91d842f9374d18e8984283d4647b4bec3a9685baa683e9051e7f8557faf7b7b",
        "4246b5e7c1d5dd04709b066487620dc0cb6183bd8fef4bb4f20015015c19d128",
        "dff1d2bbe55d5c218e5ce1ee29616e23160cbfaab155dfdb2b1604838dda3b0f",
        "237bdce58d0c2564c9a96666d5155a88e86ed50522acfff557dfa0503d96ea75",
        "0dd6228fddfef2aecb5575c44182993b0983d598f847772628d46bfd5ab9396a",
        "e45bc1087618e28108bd4ecd60e8d8073f3dc534fd3fb219811bfcf55b4fa1c8",
        "fd4ebcb866ba17539a3ef40b4dc12d4c38275a45ea5f5c17353556324bc5a424",
        "e6094c4806e2ab42feb26ae496a3c0d51914abfc3852a746918190646772904a"),
}
ITEM_HASH="31239fb9914a8d6ba410e86b5b777fc5c3e74dc21bf7f22306f3550b65504b62"
ITEM_SHARD="item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json"
ITEM_SHARD_BLOB="b91bc8335db508998f4595144ce371979ea8c849"


def num(v):
    v=v.strip()
    return int(v) if v else None


def rows(raw,width):
    out=[]
    for i,line in enumerate(raw.splitlines(),1):
        if not line:
            continue
        fields=line.split(b",")
        require(len(fields)==width,"different original CSV width")
        out.append((i,fields,sha256(line).hexdigest()))
    return out


def variants(raw,name):
    prefix=SCHEMAS[name]
    data=rows(raw,prefix+31)
    require(columns._cells(raw,prefix+31,(TICKET,))==[(i,prefix+12,TICKET) for i in LINES],
            "different ticket operand positions")
    selected=[]
    for i,f,sha in data:
        if i not in LINES:
            continue
        n=[num(v) for v in f[prefix:]]
        require(n[11]==TICKET and type(n[21]) is int and n[21]>=0
                and type(n[0]) is int and type(n[1]) is int,"unqualified original ticket pair")
        selected.append(dict(line=i,row_sha256=sha,variant=n[0],template=n[1],
                             level_min=n[2],level_max=n[3],create_max=n[4],create_min=n[5],
                             item_slot=1,item_column=prefix+12,companion_column=prefix+22,
                             item_id=TICKET,companion_value=n[21]))
    require(len(selected)==9 and [r["row_sha256"] for r in selected]==list(ROW_HASHES[name]),
            "different original ticket row hashes: "+name)
    selected_ids=Counter(r["variant"] for r in selected)
    all_ids=Counter(num(f[prefix]) for _,f,_ in data if num(f[prefix]) in selected_ids)
    require(len(selected_ids)==9 and all_ids==selected_ids,
            "ambiguous variant identity: "+name+" selected="+str(sorted(selected_ids.items()))
            +" original="+str(sorted(all_ids.items())))
    return selected


def templates(raw,wanted):
    data=rows(raw,56)
    result={}
    for i,f,sha in data:
        n=num(f[6])
        if n in wanted:
            require(n not in result,"ambiguous original template")
            result[n]=dict(template=n,line=i,row_sha256=sha)
    return [result[k] for k in sorted(result)]


def groups(raw,wanted):
    data=rows(raw,24)
    links=[]
    for i,f,sha in data:
        matched=[]
        for j in range(4,14):
            v=num(f[j])
            if v in wanted:
                matched.append(dict(variant=v,slot=j-3,column=j+1,
                                    weight_column=j+11,weight=num(f[j+10])))
        if matched:
            links.append(dict(group=num(f[1]),line=i,row_sha256=sha,
                              appear_item=num(f[2]),notappear_item=num(f[3]),variants=matched))
    require(len({r["group"] for r in links})==len(links)
            and Counter(num(f[1]) for _,f,_ in data
                        if num(f[1]) in {r["group"] for r in links})==
                Counter(r["group"] for r in links),"ambiguous group identity")
    return links


def encounters(raw,wanted):
    data=rows(raw,33)
    require(len(data)==660,"different encounter row count")
    links=[]
    for i,f,sha in data:
        n=[num(v) for v in f]
        matches=[dict(group=n[j],slot=j-9,column=j+1,weight_column=j+11,weight=n[j+10])
                 for j in range(10,20) if n[j] in wanted]
        if matches:
            links.append(dict(encounter=n[0],line=i,row_sha256=sha,floor=n[1],
                              rectangle=n[2:6],rate_literals=n[6:8],enemy_max=n[8],
                              event_now=n[30],event_end=n[31],enemy_group=n[32],groups=matches))
    require(len({r["encounter"] for r in links})==len(links)
            and Counter(num(f[0]) for _,f,_ in data
                        if num(f[0]) in {r["encounter"] for r in links})==
                Counter(r["encounter"] for r in links),"ambiguous encounter identity")
    return links


def join(variant_rows,template_rows,group_rows,encounter_rows):
    templated={r["template"] for r in template_rows}
    paths=[]
    for v in variant_rows:
        for g in group_rows:
            for member in g["variants"]:
                if member["variant"]!=v["variant"]:
                    continue
                for e in encounter_rows:
                    for slot in e["groups"]:
                        if slot["group"]==g["group"]:
                            paths.append(dict(variant=v["variant"],template=v["template"],
                                template_defined=v["template"] in templated,group=g["group"],
                                encounter=e["encounter"],floor=e["floor"],rectangle=e["rectangle"],
                                variant_weight=member["weight"],group_weight=slot["weight"],
                                appear_item=g["appear_item"],notappear_item=g["notappear_item"],
                                event_now=e["event_now"],event_end=e["event_end"],
                                item_id=TICKET,companion_value=v["companion_value"]))
    require(len(paths)<=500,"ticket route evidence output bound")
    candidate=[p for p in paths if p["template_defined"] and
               all(type(p[k]) is int and p[k]>0 for k in ("variant_weight","group_weight","companion_value"))]
    return dict(paths=paths,positive_weight_paths=candidate,
                source_floors=sorted({p["floor"] for p in candidate}),
                variants_with_no_group=sorted({v["variant"] for v in variant_rows}-
                    {m["variant"] for g in group_rows for m in g["variants"]}),
                groups_with_no_encounter=sorted({g["group"] for g in group_rows}-
                    {m["group"] for e in encounter_rows for m in e["groups"]}),
                template_ids_missing=sorted({v["template"] for v in variant_rows}-templated),
                actual_drop=False,actual_ticket_obtained=False,encounter_selected=False)


def private_check(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["entry_all_returned"] and receipt["summary"]["threshold_all_returned"]
            and receipt["source_ticket_refs"]["npc_files"]==2205
            and receipt["source_ticket_refs"]["ticket_shop_occurrences"]==[],
            "unqualified prerequisite")
    pinned._pins()
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    check_setup(setup)
    for key,name in ((b"enemyfile",b"enemy.txt"),(b"enemybasefile",b"enemybase.txt"),
                     (b"groupfile",b"group1.txt"),(b"encountfile",b"encount.txt")):
        require([r for r in setup.splitlines() if r.startswith(key+b"=")]==
                [key+b"=./data/"+name],"different configured source")
    shard=_load(ITEM_SHARD,ITEM_SHARD_BLOB)
    require(shard["source_itemset_rows_sha256_provenance"]==stock.ITEM_TABLES["itemset.txt"][1]
            and shard["source_itemset0710_rows_sha256_provenance"]==stock.ITEM_TABLES["itemset0710.txt"][1],
            "unrelated ticket definition index")
    definition_row,=[row for row in shard["rows"] if row[0]==TICKET]
    require(definition_row[1:5]==[ITEM_HASH,ITEM_HASH,24314,24314] and not definition_row[-1],
            "different ticket definition index")
    definition=[]
    for name,pin in stock.ITEM_TABLES.items():
        raw=checked(root,"data/"+name,pin)
        found=[(i,s) for i,f,s in rows(raw,94) if num(f[16])==TICKET]
        require(len(found)==1 and found[0][1]==ITEM_HASH,"different original ticket definition")
        definition.append(dict(table=name,line=found[0][0],row_sha256=found[0][1]))
    require(definition[0]["line"]==2263,"different configured ticket row")
    enc=checked(root,"data/encount.txt",pinned.ENCOUNTER)
    base=checked(root,"data/enemybase.txt",pinned.BASE)
    result={}
    for name,group in (("enemy.txt","group1.txt"),("enemy2.txt","group.txt")):
        vs=variants(checked(root,"data/"+name,stock.TABLES[name]),name)
        recorded=[r for r in receipt["source_ticket_refs"]["table_hits"] if r["table"]==name]
        require([(r["line"],r["line_sha256"],r["exact_numeric_columns"]) for r in recorded]==
                [(r["line"],r["row_sha256"],[r["item_column"]]) for r in vs],
                "unrelated ticket source receipt")
        ts=templates(base,{v["template"] for v in vs})
        gs=groups(checked(root,"data/"+group,stock.TABLES[group]),{v["variant"] for v in vs})
        es=encounters(enc,{g["group"] for g in gs})
        result[name]=dict(variants=vs,configured_base_templates=ts,groups=gs,encounters=es,
                          **join(vs,ts,gs,es))
    # Existing exact original startup settings and accepted six-item
    # predecessor are sufficient to exclude this ticket from that path.
    init=birth.report()
    require(TICKET not in init["configured"] and TICKET not in birth.PRESENT,
            "ticket is in configured starter settings")
    active=result["enemy.txt"]
    require(not active["template_ids_missing"],"configured template missing")
    return dict(ticket=TICKET,definition=definition,source_tables=result,
                configured=["enemy.txt","enemybase.txt","group1.txt","encount.txt"],
                alternate_compared_against_configured_base=True,
                starter_ids=list(birth.PRESENT),starter_ticket=False,
                source_layout="retained enemy/group/encounter projection",
                raw_probability_not_scaled=True,actual_battle=False,actual_drop=False,
                actual_ticket_obtained=False,production_handler_enabled=False,save_modified=False)
