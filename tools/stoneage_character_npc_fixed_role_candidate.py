"""25 additional fixed NPC reference candidates, not production admission.

Four exact role names have consistent descendant initialization evidence.
Keep the baseline profile immutable: this narrowly scoped candidate supplies
an initial-overable reference only after exact source and template checks.
VipShop has only one corroborating lineage and stays held.
"""
from collections import Counter
from hashlib import sha256
from types import SimpleNamespace
from pathlib import Path
from tools.stoneage_character_npc_fixed_occupancy import qualification,require
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_map_world_shop import SHOP
from tools.stoneage_singleplayer_domain import MapPosition

ROLES={"Duelranking":8,"Janken":9,"ManorSman":4,"Riderman":4}
# Reviewed three exact descendant revisions, not original binary identity.
TYPES={"Duelranking":"CHAR_TYPEDUELRANKING","Janken":"CHAR_TYPEJANKEN",
       "ManorSman":"CHAR_TYPEMANORSCHEDULEMAN","Riderman":"CHAR_TYPEWINDOWMAN"}
TEMPLATES={"Duelranking":("chatroom/duelranking.template",0),
           "Janken":("genout/npcgen.template",15),
           "ManorSman":("family/scheduleman.template",1),
           "Riderman":("family/familyman.template",2)}
CALLBACKS={b"initfunc",b"loopfunc",b"talkedfunc",b"specialtalkedfunc",b"windowtalkedfunc",
           b"watchfunc",b"prewalkfunc",b"postwalkfunc",b"dyingfunc",b"deadfunc"}

def role_rule(role):
    require(role in ROLES,"unqualified additional role")
    return SimpleNamespace(initial_overable=True)

def exact_candidates(npc,pack):
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json","858984adefb2f066a4adb958f1c6dfd89cb89df5")
    require(proof["run_id"]==51282385859 and proof["job_id"]==158412972584,"exact fixed gap receipt")
    result=proof["result"]
    require(result["role_not_closed_counts"]=={**ROLES,"VipShop":7} and result["gap_rows"]==47,
            "additional source role partition")
    npc=Path(npc).resolve()
    index=read(next(iter(PINS)));source=indexed(index["create_rows"])
    files={r[0]:r for r in index["source_files"]};templates={(r[0],r[1]):r for r in index["template_rows"]}
    visual={tuple(r["key"]):r for r in pack.rows}
    binding={tuple(r[:2]):r[-1] for r in pack.live_gate.source_rows}
    cache={}
    def blocks(ref):
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),sha256(raw).hexdigest())==(pin[1],pin[2]),"exact original NPC file")
            cache[ref]=(raw,list(iter_blocks(p)))
        return cache[ref]
    rows=[]
    for item in result["rows"]:
        role=item["role"]
        if item["reason"]!="ROLE_NOT_CLOSED" or role not in ROLES:continue
        key=tuple(item["key"]);v=visual[key];s=source[key]
        require(binding[key]=="no_existing_key_unresolved_role" and key not in pack.live_gate.seeds
                and key not in pack.live_gate.additions,"candidate must not duplicate live identity")
        require(v["role"]==role and (v["floor"],v["x"],v["y"])==(item["floor"],*item["point"])
                and v["graphic"]==item["graphic"] and v["direction"]==item["direction"]
                and s[4]==item["block_sha256"],"exact source visual identity")
        raw,entries=blocks(key[0])
        require(sha256(raw[s[2]:s[3]]).hexdigest()==s[4],"source create block")
        block=entries[key[1]];fields=dict(block)
        refs=[value for field,value in block if field==b"enemy"]
        tkey=TEMPLATES[role];t=templates[tkey]
        require(s[13]==[list(tkey)] and len(refs)==1
                and refs[0].partition(b"|")[0].strip().lower()==t[3].encode("ascii").lower(),
                "original template assignment")
        _,tb=blocks(tkey[0]);tf=dict(tb[tkey[1]])
        require(tf.get(b"functionset")==role.encode("ascii")
                and not CALLBACKS.intersection(tf) and not CALLBACKS.intersection(fields),
                "template and create direct callback overrides remain absent")
        rows.append(v)
    require(Counter(r["role"] for r in rows)==ROLES,"exact four role candidate scope")
    return rows

