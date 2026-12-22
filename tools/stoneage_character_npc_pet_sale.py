"""Bounded normal pet sale using original shop and template identities.

The price model is a fixed descendant interpretation, not authenticated
mixed25 native execution. Missing historical runtime fields stay held.
No capture, pet creation, boarding, battle or quest callback is enabled.
"""
from dataclasses import replace
from collections import Counter
from tools.stoneage_character_npc_enemy_reference import tables,catalogue
from tools.stoneage_map_world_shop import wallet_cap
from tools.stoneage_singleplayer_domain import PetActor,PetSlot,PlayerState
from tools.stoneage_singleplayer_persistence import encode_persistent_state,decode_persistent_state

# Derived only: WORLD29 blob 9e55b9f5a5fa848ced467c5127b7ce550fd23f64.
# All 16 exact original source pairs have empty or absent special_pet.
PINS = [["d835a82ccddd7545e18da6333a7878ca8a6209d21de0844c2e8a484e3ba09f19","b6147b9cf873c1a1af4643d0ac06b4ac557d54d97bea40d0b85b06340dfe2acc",130,16038,1000,True,200],["eac3ba16a251748c7e27cd8c42cbd5f0020516e6adf4278d029ede4b2c812536","f4759c08d7391033b8fcee4d2580832c77e8210d637009b608be460b51285cbe",1003,16038,1000,True,200],["5cd18b23e98c61c1fd3107f51cbdf230ac44f15403cd4a1834b5ecfad49243c9","101f7d3affde660b494492023a5c017ce92c1872b13705c08764d816bd6fb5b0",1103,16046,1000,False,None],["d8e48d46fbb56a850c365eeb56eac82abb343203d7b03b58c02e666f0bf222e8","db60d5e31f2478d8f59a9144c49b61c17448a0a978a63be98d81b6398c469463",1203,16035,700,False,None],["478b8668a020ba8b0a76e50e4893b6e33d5e6712a0f6bf4658e02a9929498d57","8beaa8a89b834d90be34e9213abf40d5bdb9ff832a6b6c5bb674db738577f022",1303,16048,1000,False,None],["9cc29403f761960c0c84d5fcfa2181ae87dabef4bb87279a33814c480657881c","26209a7b2b30c8cc9a8da3dd06bd3bc6bcd4b7284ffa689898b69035c59f50ca",1403,16016,1000,False,None],["82fe064bf19f3284efe23d49d9209a51c8a235550f187a700361d18014ccc685","51c9bc03950cdd84a8a2661586010f737460212ce3a17992089401bb65046f36",2003,16036,1000,True,200],["0eda1f01859b9027f1cbc10d27e0b5894846b950dbf011d9f5642cc38b21ca7d","c499b5fd06ba53537552614e6ea59222b0450d9e2301bc844afc4890bdcdf16f",3003,16027,1000,True,200],["3dc25437b3089ee9bad74ab76bdd6fa87d7303c5e9f97bd53a72191f9ba8cb5b","3c3f45e2d95e6c4e0c302f39269beb7a9aebffdd19b99d4a550dc80d0ce4f35c",3103,16035,1000,False,None],["c22681df1b1c22c49cf6ce884151edf8cfd3ff6e64a1ed2baeae38f23b6fd13e","2f028a964aee5838349fafed6862a2bc0aa54d44ec78fca6228afcd97243de72",3203,16033,1000,False,None],["965fcc2113f65c7fa7387ce00591f65701b81f29ba40b47021ebc1a20130ca91","009623f1960ae3addbc5991dd435f49f8b11e3af10a1ff09f6a2e5c7b9c3b830",3303,16218,1000,False,None],["d1ed73336a8181c5b162ff9051bd81cd47984937c434c8f76121048b18b67775","d78288914ddca095c83875b3e03ec9cfbf4d736b82a28ff9a6aa6e0a2f14c651",3403,16033,1000,False,None],["faa0fddcd97819393bcaec3eba1c4173d5ef36cdde3758b79d23cffb094be1bd","82cfd710b0b84066c66c141a90e46c899119ae0e1b15814b3a85f1d33601c85f",4003,16038,1000,True,200],["61d250625860b93196a59c6f82f0913c48edb71da6cab9dc38e8e541fee05c77","75022fef15acf280d49e03c6c96144f40a5ccc0b24506ab1aafc20dfb4e75c5d",5003,16027,600,False,None],["d78cf1f67b078bc76dbc5da0720e9f5aa88672314923e9efc6ed969c280f69ec","62a7f817f0a6fd254db4b0c5b9d8a883d7a9b4459a3367940ed5541cc9e8116b",5103,16019,600,False,None],["ddb57dfa755e8eef2c68ae422205946dc3aa47dd013ff00c0b226967036c60ca","e811594a2ed9215d3e68ec5f246ef573ddbfd3cff13c98eac23884fb24653908",32021,16139,1000,True,2000]]
PIN_BY_PAIR={(p[0],p[1]):p[2:] for p in PINS}

def require(ok,why):
    if not ok:raise ValueError(why)

def source_config(block_hash,arg_hash,floor,graphic):
    row=PIN_BY_PAIR.get((block_hash,arg_hash))
    if row is None or tuple(row[:2])!=(floor,graphic):return None
    return dict(normal_rate_milli=row[2],pool_flag=row[3],pool_cost_literal=row[4])

