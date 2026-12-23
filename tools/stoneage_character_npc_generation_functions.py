"""Read-only function references for verified generation visual sources.

Use original archive keys and original parameter identities, not inferred
behavior. Reuse the existing role-specific parsers in an independent scope.
No exchange mutations, battle, reward, native warp or quest activation.
"""
from collections import Counter
from tools.stoneage_character_npc_world_census import ROOT,read,PINS,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_generation_interactions import audit as audit_prior
from tools.stoneage_character_npc_generation_new_interactions import audit as audit_new
from tools.stoneage_character_npc_exchange_reference import load_exchanges
from tools.stoneage_character_npc_enemy_reference import load_enemies
from tools.stoneage_character_npc_warp_reference import load_warps

def expected_counts(expanded,full):
    return dict(exchanges=38 if expanded else 22,warps=5 if expanded else 1,
                enemies=(27 if expanded else 20) if full else 0)

def functions_for(rows,source,visuals,role):
    out=[]
    for row in rows:
        if row["role"]!=role:continue
        key=tuple(row["key"]);s=source[key];v=visuals[key]
        arg=row["argument_ref"];sha=row["argument_sha256"]
        require(s[4]==row["block_sha256"] and s[5]==row["floor"]==v["floor"] and
                s[6]==v["graphic"] and v["role"]==role and len(s[13])==1 and
                s[15]==[[arg,"EXACT_SAME_NPC_SUBTREE_PATH",sha]],"exact additional function source")
        tref,ti=s[13][0]
        out.append([*key,row["floor"],role,"GENERATION_REFERENCE","EXACT_FILE",arg,sha,tref,ti])
    require(len({tuple(r[:2]) for r in out})==len(out),"unique additional function keys")
    return out

def prepare(facade,npc,setup,itemset,activity,enemy_data,visual_rows):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-INTERACTIONS-CI-20261223.json","1cda642e8413ed5d3b0b7a635514aa1827e26ab9")
    prior=audit_prior(npc)
    require(prior==proof["result"] and prior["source_rows"]==54,"exact prior interaction receipt")
    visuals={tuple(r["key"]):r for r in visual_rows};expanded=len(visuals)==117
    require(len(visuals)==len(visual_rows) and len(visuals) in (54,117),"exact visual scope")
    rows=list(prior["rows"])
    if expanded:
        proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json","c8128e0e80fc9fd571d8c73fa942d82c90c710bb")
        new=audit_new(npc)
        require(new==proof["result"] and new["source_rows"]==63,"exact expanded interaction receipt")
        rows+=new["rows"]
    require({tuple(r["key"]) for r in rows}==set(visuals),"complete verified source set")
    source=indexed(read(next(iter(PINS)))["create_rows"])
    expected=expected_counts(expanded,enemy_data is not None)
    calls={};receipts={}
    for group,role in (("exchanges","ExChangeMan"),("warps","WarpMan"),("enemies","NPCEnemy")):
        functions=functions_for(rows,source,visuals,role)
        if group=="enemies" and enemy_data is None:
            calls[group]={}
            continue
        require(len(functions)==expected[group],"exact function group scope")
        args=dict(admitted_keys=set(visuals),extra_functions=functions)
        if group=="exchanges":
            calls[group],receipts[group]=load_exchanges(npc,setup,itemset,activity,visual_rows,**args)
        elif group=="warps":
            calls[group],receipts[group]=load_warps(npc,activity,visual_rows,topology=facade.coordinator.topology,**args)
            require(all(not any(k in row for k in ("paid_return_site","level_route","multiplier_route","wallet117_reference")) for row in calls[group].values()),"new warp is read-only")
        else:
            calls[group],receipts[group]=load_enemies(npc,setup,enemy_data,activity,visual_rows,**args)
        require(len(calls[group])==expected[group],"exact additional function references")
    require(len(set().union(*(set(v) for v in calls.values())))==sum(expected.values()),"disjoint additional functions")
    return calls,dict(added_readonly_functions=sum(expected.values()),group_counts=expected,
                      expanded_private_pack=expanded,receipts=receipts,
                      exchange_mutation=False,combat_enabled=False,warp_execution=False,quest_unlocked=False)
