"""Find original acquisition candidates for the eight courier item IDs.

Read exact preserved NPC inventory and original enemy tables. Numeric mentions
are not acquisitions. No original text or row payload leaves the runner.
"""
import argparse
from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import re

from tools.stoneage_character_npc_enemy_reference import tables,catalogue

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
PINS={"STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json":"a088b61a3212f7049e7793f587123ffb29bebad7",
      "STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json":"3bde3b7df43725f28cdac355823667a0ba87e9b1",
      "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-23-NPC-ITEM-TRANSFERS-R1.json":"6b31accf02b95c63faa88a6055d99a78341eb099"}
IDS=(2622,2623,2624,2625,4212,4224,12874,12879)
TOKEN=re.compile(rb"(?<![0-9])(?:"+b"|".join(str(i).encode() for i in IDS)+rb")(?![0-9])")
FIELD=re.compile(rb"^([A-Za-z][A-Za-z0-9_]{0,39})\s*[:=]\s*(.*)$")
GRANTS={b"getitem",b"additem",b"getranditem",b"additem2",b"giveitem"}
def require(ok,why):
    if not ok:raise ValueError(why)
def pin(name):
    raw=(ROOT/name).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==PINS[name],"source index changed")
    return json.loads(raw)
def scan(raw):
    counts=Counter();candidates=[]
    for line_no,line in enumerate(raw.splitlines(),1):
        if line.lstrip().startswith((b"#",b"//",b";")):continue
        for token in line.split(b"|"):
            m=FIELD.fullmatch(token.strip());key=m[1].lower() if m else b"<unclassified>"
            value=m[2] if m else token
            ids=sorted({int(x[0]) for x in TOKEN.finditer(value)})
            for i in ids:
                counts[(i,key.decode("ascii"))]+=1
                if key in GRANTS or key==b"itemlist":
                    candidates.append(dict(item=i,field=key.decode("ascii"),line=line_no,token_sha256=sha256(token).hexdigest()))
    return counts,candidates
def audit(npc,setup,data):
    index=pin(next(iter(PINS)));root=Path(npc).resolve();counts=Counter();candidates=[]
    for ref,n,digest,*_ in index["source_files"]:
        p=(root/ref).resolve()
        require(p.is_relative_to(root) and p.is_file(),"private NPC source absent")
        raw=p.read_bytes();require(len(raw)==n and sha256(raw).hexdigest()==digest,"private NPC source changed")
        found,rows=scan(raw);counts.update(found)
        for row in rows:candidates.append(dict(path=ref,**row))
    require(len(index["source_files"])==2205,"exact NPC source scope")
    shop=pin("STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json")
    shop_hits=[dict(path=x["path"],item=i) for x in shop["shop_argument_rows"] for i in IDS if i in x["expanded_candidate_IDs_not_proven_runtime"]]
    transfer=pin("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-23-NPC-ITEM-TRANSFERS-R1.json")
    grants=[]
    for f in transfer["files"]:
        for op in f[6]:
            if op[1].lower().encode() not in GRANTS:continue
            for slot in op[5]:
                for component in slot[2]:
                    if component[3] in IDS:grants.append(dict(path=f[0],line=op[0],field=op[1],item=component[3]))
    active,pairs=tables(data,setup,catalogue())
    drops=[];pet_candidates=[]
    for ename,bname,instances,bases in pairs:
        for enemy,rows in instances.items():
            for row in rows:
                for n in range(1,11):
                    if row["ITEM"+str(n)] in IDS:
                        drops.append(dict(table=ename,enemy=enemy,template=row["TEMPNO"],item=row["ITEM"+str(n)],probability_literal=row["ITEMPROB"+str(n)],slot=n))
                if row["TEMPNO"] in (13,292):
                    pet_candidates.append(dict(table=ename,enemy=enemy,template=row["TEMPNO"],level_min=row["LV_MIN"],level_max=row["LV_MAX"]))
    require(len(candidates)<=300 and len(drops)<=300 and len(pet_candidates)<=300,"candidate extent")
    return dict(schema="stoneage.quest.courier.acquisition-candidates.r1",npc_files=2205,shop_argument_files=len(shop["shop_argument_rows"]),
                transfer_files=len(transfer["files"]),numeric_mentions=[dict(item=k[0],field=k[1],count=v) for k,v in sorted(counts.items())],
                npc_grant_or_shop_candidates=candidates,shop_expanded_candidates=shop_hits,transfer_grant_candidates=grants,
                enemy_drop_candidates=drops,pet_variant_candidates=pet_candidates,active_tables=list(active),
                actual_acquisition_executed=False,combat_unlocked=False,source_text_published=False)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("npc","setup","data"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.npc,a.setup,a.data),sort_keys=True))
