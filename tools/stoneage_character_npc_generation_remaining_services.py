"""Seven remaining generation service sources, with existing role parsers.

Verify original stock/item identities, healer parameter grammar and record
configuration. No service execution or inferred prices, no quest activation.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_interactions import audit as audit_prior
from tools.stoneage_character_npc_generation_new_interactions import audit as audit_new
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_character_npc_shop_reference import stock_rows
from tools.stoneage_item05_shop_stock import parse_argument,parse_table
from tools.stoneage_preserved_item_shop_r44 import EXPECTED
from tools.stoneage_character_npc_recovery_runtime import parse_window_config
from tools.stoneage_character_npc_recordpoint_runtime import parse_config

def digest(raw):return sha256(raw).hexdigest()

def inspect(role,data,table):
    if role=="ItemShop":
        parsed=parse_argument(data)
        tokens=[] if parsed is None else [[v,v] if type(v) is int else v for v in parsed["tokens"]]
        stock=stock_rows(tokens,table)
        return dict(has_source_list=parsed is not None,stock_slot_counts=dict(Counter(s for _,s in stock)),
                    unique_stock_ids=len({i for i,_ in stock}),
                    source_stock_sha256=digest(json.dumps(stock,separators=(",",":")).encode()),
                    purchase_enabled=False,sale_enabled=False)
    if role=="WindowHealer":
        cfg=parse_window_config(data)
        return dict(parameter_grammar="QUALIFIED" if cfg is not None else "HELD",
                    parsed_config=list(cfg) if cfg is not None else None,
                    service_execution_enabled=False)
    if role=="SavePoint":
        cfg,reason=parse_config(data)
        options=[] if cfg is None else cfg["options"]
        return dict(parameter_disposition=reason,source_config=cfg,
                    item_identity_counts=dict(Counter("DEFINED" if i in table and not table[i]["marked"] else "HELD"
                                                      for opt in options for i,n in opt)),
                    registration_enabled=False)
    raise ValueError("unsupported source role")

def run(npc,setup,itemset):
    old=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-INTERACTIONS-CI-20261223.json","1cda642e8413ed5d3b0b7a635514aa1827e26ab9")
    new=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json","c8128e0e80fc9fd571d8c73fa942d82c90c710bb")
    prior=audit_prior(npc);later=audit_new(npc)
    require(prior==old["result"] and later==new["result"],"exact original interaction receipts")
    rows=[r for r in prior["rows"]+later["rows"] if r["role"] in ("ItemShop","WindowHealer","SavePoint")]
    require(len(rows)==7 and Counter(r["role"] for r in rows)=={"ItemShop":3,"WindowHealer":3,"SavePoint":1},"exact remaining seven roles")
    for p,k in ((setup,"setup.cf"),(itemset,"data/itemset.txt")):
        raw=Path(p).read_bytes();require((len(raw),digest(raw))==EXPECTED[k],"exact configured original table")
    table=parse_table(Path(itemset).read_bytes())
    require(len(table)==13254 and sum(not x["marked"] for x in table.values())==13252,"original item table extent")
    npc=Path(npc).resolve();index=read(next(iter(PINS)));source=indexed(index["create_rows"]);files={r[0]:r for r in index["source_files"]}
    out=[]
    for row in rows:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        p=owner_path(npc,ref);raw=p.read_bytes();f=files[ref]
        require((len(raw),digest(raw))==(f[1],f[2]) and digest(raw[s[2]:s[3]])==row["block_sha256"],"exact original create")
        entries=list(iter_blocks(p))[ordinal]
        refs=[value for field,value in entries if field==b"enemy"]
        require(len(refs)==1,"original unique argument")
        payload=refs[0].partition(b"|")[2]
        arg=row["argument_ref"]
        if arg is None:
            require(row["role"]=="WindowHealer" and row["argument_kind"]=="INLINE" and not s[15],"exact inline healing source")
            data=payload
        else:
            require(payload==b"file:"+arg.encode("ascii") and s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",row["argument_sha256"]]],"exact original parameter")
            data=owner_path(npc,arg).read_bytes()
            require((len(data),digest(data))==(files[arg][1],files[arg][2]),"original parameter file identity")
        require(digest(data)==row["argument_sha256"],"accepted argument identity")
        out.append(dict(key=list(key),floor=row["floor"],role=row["role"],argument_sha256=digest(data),
                        **inspect(row["role"],data,table)))
    return dict(schema="stoneage.character-npc.generation-remaining-services.r1",source_rows=len(out),rows=out,
                qualified_healer_grammar=sum(r.get("parameter_grammar")=="QUALIFIED" for r in out),
                source_stock_lists=sum(r.get("has_source_list") is True for r in out),
                new_live_interactions=0,service_execution_enabled=False,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","setup","itemset"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.npc,a.setup,a.itemset),sort_keys=True))
