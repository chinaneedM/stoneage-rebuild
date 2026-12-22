"""Read-only owner-local ItemShop stock reference for exact admitted NPCs.

No inferred stock, alternate item table, purchase/sale, price computation or
native window claim. Original names and raw fields remain owner-local.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_text_reference import owner_path,reference_tag
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_item05_shop_stock import parse_argument,parse_table
from tools.stoneage_preserved_item_shop_r44 import EXPECTED,inventory_tokens

ACTIVITY_BYTES=347717
ACTIVITY_SHA="45158226a53a784f34530a25d865f5530a0d1a642f77de282f5ce2b867dc7f9a"
STOCK_SHA="707205893fbc4500063211864d973f52d6f099088f5a49a21a7953c4e380e15a"

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def stock_rows(tokens,table):
    result=[]
    require(sum(hi-lo+1 for lo,hi in tokens)<=1000,"source stock expansion budget")
    for lo,hi in tokens:
        for item in range(lo,hi+1):
            rec=table.get(item)
            status="MISSING" if rec is None else "MARKED" if rec["marked"] else "DEFINED"
            result.append([item,status])
    return result

def load_shops(npc,setup,itemset,activity,visual_rows,*,admitted_keys):
    npc=Path(npc).resolve()
    catalogue=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    setup_raw=Path(setup).read_bytes()
    require((len(setup_raw),digest(setup_raw))==EXPECTED["setup.cf"],"original setup identity")
    configured={}
    for line in setup_raw.splitlines():
        line=line.split(b"#",1)[0]
        if b"=" not in line:continue
        key,value=(v.strip().lower() for v in line.split(b"=",1))
        if key in (b"itemset3file",b"itemset4file",b"itemset5file",b"itemset6file"):
            require(key not in configured,"duplicate itemset configuration")
            configured[key]=value
    require(len(configured)==4 and set(configured.values())=={b"data/itemset.txt"},"actual configured itemset")
    raw=Path(itemset).read_bytes()
    require((len(raw),digest(raw))==EXPECTED["data/itemset.txt"],"configured item table identity")
    table=parse_table(raw)
    from tools.stoneage_preserved_item_shop_r44 import parse_items
    from tools.stoneage_character_npc_purchase_runtime import offers_for,unknown_argument_keys
    from tools.stoneage_character_npc_sale_runtime import qualify_sale,sale_candidates
    full_items,_=parse_items(raw)
    buy_counts=Counter();unknown_keys=Counter();sale_counts=Counter()
    require(len(table)==13254 and sum(not x["marked"] for x in table.values())==13252,"original table extent")
    index=read(next(iter(PINS)));source=indexed(index["create_rows"])
    files={x[0]:x for x in index["source_files"]}
    visuals={tuple(x["key"]):x for x in visual_rows}
    functions=[x for x in catalogue["function_rows"] if x[3]=="ItemShop"]
    require(len(functions)==212 and len({x[6] for x in functions})==209,"shop source denominator")
    require({tuple(x[:2]) for x in functions}<=set(admitted_keys),"shop source not admitted")
    shops={};manifest=[];counts=Counter();ids=set();defined=set();cache={}
    for ref,ordinal,floor,role,area,status,arg,argsha,tref,ti in functions:
        key=(ref,ordinal);row=visuals[key];s=source[key]
        require(status=="EXACT_FILE" and row["role"]==role and row["floor"]==floor and s[5]==floor,"shop visual source identity")
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"original create identity")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,blocks=cache[ref]
        require(digest(raw[s[2]:s[3]])==s[4],"original shop block identity")
        entries=blocks[ordinal];fields=dict(entries)
        refs=[v for k,v in entries if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"original shop reference")
        label=fields[b"name"].decode("cp950","strict").strip()
        require(bool(label),"shop name present")
        argraw=owner_path(npc,arg).read_bytes();pin=files[arg]
        require((len(argraw),digest(argraw))==(pin[1],pin[2]) and pin[2]==argsha,"original shop argument identity")
        require([arg,"EXACT_SAME_NPC_SUBTREE_PATH",argsha] in s[15],"original shop source link")
        parsed=parse_argument(argraw)
        if parsed is None:
            tokens=[];counts["no_list"]+=1
        else:
            tokens=[[v,v] if type(v) is int else v for v in parsed["tokens"]]
            counts["stock"]+=1
        slots=stock_rows(tokens,table)
        ids.update(i for i,_ in slots)
        defined.update(i for i,st in slots if st=="DEFINED")
        counts.update(st for _,st in slots)
        if sum(st=="DEFINED" for _,st in slots)>33:counts["defined_over33"]+=1
        items=[dict(item_id=i,status=st,source=table[i] if st=="DEFINED" else None) for i,st in slots]
        shops[key]=dict(row,name=label,items=items,has_list=parsed is not None)
        offers,reason=offers_for(shops[key],argraw,full_items,argsha)
        shops[key]["ordinary_offers"]=offers
        config,disposition=qualify_sale(argraw)
        shops[key]["ordinary_sale_config"]=config
        sale_counts[disposition]+=1
        buy_counts[reason]+=1
        if reason=="unknown_or_special_fields":unknown_keys.update(unknown_argument_keys(argraw))
        manifest.append([ref,ordinal,floor,arg,argsha,tokens,slots])
    checksum=digest(json.dumps(sorted(manifest),separators=(",",":"),ensure_ascii=True).encode())
    require(counts=={"stock":183,"no_list":29,"DEFINED":2120,"MISSING":21,"defined_over33":2} and
            len(ids)==1059 and len(defined)==1038 and checksum==STOCK_SHA,"exact shop stock partition")
    acquired={}
    for row in shops.values():
        for i,o in row['ordinary_offers'].items():
            if i in acquired:
                require(dict(o.item_view)==dict(acquired[i].item_view) and o.base_cost==acquired[i].base_cost,'global item source identity')
            else:acquired[i]=o
    for row in shops.values():
        row['ordinary_sale_candidates']=sale_candidates(row['ordinary_sale_config'],acquired)
    return shops,dict(schema="stoneage.character-npc.itemshop-reference.r1",shops=len(shops),floors=len({v["floor"] for v in shops.values()}),
                      source_counts=dict(counts),unique_stock_ids=len(ids),defined_stock_ids=len(defined),
                      stock_manifest_sha256=checksum,original_names_published=False,
                      native_stock_limit_verified=False,actual_sale_price_computed=False,purchase_enabled=False,
                      ordinary_candidate_shops=sum(bool(v['ordinary_offers']) for v in shops.values()),
                      ordinary_candidate_offers=sum(len(v['ordinary_offers']) for v in shops.values()),
                      ordinary_candidate_dispositions=dict(buy_counts),
                      ordinary_sale_candidate_shops=sum(bool(v['ordinary_sale_candidates']) for v in shops.values()),
                      ordinary_sale_candidate_pairs=sum(len(v['ordinary_sale_candidates']) for v in shops.values()),
                      ordinary_sale_dispositions=dict(sale_counts),
                      unknown_purchase_argument_keys=dict(unknown_keys.most_common(32)),
                      user_save_modified=False,quest_unlocked=False)

def shop_tag(key):return "npc_shop_"+reference_tag(key)

def stock_text(row):
    lines=["原始货单参考（不是实际可购清单或成交价）",""]
    if not row["has_list"]:lines.append("原始配置无 ItemList，不推测商品。")
    for n,item in enumerate(row["items"],1):
        i=item["item_id"];s=item["source"]
        if s is None:lines.append(f"{n}. #{i} — 原表未定义或隔离")
        else:lines.append(f'{n}. {s["name"]}  (#{i})  原始基础价字段：{s["cost"]}')
    lines.extend(["","货单本身不执行交易；仅通过单独门禁的普通购买/出售按钮可在确认后变更游戏状态。特殊条件仍隔离。"])
    return "\n".join(lines)

def show_stock(root,row,*,buy=None,sell=None):
    import tkinter as tk
    from tkinter import ttk
    win=tk.Toplevel(root);win.title(row["name"]+" · 原始货单参考")
    win.transient(root)
    frame=ttk.Frame(win,padding=8);frame.pack(fill="both",expand=True)
    text=tk.Text(frame,width=64,height=18,wrap="word")
    bar=ttk.Scrollbar(frame,orient="vertical",command=text.yview);text.configure(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y");text.pack(side="left",fill="both",expand=True)
    text.insert("1.0",stock_text(row));text.configure(state="disabled")
    if buy is not None and row.get("ordinary_offers"):
        ttk.Button(win,text="购买一件（单机参考）",command=buy).pack(pady=4)
    if sell is not None and row.get("ordinary_sale_candidates"):
        ttk.Button(win,text="出售一件（单机参考）",command=sell).pack(pady=4)
    ttk.Button(win,text="确定",command=win.destroy).pack(pady=6)
    return win,text

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","setup","itemset","activity","spawn","graphics"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true");a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    catalogue=exact(a.activity.read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    shops,result=load_shops(a.npc,a.setup,a.itemset,a.activity,rows,admitted_keys={tuple(x[:2]) for x in catalogue["function_rows"]})
    if a.tk_smoke:
        import tkinter as tk
        root=tk.Tk();root.withdraw();checked=0
        try:
            for row in shops.values():
                win,text=show_stock(root,row)
                require(text.get("1.0","end-1c")==stock_text(row) and text.cget("state")=="disabled","actual Tk read-only stock text")
                win.destroy();checked+=1
            require(checked==212,"actual stock window extent")
        finally:root.destroy()
        result["actual_tk_stock_windows"]=checked
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