def bind_petshops(services,setup,data):
    rows=[r for r in services.values() if r["role"]=="PetShop"]
    require(len(rows)==15,"exact live pet shop scope")
    configs=[r for r in rows if r.get("petshop_config") is not None]
    out=dict(source_rows=len(rows),source_config_matches=len(configs),
             source_pool_flag_rows=sum(r["petshop_config"]["pool_flag"] for r in configs),
             qualified_sale_shops=0,qualified_pet_variants=0,
             native_price_deployment_verified=False,boarding_enabled=False)
    if data is None:return out
    active,pairs=tables(data,setup,catalogue())
    require(tuple(active)==("./data/enemy.txt","./data/enemybase.txt"),"active pet sale table")
    _,_,instances,bases=pairs[0]
    allowed={}
    for i,rs in instances.items():
        if len(rs)!=1:continue
        temp=rs[0]["TEMPNO"];ts=bases.get(temp,())
        if len(ts)!=1:continue
        t,_=ts[0]
        if t["PETFLG"]==1 and t["RARE"] in (0,1,2) and 1<=t["SLOT"]<=7:
            allowed[i]=(temp,t["IMGNUMBER"],t["SLOT"],t["RARE"])
    require(bool(allowed),"original pet sale variant scope")
    for r in configs:
        r["pet_sale_sources"]=allowed
        if r["petshop_config"]["pool_flag"]:
            r["pet_boarding_sources"]={i:v[:3] for i,v in allowed.items()}
    out.update(qualified_sale_shops=len(configs),qualified_pet_variants=len(allowed),
               boarding_reference_shops=sum(bool(r.get("pet_boarding_sources")) for r in configs))
    return out

def price(level,capture_level,rarity,rate_milli,fixed_charm,fixed_loyalty):
    if any(type(x) is not int for x in (level,capture_level,rarity,rate_milli,fixed_charm,fixed_loyalty)):
        return None
    if not (1<=capture_level<=level<=255 and rarity in (0,1,2) and rate_milli in (600,700,1000)
            and 0<=fixed_charm<=100 and 0<=fixed_loyalty<=100):return None
    base=((level*level-capture_level*capture_level)*10+level*10)*{0:1,1:5,2:8}[rarity]
    rated=int(base*(rate_milli/1000.0))
    return int(rated*((max(20,fixed_charm+fixed_loyalty)//2)/100.0))

def quote(session,row,slot):
    if session.world_profile!="recovered25" or row.get("role")!="PetShop" or not row.get("pet_sale_sources"):
        return "unqualified",None
    if type(slot) is not int or not 0<=slot<5:return "unqualified",None
    state=session.player_state
    pet=state.pets.get(PetSlot(slot))
    if state.character is None or not isinstance(pet,PetActor) or pet.slot!=PetSlot(slot):return "no_pet",None
    if any(not isinstance(k,PetSlot) or not isinstance(v,PetActor) or k!=v.slot or not 0<=k.value<5 for k,v in state.pets.items()):
        return "unknown_roster",None
    if state.default_pet_slot is not None and state.default_pet_slot not in state.pets:return "unknown_roster",None
    f=state.character.fields;p=pet.state
    # Explicit historical state only. Do not equate the UI ai field with
    # CHAR_WORKFIXAI, or current level with capture level.
    if f.get("battle_mode")!=0 or f.get("dead",False) or pet.runtime_object_id is not None:
        return "unsupported_state",None
    ride=f.get("ride_pet_slot")
    if type(ride) is not int or not -1<=ride<5:return "unknown_ride_state",None
    if ride==slot or p.get("family_guardian") is not False:return "protected_pet",None
    if p.get("transmigrations")!=0 or type(p.get("hp")) is not int or p["hp"]<=0 or p.get("dead",False):
        return "unsupported_pet_state",None
    src=row["pet_sale_sources"].get(pet.variant_id.value)
    if src is None or src[:3]!=(pet.template_id.value,p.get("graphic_id"),p.get("max_skill_slots")):
        return "unknown_pet_source",None
    amount=price(p.get("level"),p.get("capture_level"),src[3],row["petshop_config"]["normal_rate_milli"],
                 f.get("fixed_charm"),p.get("fixed_loyalty"))
    if amount is None or amount<=0:return "unknown_price_inputs",None
    gold=f.get("gold");cap=wallet_cap(session)
    if type(gold) is not int or gold<0 or cap is None:return "unknown_wallet",None
    if gold+amount>cap:return "gold_cap",amount
    return "available",amount

def sell(session,row,slot,*,confirmed,expected_price):
    reason,amount=quote(session,row,slot)
    if reason!="available":return session,reason
    if not confirmed:return session,"cancelled"
    if type(expected_price) is not int or expected_price!=amount:return session,"quote_changed"
    copy=decode_persistent_state(encode_persistent_state(session.player_state))
    key=PetSlot(slot);del copy.pets[key]
    if copy.default_pet_slot==key:copy.default_pet_slot=None
    copy.character=PlayerState({**copy.character.fields,"gold":copy.character.fields["gold"]+amount})
    return replace(session,player_state=copy),"sold"
