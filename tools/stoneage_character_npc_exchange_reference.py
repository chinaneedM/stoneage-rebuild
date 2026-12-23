"""Exact source-bound ExChangeMan reference windows; no quest or mutation.

Use the frozen derived original script catalogue, original create/argument
identity, and configured item table. Literal references are not resolved
eligibility, quantities, branch selection or executable quest instructions.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_text_reference import owner_path,reference_tag
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_item05_shop_stock import parse_table
from tools.stoneage_preserved_item_shop_r44 import EXPECTED

CATALOGUE="STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB="52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"

def require(ok,reason):
    if not ok:raise ValueError(reason)

def digest(raw):return sha256(raw).hexdigest()

def frozen_catalogue():
    raw=(ROOT/CATALOGUE).read_bytes()
    require(len(raw)==1321481 and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==CATALOGUE_BLOB,
            "frozen exchange source catalogue identity")
    c=json.loads(raw)
    require(len(c["source_creation_references"])==315 and len(c["source_scripts"])==295 and
            len(c["source_event_blocks"])==1349,"frozen source catalogue denominator")
    return c

def classify_block(block):
    # Eligibility is deliberately not evaluated. Event identifiers alone are
    # not sufficient to prove an isolated exchange.
    if not block["source_End_found"] or block["raw_type"] not in ("ACCEPT","REQUEST","MESSAGE","CLEAN"):
        return "SOURCE_CONTROL_HELD"
    keys=set(block["source_operations"]);conditions=set(block["condition_keywords"])
    if block["raw_type"]!="ACCEPT":
        return "NON_ACCEPT_SOURCE_BRANCH"
    if (block["event_number"] != -1 or block["end_set_flags"] or block["has_noninteger_operation_arguments"] or
            keys-{"EVENT","EventNo","TYPE","GetItem","DelItem"} or conditions-{"ITEM","LV"}):
        return "COMPLEX_ACCEPT_SOURCE_BRANCH"
    refs=block["item_numeric_refs"]
    if refs.get("GetItem") and refs.get("DelItem"):
        return "ITEM_ONLY_ACCEPT_REVIEW"
    return "OTHER_ACCEPT_SOURCE_BRANCH"

# Exact historical parser ordinal drift, independently crosschecked against
# immutable original source slices, floor, graphic, birth and parameter SHA.
PORU_CORRECTIONS = [
    [14,"cee9b2dd9588ba9a615e692203a710e59fb8a13e4a2c2aef611c414cdd3e5016",5541,16018,[13,7,1,1],"poru/mary11","ce3482dffc872543cc8b1d213eeb6d18b7f2d05aedf5c8e284b5dd68beb7d998"],
    [15,"9a3be8053b8eff900544a43fedec5553ed4d10bb4d058f9fcf108e5bad598ee7",5541,16001,[44,7,1,1],"poru/mary12","49ba6c89253683ed84bfc0d1118c79c9f9ec62a6010ee93e35f8645ed493be30"],
    [16,"935311e95bd5747a8e0838d7d9b44580ba02cd71e9464b38c89945d6b5b13356",5532,100432,[30,32,1,1],"poru/mary13","be9503d3ada4d75de2708618c14d1e9a1dbca377c81a01d6f3c89bee43278b7a"],
    [17,"29251a02aa595e494a75ce1a94b3f958ca5b21e0c3a98e556ad86d5a8751a0c3",5532,100036,[32,16,1,1],"poru/mary14","ca99f0e24e6490781cfce163b8cb27f91fa8d8cb90dedf50688a4f7ee7f2d8ba"],
    [18,"d5080f93447e37974cc424f2881c9649bef6091a1d8d47b58861df1a9b570a52",5535,100036,[8,9,1,1],"poru/mary15","740ffacaea663243e7e736981fc51feeb3a2fea9f1c2c4c4e4d7df3ba08dcde1"],
    [19,"6a865b05bd4c6bf45703ca51a7b31db64801b073c7f8e2230d1ab7fed170c96f",5537,100036,[2,4,1,1],"poru/mary16","f0326c0a036751206f7982b9b34475a1205ca876e6c6f99b7dc2d61aa588f403"],
]
PORU_CREATE_SHA="a4d45f6d6c153cb545e8a278374ad92a556822085d17ad13c811ef7832de469c"

def corrected_additional_create(creates,key,src,file_sha,arg,argsha):
    if key[0]!="poru/poru02.create" or key[1] not in range(14,20):
        return creates.get(key),False
    ordinal,block,floor,graphic,born,path,sha=PORU_CORRECTIONS[key[1]-14]
    require(key[1]==ordinal and src[4]==block and src[5]==floor and src[6]==graphic and src[8]==born
            and file_sha==PORU_CREATE_SHA and (arg,argsha)==(path,sha),"exact original corrected exchange source")
    archived=creates[(key[0],ordinal+1)]
    require(archived["create_source_sha"]==file_sha and archived["floorid"]==floor
            and archived["graphic_alias_numeric"]==graphic and archived["borncenter_numeric"]==born
            and archived["original_script_path"]==path and archived["original_script_sha"]==sha,
            "exact historical shifted exchange correspondence")
    return archived,True

def load_exchanges(npc,setup,itemset,activity,visual_rows,*,admitted_keys,extra_functions=None):
    npc=Path(npc).resolve()
    a=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    for path,k in ((setup,"setup.cf"),(itemset,"data/itemset.txt")):
        raw=Path(path).read_bytes()
        require((len(raw),digest(raw))==EXPECTED[k],"configured original setup/itemset identity")
    table=parse_table(Path(itemset).read_bytes())
    require(len(table)==13254,"configured original item table extent")
    c=frozen_catalogue()
    creates={}
    for row in c["source_creation_references"]:
        key=(row["create_source_path"],row["create_brace_ordinal"])
        require(key not in creates,"duplicate frozen create key")
        creates[key]=row
    scripts={x["path"]:x for x in c["source_scripts"]}
    require(len(scripts)==295,"unique script paths")
    blocks=defaultdict(list)
    for block in c["source_event_blocks"]:blocks[block["script_path"]].append(block)
    index=read(next(iter(PINS)));source=indexed(index["create_rows"])
    files={x[0]:x for x in index["source_files"]}
    visuals={tuple(x["key"]):x for x in visual_rows}
    functions=[x for x in a["function_rows"] if x[3]=="ExChangeMan"]
    if extra_functions is not None:
        require(len(extra_functions) in (22,38) and all(len(x)==10 and x[3]=="ExChangeMan" for x in extra_functions)
                and len({tuple(x[:2]) for x in extra_functions})==len(extra_functions)
                and not {tuple(x[:2]) for x in extra_functions}&{tuple(x[:2]) for x in functions},"disjoint exact additive function scope")
        functions=list(extra_functions)
    require(len(functions)==(266 if extra_functions is None else len(extra_functions)) and {tuple(x[:2]) for x in functions}<=set(admitted_keys),"exchange admitted source denominator")
    out={};counts=Counter();types=Counter();ids=set();missing=set();seen_scripts=set();cache={};script_cache={}
    for ref,ordinal,floor,role,area,status,arg,argsha,tref,ti in functions:
        key=(ref,ordinal);row=visuals[key];src=source[key]
        require(status=="EXACT_FILE" and row["role"]==role and row["floor"]==floor and src[5]==floor,"exact exchange visual source")
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"original create identity")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,entries=cache[ref]
        require(digest(raw[src[2]:src[3]])==src[4],"original exchange create block")
        fields=dict(entries[ordinal]);refs=[v for k,v in entries[ordinal] if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"original exchange file assignment")
        require([arg,"EXACT_SAME_NPC_SUBTREE_PATH",argsha] in src[15],"original exchange source link")
        label=fields[b"name"].decode("cp950","strict").strip()
        require(bool(label),"exchange name present")
        if arg not in script_cache:
            script=owner_path(npc,arg).read_bytes();pin=files[arg]
            require((len(script),digest(script))==(pin[1],pin[2]) and pin[2]==argsha,"original script identity")
            script.decode("cp950","strict")
            script_cache[arg]=(script,argsha)
        script,sh=script_cache[arg]
        require(sh==argsha,"shared script identity")
        if extra_functions is None:
            archived=creates.get(key)
        else:
            archived,corrected=corrected_additional_create(creates,key,src,files[ref][2],arg,argsha)
            if corrected:counts["corrected_historical_ordinals"]+=1
        if archived is None:
            # Original file is known, but no archived section indexing may be
            # borrowed from another create row merely because the path agrees.
            counts["unindexed_create"]+=1
            out[key]=dict(row,name=label,sections=[],indexed=False)
            continue
        require(archived["create_source_sha"]==files[ref][2] and archived["original_script_path"]==arg and
                archived["original_script_sha"]==argsha and archived["floorid"]==floor,"frozen create/source correspondence")
        require(arg in scripts and scripts[arg]["original_sha256"]==argsha and scripts[arg]["original_size"]==len(script),"frozen script identity")
        sections=[];seen_scripts.add(arg)
        physical=script.splitlines()
        ordered=sorted(blocks[arg],key=lambda b:b["script_block_ordinal"])
        require([b["script_block_ordinal"] for b in ordered]==list(range(len(ordered))),"script block order")
        for b in ordered:
            require(b["source_file_sha"]==argsha,"frozen section source identity")
            i=b["source_type_line"]-1
            require(0<=i<len(physical),"source TYPE line extent")
            # Validate exact source anchor without interpreting surrounding
            # fields or choosing a branch at runtime.
            line=physical[i].strip().partition(b"|")[0].strip()
            k,sep,v=line.partition(b":")
            require(k.strip()==b"TYPE" and sep and v.strip().decode("ascii","strict")==b["raw_type"],"source TYPE anchor")
            status=classify_block(b);counts[status]+=1;types[b["raw_type"]]+=1
            literal={}
            for field,values in sorted(b["item_numeric_refs"].items()):
                require(isinstance(values,list) and all(type(n) is int for n in values),"literal numeric reference extent")
                items=[]
                for n in values:
                    ids.add(n);item=table.get(n)
                    if item is None or item["marked"]:missing.add(n)
                    items.append((n,item["name"] if item is not None and not item["marked"] else None))
                literal[field]=items
            sections.append(dict(number=b["script_block_ordinal"]+1,source_line=b["source_type_line"],
                                 branch=b["raw_type"],classification=status,
                                 condition_keywords=tuple(sorted(b["condition_keywords"])),
                                 operation_keys=tuple(sorted(b["source_operations"])),literal=literal))
        require(bool(sections),"archived script has no TYPE sections")
        out[key]=dict(row,name=label,sections=sections,indexed=True)
    require(len(out)==len(functions),"complete source references")
    if extra_functions is not None:
        require(all(x["indexed"] for x in out.values()) and counts["corrected_historical_ordinals"]==(6 if len(out)==38 else 4),"exact additional archive coverage")
    return out,dict(schema="stoneage.character-npc.exchange-reference.r1",
                    source_rows=len(out),source_floors=len({x["floor"] for x in out.values()}),
                    indexed_create_rows=sum(x["indexed"] for x in out.values()),
                    distinct_indexed_scripts=len(seen_scripts),section_class_counts=dict(counts),
                    section_type_counts=dict(types),distinct_literal_item_ids=len(ids),
                    undefined_or_marked_item_ids=len(missing),condition_execution=False,
                    exchange_mutation=False,quest_unlocked=False,user_save_modified=False,raw_assets_published=False)

def exchange_tag(key):return "npc_exchange_"+reference_tag(key)

def exchange_text(row):
    lines=["原始交换参数参考（不是当前可执行交换或任务提示）",""]
    if not row["indexed"]:
        lines.append("原件身份已核对；未取得对应源块索引，不猜测交换内容。")
    for b in row["sections"]:
        lines.append(f'源块 {b["number"]} · 行 {b["source_line"]} · {b["branch"]}')
        lines.append("条件类别："+("、".join(b["condition_keywords"]) or "未记录"))
        lines.append("原始操作字段："+("、".join(b["operation_keys"]) or "未记录"))
        for field,values in b["literal"].items():
            if values:
                lines.append(field+" 字面编号："+ "、".join(f'{name or "原表未定义/隔离"} (#{n})' for n,name in values))
        lines.append("仅列源字段；未解析完整条件、数量、执行顺序及当前资格。")
        lines.append("")
    lines.append("不扣除/发放物品、宠物、石币，不写入事件标志或存档，不执行传送。")
    return "\n".join(lines)

def show_exchange(root,row):
    import tkinter as tk
    from tkinter import ttk
    win=tk.Toplevel(root);win.title(row["name"]+" · 原始交换参考");win.transient(root)
    frame=ttk.Frame(win,padding=8);frame.pack(fill="both",expand=True)
    text=tk.Text(frame,width=68,height=20,wrap="word")
    bar=ttk.Scrollbar(frame,orient="vertical",command=text.yview);text.configure(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y");text.pack(side="left",fill="both",expand=True)
    text.insert("1.0",exchange_text(row));text.configure(state="disabled")
    ttk.Button(win,text="确定",command=win.destroy).pack(pady=6)
    return win,text

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","setup","itemset","activity","spawn","graphics"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true");a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    cat=exact(a.activity.read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    exchanges,result=load_exchanges(a.npc,a.setup,a.itemset,a.activity,rows,admitted_keys={tuple(x[:2]) for x in cat["function_rows"]})
    if a.tk_smoke:
        import tkinter as tk
        root=tk.Tk();root.withdraw();checked=0
        try:
            for row in exchanges.values():
                win,widget=show_exchange(root,row)
                require(widget.get("1.0","end-1c")==exchange_text(row) and widget.cget("state")=="disabled","actual read-only exchange window")
                win.destroy();checked+=1
            require(checked==266,"actual exchange window extent")
        finally:root.destroy()
        result["actual_tk_exchange_windows"]=checked
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
