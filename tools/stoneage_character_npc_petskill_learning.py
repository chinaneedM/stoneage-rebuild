"""Bounded local pet-skill instruction: append one source-backed skill only.

No skill effects, slot replacement, pet capture, sale or boarding. If the
owner-local active original table is absent, retain reference-only behavior.
"""
from collections import Counter
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import re

from tools.stoneage_preserved_pet_skill_r45 import EXPECTED,skill_config
from tools.stoneage_recovered25_petskill_runtime import Recovered25PetSkillRuntime,Recovered25PetSkillEntry
from tools.stoneage_character_npc_enemy_reference import catalogue,tables
from tools.stoneage_singleplayer_domain import PetSlot,PetActor,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

def require(ok,why):
    if not ok:raise ValueError(why)

def parse_skillshop(raw):
    if b"\x00" in raw:return None
    fields={}
    for line in raw.splitlines():
        if line.lstrip().startswith(b"#"):continue
        key,sep,value=line.partition(b":")
        if sep and key.strip() in (b"pet_skill",b"skill_rate"):
            key=key.strip()
            if key in fields:return None
            fields[key]=value.strip()
    rate=fields.get(b"skill_rate",b"")
    ids=fields.get(b"pet_skill",b"")
    if not re.fullmatch(rb"[0-9]{1,2}(?:\.[0-9]{1,3})?",rate):return None
    if len(ids)>255 or not re.fullmatch(rb"[0-9]+(?:,[0-9]+)*,?",ids):return None
    ids=tuple(map(int,ids.rstrip(b",").split(b",")))
    rate=float(rate)
    if not 0<rate<=10 or len(ids)!=len(set(ids)):return None
    return rate,ids

def learning_table(raw):
    """Six text columns, ID/FIELD/TARGET/USETYPE/COST/ILLEGAL.

    This is the _CFREE_petskill + _PETSKILL2_TXT descendant interpretation,
    not proof of the mixed25 original binary's actual macro set. Preserve
    the legacy runtime loader unchanged; only this training service uses
    the independently supported column layout. Original C loader atoi()
    maps a trailing PETSKILL_* identifier to zero; other unverified
    trailing grammars stay held rather than being treated as legal.
    """
    entries={};counts=Counter()
    for raw_line in raw.splitlines():
        line=raw_line.strip()
        if not line or line.startswith(b"#"):continue
        f=[v.strip() for v in line.replace(b"\t",b" ").split(b",")]
        require(len(f)==12,"original extended skill row width")
        require(all(re.fullmatch(rb"-?[0-9]+",v) for v in f[6:11]),"original extended skill numeric layout")
        i,field,target,use_type,cost=map(int,f[6:11])
        require(i>=0 and i not in entries and use_type in (1,2,3),"original extended skill identity/use type")
        tail=f[11]
        if re.fullmatch(rb"[0-9]+",tail):
            illegal=int(tail);counts["numeric_tail"]+=1
        elif re.fullmatch(rb"PETSKILL_[A-Za-z0-9_]+",tail):
            illegal=0;counts["identifier_atoi_zero"]+=1
        else:
            illegal=-1;counts["unresolved_tail_held"]+=1
        callback=f[2].decode("ascii","strict")
        entries[i]=Recovered25PetSkillEntry(i,field,target,cost,illegal,callback,f[3])
    require(bool(entries),"original extended skill table empty")
    return Recovered25PetSkillRuntime(entries,"petskill.txt"),dict(counts)