def smoke(facade,pack,stack,npc,canvas):
    rows=exact_candidates(npc,pack);gate=pack.live_gate
    registry=facade.coordinator.occupancy_registry
    before=dict(registry.objects);old_additions=dict(gate.additions)
    require(len(before)==4228 and len(old_additions)==374,"pristine fixed baseline")
    require(all(r not in stack.npc_initial_occupancy.overability_profile.rules for r in ROLES),
            "baseline profile already changed")
    profile=SimpleNamespace(rule_for_functionset=role_rule)
    existing=tuple(facade.initial_reference_objects)
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    accepted={};report=[]
    for row in rows:
        key=tuple(row["key"])
        status,obj=qualification(row,facade.coordinator.topology,registry,stack.collision_router,reserved,profile)
        report.append(dict(key=list(key),role=row["role"],floor=row["floor"],point=[row["x"],row["y"]],status=status))
        if obj is not None:
            require(obj.object_id not in before and obj.overable,"additional reference identity")
            reserved.add(obj.position);accepted[key]=obj
    require(len({o.object_id for o in accepted.values()})==len(accepted),"unique additional identities")
    require(registry.objects==before,"qualification mutated registry")
    checked=drawn=denied=0
    try:
        facade.initial_reference_objects=existing+tuple(accepted.values())
        gate.additions={**old_additions,**accepted}
        for i in range(1,5):
            session=facade.new_game(i)
            require(session.player_position==stack.create_fresh_start(i).position,"birth changed")
            live=dict(facade.coordinator.occupancy_registry.objects)
            require(len(live)==len(before)+len(accepted) and all(live.get(k)==v for k,v in before.items()),
                    "existing registry changed")
            require(all(pack.source_present(k) for k in accepted),"candidate live identity")
            facade.save_game("role-gap",session)
            require(facade.continue_game("role-gap")==session and facade.coordinator.occupancy_registry.objects==live,
                    "isolated role candidate save readback")
            checked+=1
        for row in rows:
            key=tuple(row["key"]);p=MapPosition(row["floor"],row["x"],row["y"])
            canvas.delete("all");keys=pack.draw(canvas,p,(p.x,p.y,p.x,p.y),(960,640))
            if key not in accepted:
                require(key not in keys,"held candidate drawn");continue
            require(keys==[key] and len(canvas.find_withtag("npc_original_visual_reference"))==1,
                    "exact additional original Tk visual")
            drawn+=1
            obj=accepted[key];reg=facade.coordinator.occupancy_registry;reg.remove(obj.object_id)
            try:require(not pack.source_present(key),"deleted additional reference not rejected")
            finally:reg.upsert(obj)
            denied+=1
        require(drawn==denied==len(accepted) and checked==4,"candidate fixture extent")
    finally:
        facade.initial_reference_objects=existing;gate.additions=old_additions
        facade.new_game(1)
        require(facade.coordinator.occupancy_registry.objects==before,"restore baseline after isolated probe")
    return dict(schema="stoneage.character-npc.fixed-role-candidate.r1",requested=len(rows),
                candidate_visuals=drawn,held=len(rows)-drawn,vipshop_held=7,temporary_birth_save_round_trips=checked,
                removed_source_rejections=denied,rows=report,production_admissions=0,
                source_role_evidence="THREE_PINNED_DESCENDANTS_NOT_NATIVE_BINARY",
                native_callbacks_enabled=False,quest_unlocked=False,raw_assets_published=False)

