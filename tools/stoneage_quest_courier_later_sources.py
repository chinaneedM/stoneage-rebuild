"""Source-only later courier stage acquisition boundaries.

Inspect the actual original item atom vectors (not an asserted crafting recipe)
and the exact active encounter/group/enemy/template habitat graph for level-one
pet candidates. No cooking, capture, combat, item granting or save writes.
"""
import argparse
from hashlib import sha1,sha256
import json
from pathlib import Path
from tools.stoneage_preserved_item_shop_r44 import parse_items,EXPECTED,INDEX
from tools.stoneage_encount_chain_probe import setup_values,clean_rows

ROOT=Path(__file__).resolve().parents[1]/"research/recovered"
HABITAT="STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-20-ENCOUNTER-HABITAT-SOURCE-R1.json"
COOK="STONEAGE-O75-ORIGINAL-COOKING-CRAFTING-NPC-SOURCE-R1.json"
PINS={HABITAT:"f7203fd28bc1f8cb9d1edf08d08579123df053e9",COOK:"71038e470b5334c080d4a910031b81442cbe2bc8"}
ITEMS=(4212,4224,12874,12879)
PETS=(13,292)

def require(ok,why):
    if not ok:raise ValueError(why)
def pinned(root,name):
    raw=(Path(root)/name).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==PINS[name],"source receipt")
    return json.loads(raw)
def atom_vector(cols):
    out=[]
    for i in range(5):
        atom=cols[INDEX["ingname"+str(i)]].strip();value=cols[INDEX["ingvalue"+str(i)]].strip()
        if atom:
            require(value and value.lstrip(b"-").isdigit(),"noninteger atom field")
            out.append((atom,int(value)))
    return out
def habitat_candidates(h):
    templates={x["id"]:x for x in h["source_templates"]}
    enemies={x["id"]:x for x in h["source_enemy_instances"] if x["template"] in PETS and
             x["raw_level_fields_5_6"]==["1","1"] and templates[x["template"]]["raw_petflag"]==1}
    groups={g["id"]:g for g in h["source_resolved_groups"]}
    out=[]
    for a in h["source_areas"]:
        for slot,gid,prob,status in a["group_slots"]:
            if gid not in groups or int(prob or 0)<=0 or status!="GROUP_FOUND":continue
            g=groups[gid]
            for es,eid,weight,es_status in g["enemy_slots"]:
                if eid not in enemies or int(weight or 0)<=0 or es_status!="INSTANCE_FOUND":continue
                e=enemies[eid]
                out.append(dict(template=e["template"],enemy=eid,group=gid,area=a["id"],floor=a["floor"],
                                rectangle=a["raw_rectangle"],area_group_weight_literal=prob,group_enemy_weight_literal=weight,
                                group_item_conditions=g["raw_fields_2_3"],source_level=e["raw_level_fields_5_6"]))
    return out
def audit(data,setup,root=ROOT):
    data=Path(data);setup=Path(setup)
    h=pinned(root,HABITAT);c=pinned(root,COOK)
    for name,row in h["source_files"].items():
        raw=(setup if name=="setup.cf" else data/name).read_bytes()
        require((len(raw),sha256(raw).hexdigest())==(row["size_bytes"],row["sha256"]),"original encounter table changed")
    conf=setup_values(setup)
    for k,n in (("encountfile","encount.txt"),("groupfile","group1.txt"),("enemyfile","enemy.txt"),("enemybasefile","enemybase.txt")):
        require(Path(conf[k].replace("\\","/")).name==n,"active encounter file mismatch")
    item_raw=(data/"itemset.txt").read_bytes()
    require((len(item_raw),sha256(item_raw).hexdigest())==EXPECTED["data/itemset.txt"],"itemset SHA")
    atom_raw=(data/"itematom.txt").read_bytes();pin=c["actual_extracted_source_files"]["itematom.txt"]
    require((len(atom_raw),sha256(atom_raw).hexdigest())==(pin["bytes"],pin["sha256"]),"itematom SHA")
    atoms={}
    for row in clean_rows(data/"itematom.txt"):
        if len(row)>=2:
            require(row[0] not in atoms,"duplicate atom name")
            atoms[row[0]]=row[1]
    items,_=parse_items(item_raw)
    result=[]
    for iid in ITEMS:
        row=items[iid];cols=row[3];vector=atom_vector(cols)
        entries=[]
        for atom,value in vector:
            require(atom in atoms,"unknown source atom")
            count=sum(1 for v in items.values() if any(v[3][INDEX["ingname"+str(i)]].strip()==atom for i in range(5)))
            entries.append(dict(atom=atom.decode("cp950","strict"),source_value=value,
                                source_atom_flag=atoms[atom].decode("ascii","strict"),item_rows_with_atom=count))
        result.append(dict(item=iid,name=cols[INDEX["name"]].decode("cp950","strict"),
                           source_row_sha256=sha256(row[2]).hexdigest(),source_atom_vector=entries,
                           has_init=bool(cols[INDEX["initfunc"]].strip()),has_use=bool(cols[INDEX["usefunc"]].strip())))
    pets=habitat_candidates(h)
    require({(p["template"],p["enemy"],p["group"],p["area"],p["floor"]) for p in pets}=={(13,160,124,38,100),(292,398,282,138,200)},"exact habitat graph")
    return dict(schema="stoneage.quest.courier.later-acquisition-sources.r1",items=result,pet_habitats=pets,
                atom_values_are_proven_recipe_quantities=False,craft_executed=False,capture_executed=False,combat_unlocked=False,
                original_source_rows_published=False,save_modified=False)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--data",type=Path,required=True);p.add_argument("--setup",type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.data,a.setup),sort_keys=True,ensure_ascii=False))