def bind_skillshops(services,setup,data):
    shops=[r for r in services.values() if r["role"]=="PetSkillShop"]
    require(len(shops)==21 and all(r.get("skillshop_config") is not None for r in shops),"exact source skillshop scope")
    report=dict(shops=21,source_occurrences=sum(len(r["skillshop_config"][1]) for r in shops),
                distinct_source_ids=len({i for r in shops for i in r["skillshop_config"][1]}),
                source_table_present=False,qualified_shops=0,qualified_offers=0)
    require(report["source_occurrences"]==150 and report["distinct_source_ids"]==23,"original skillshop inventory extent")
    if data is None or not (Path(data)/"petskill.txt").is_file():return report
    setup=Path(setup);data=Path(data)
    for path,key in ((setup,"setup.cf"),(data/"petskill.txt","data/petskill.txt")):
        raw=path.read_bytes()
        require((len(raw),sha256(raw).hexdigest())==EXPECTED[key],"original skill table identity")
    skill_config(setup.read_bytes())
    runtime,tail_counts=learning_table((data/"petskill.txt").read_bytes())
    require(len(runtime.skills)==147,"original extended skill table extent")
    active,pairs=tables(data,setup,catalogue())
    require(tuple(active)==("./data/enemy.txt","./data/enemybase.txt"),"active pet source table choice")
    _,_,instances,bases=pairs[0]
    # Exact template capacity and appearance, plus original variant linkage.
    allowed={}
    for i,rs in instances.items():
        if len(rs)!=1:continue
        temp=rs[0]["TEMPNO"];ts=bases.get(temp,())
        if len(ts)!=1:continue
        t,_=ts[0]
        if t["PETFLG"]==1 and 1<=t["SLOT"]<=7:
            allowed[i]=(temp,t["IMGNUMBER"],t["SLOT"])
    require(bool(allowed),"original pet template/variant source scope")
    counts=Counter()
    for row in shops:
        rate,ids=row["skillshop_config"];offers={}
        for i in ids:
            entry=runtime.skills.get(i)
            if i<=0 or entry is None or entry.illegal!=0 or not entry.stable_common_callback:
                counts["held_skill"]+=1;continue
            price=int(entry.cost*rate)
            if not 1<=price<=100000000:counts["held_price"]+=1;continue
            offers[i]=(price,runtime.capture_skill_views((i,))[0]);counts["qualified"]+=1
        row["skillshop_offers"]=offers
        row["skillshop_pet_sources"]=allowed
        row["skillshop_existing_views"]=runtime
    report.update(source_table_present=True,source_layout="DESCENDANT_CFREE6_PETSKILL2_TXT",
                  original_binary_macro_verified=False,source_tail_counts=tail_counts,
                  qualified_shops=sum(bool(r["skillshop_offers"]) for r in shops),
                  qualified_offers=counts["qualified"],offer_dispositions=dict(counts),qualified_pet_variants=len(allowed))
    return report

def quote(session,row,pet_slot,skill_id):
    if session.world_profile!="recovered25" or row.get("role")!="PetSkillShop":return "unqualified",None
    if type(pet_slot) is not int or not 0<=pet_slot<5 or type(skill_id) is not int:return "unqualified",None
    entry=row.get("skillshop_offers",{}).get(skill_id)
    if entry is None:return "unqualified",None
    state=session.player_state
    pet=state.pets.get(PetSlot(pet_slot))
    if state.character is None or not isinstance(pet,PetActor) or pet.slot!=PetSlot(pet_slot):
        return "no_pet",None
    f=state.character.fields;gold=f.get("gold")
    if f.get("dead",False) or pet.state.get("dead",False) or pet.runtime_object_id is not None:
        return "unsupported_state",None
    if type(gold) is not int or gold<0:return "unknown_wallet",None
    src=row["skillshop_pet_sources"].get(pet.variant_id.value)
    if src is None or src!=(pet.template_id.value,pet.state.get("graphic_id"),pet.state.get("max_skill_slots")):
        return "unknown_pet_source",None
    if type(pet.state.get("hp")) is not int or pet.state["hp"]<=0:return "unsupported_state",None
    if not isinstance(pet.skills,tuple):return "unknown_skills",None
    runtime=row["skillshop_existing_views"]
    ids=tuple(s.template_id for s in pet.skills)
    try:expected=runtime.capture_skill_views(ids)
    except (ValueError,KeyError):return "unknown_skills",None
    if tuple(pet.skills)!=expected or len(set(ids))!=len(ids):return "unknown_skills",None
    if skill_id in ids:return "already_known",None
    if len(ids)>=src[2]:return "no_skill_slot",None
    price,_=entry
    if gold<price:return "not_enough_gold",price
    return "available",price

def learn(session,row,pet_slot,skill_id,*,confirmed,expected_price):
    reason,price=quote(session,row,pet_slot,skill_id)
    if reason!="available":return session,reason
    if not confirmed:return session,"cancelled"
    if type(expected_price) is not int or expected_price!=price:return session,"quote_changed"
    copy=decode_persistent_state(encode_persistent_state(session.player_state))
    slot=PetSlot(pet_slot);pet=copy.pets[slot]
    copy.pets[slot]=replace(pet,skills=pet.skills+(row["skillshop_offers"][skill_id][1],))
    copy.character=PlayerState({**copy.character.fields,"gold":copy.character.fields["gold"]-price})
    return replace(session,player_state=copy),"learned"