def prepare_unified_roles(facade,pack,npc):
    """Prepare 25 accepted additive entities and read-only service records.

    No current registry or facade mutation until the caller has validated
    all other function loaders and the complete combined partition.
    """
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
    from tools.stoneage_character_npc_service_reference import parameter_summary
    from tools.stoneage_recovered25_enemybase_runtime import consensus_enemybase_name
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-FIXED-ROLE-CANDIDATE-CI-20261223.json","a5488108993c13a2ab3a804248b2d490e603230e")
    accepted=proof["result"]
    require(proof["run_id"]==51283952690 and proof["job_id"]==158418167506
            and accepted["candidate_visuals"]==25 and accepted["held"]==0
            and accepted["temporary_birth_save_round_trips"]==4
            and accepted["removed_source_rejections"]==25
            and accepted["production_admissions"]==0 and not accepted["quest_unlocked"],
            "accepted additional-role fixture")
    rows=exact_candidates(npc,pack)
    stack=facade.coordinator.stack;registry=RuntimeDynamicOccupancyRegistry()
    stack.npc_initial_occupancy.populate_registry(registry)
    existing=tuple(facade.initial_reference_objects)
    for obj in existing:
        require(obj.object_id not in registry.objects,"duplicate initial reference object")
        registry.upsert(obj)
    require(len(registry.objects)==4228,"exact existing occupancy baseline")
    reserved={SHOP,*(stack.create_fresh_start(i).position for i in range(1,5)),*(o.position for o in existing)}
    profile=SimpleNamespace(rule_for_functionset=role_rule)
    index=read(next(iter(PINS)));files={r[0]:r for r in index["source_files"]}
    source=indexed(index["create_rows"]);npc=Path(npc).resolve()
    additions={};services={};report=[];cache={}
    for row in rows:
        key=tuple(row["key"])
        status,obj=qualification(row,facade.coordinator.topology,registry,stack.collision_router,reserved,profile)
        report.append(dict(key=list(key),role=row["role"],floor=row["floor"],point=[row["x"],row["y"]],status=status))
        require(obj is not None and obj.overable and obj.object_id not in registry.objects,"accepted role source occupancy")
        reserved.add(obj.position);registry.upsert(obj);additions[key]=obj
        ref,ordinal=key
        if ref not in cache:cache[ref]=list(iter_blocks(owner_path(npc,ref)))
        entries=cache[ref][ordinal];fields=dict(entries)
        refs=[val for k,val in entries if k==b"enemy"]
        require(len(refs)==1,"exact service argument")
        payload=refs[0].partition(b"|")[2]
        data=payload;argument_status="INLINE_OR_COMPLEX" if payload else "NO_ARGUMENT"
        if payload.startswith(b"file:") and b"|" not in payload:
            try:arg=payload[5:].decode("ascii")
            except UnicodeDecodeError:arg=None
            if arg is None:argument_status="NON_ASCII_FILE";data=b""
            elif arg not in files:
                require(not owner_path(npc,arg).exists(),"unindexed argument exists")
                argument_status="MISSING_FILE";data=b""
            else:
                p=owner_path(npc,arg);data=p.read_bytes();pin=files[arg]
                require((len(data),sha256(data).hexdigest())==(pin[1],pin[2])
                        and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",pin[2]] in source[key][15],
                        "exact original additional service parameter")
                argument_status="EXACT_FILE"
        parsed,opaque,parse_status=parameter_summary(data)
        raw_name=fields.get(b"name",b"");name=consensus_enemybase_name(raw_name)
        name_status="EMPTY" if not raw_name.strip() else "ENCODING_HELD" if name is None else "CONSENSUS"
        services[key]=dict(row,name=name,name_status=name_status,argument_status=argument_status,
                           fields=parsed,opaque_tokens=opaque,parse_status=parse_status,model=None)
    require(report==accepted["rows"] and len(additions)==len(services)==25
            and len(registry.objects)==4253,"additional role reference replay differs")
    return additions,services,dict(added_live_visuals=25,added_readonly_services=25,
                                   source_role_counts=ROLES,vipshop_held=7,quest_unlocked=False,
                                   original_native_callbacks_enabled=False)
