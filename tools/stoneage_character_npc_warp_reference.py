"""Original WarpMan source references on the actual canonical map topology.

Coordinates and original condition families are reference evidence only.
No new edge, native callback, fee debit, event state or automatic warp.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import read,PINS,indexed
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_shop_reference import ACTIVITY_BYTES,ACTIVITY_SHA
from tools.stoneage_character_npc_text_reference import owner_path,reference_tag
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_map_world_regional_transport_frontier import WARP,pinned_json
from tools.stoneage_singleplayer_domain import MapPosition

def require(ok,why):
    if not ok:raise ValueError(why)

def digest(raw):return sha256(raw).hexdigest()

def target_status(topology,target):
    require(len(target)==3 and all(type(v) is int for v in target),"original integer coordinate triple")
    f,x,y=target
    if (f,x,y)==(0,0,0):return "ZERO_SENTINEL_HELD"
    if f==147:return "AMBIGUOUS_FLOOR_147_HELD"
    if f not in topology.maps:return "OUTSIDE_CANONICAL_MAPS"
    if min(x,y)<0 or not topology.is_valid_position(MapPosition(f,x,y)):
        return "OUTSIDE_MAP_BOUNDS"
    return "COORDINATE_IN_BOUNDS_ONLY"

def corrected_create_key(row):
    """Only the independently proven 1020 ordinal discrepancy is corrected."""
    key=(row["source_create_path"],row["source_create_brace_ordinal"])
    if key==("genout/shop_m.create",16):
        require(row["original_source_script_path"]=="genout/wpm_1020_18_12"
                and row["original_source_script_sha256"]=="3dcfe2a47b183b1a57187864950fff5580ed214607bc737fe957315782f37dc2"
                and row["source_create_sha256"]=="d540e9a1354a0f82839cd30ab315a6dee4a3b0299744a0f63ae5ee461c5b587b"
                and row["floor_id"]==1020 and row["graphic_alias_numeric"]==16065,
                "unexpected historical shop ordinal identity")
        return ("genout/shop_m.create",15)
    return key

def load_warps(npc,activity,visual_rows,*,admitted_keys,topology,extra_functions=None):
    npc=Path(npc).resolve()
    require(len(topology.maps)==1067 and 147 not in topology.maps,"canonical map topology required")
    a=exact(Path(activity).read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    c=pinned_json(WARP)
    require(len(c["source_create_references"])==202 and len(c["source_original_parameter_files"])==188
            and len(c["source_control_segments"])==313,"historical source extent")
    creates={}
    for row in c["source_create_references"]:
        key=corrected_create_key(row)
        require(key not in creates,"duplicate historical create identity")
        creates[key]=row
    scripts={s["original_path"]:s for s in c["source_original_parameter_files"]}
    require(len(scripts)==188,"historical script extent")
    sections=defaultdict(list)
    for s in c["source_control_segments"]:sections[s["script_path"]].append(s)
    index=read(next(iter(PINS)));source=indexed(index["create_rows"])
    files={x[0]:x for x in index["source_files"]}
    visuals={tuple(x["key"]):x for x in visual_rows}
    functions=[x for x in a["function_rows"] if x[3]=="WarpMan"]
    if extra_functions is not None:
        require(len(extra_functions) in (1,5) and all(len(x)==10 and x[3]=="WarpMan" for x in extra_functions)
                and len({tuple(x[:2]) for x in extra_functions})==len(extra_functions)
                and not {tuple(x[:2]) for x in extra_functions}&{tuple(x[:2]) for x in functions},"disjoint exact additive function scope")
        functions=list(extra_functions)
    require(len(functions)==(179 if extra_functions is None else len(extra_functions)) and {tuple(x[:2]) for x in functions}<=set(admitted_keys),"warp source admission extent")
    out={};cache={};script_cache={};counts=Counter();markers=Counter();targets=Counter();seen_scripts=set();target_floors=set()
    for ref,ordinal,floor,role,area,status,arg,argsha,tref,ti in functions:
        key=(ref,ordinal);row=visuals[key];src=source[key]
        require(status=="EXACT_FILE" and row["role"]==role and row["floor"]==floor and src[5]==floor
                and src[6]==row["graphic"],"original visual source identity")
        require(topology.is_valid_position(MapPosition(floor,row["x"],row["y"])),"admitted source coordinate")
        if ref not in cache:
            p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
            require((len(raw),digest(raw))==(pin[1],pin[2]),"original create file identity")
            cache[ref]=(raw,list(iter_blocks(p)))
        raw,entries=cache[ref]
        require(digest(raw[src[2]:src[3]])==src[4],"original create block identity")
        fields=dict(entries[ordinal]);refs=[v for k,v in entries[ordinal] if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii"),"original argument assignment")
        require([arg,"EXACT_SAME_NPC_SUBTREE_PATH",argsha] in src[15],"original argument crosswalk")
        name=fields[b"name"].decode("cp950","strict").strip()
        if not name:counts["empty_original_names"]+=1
        if arg not in script_cache:
            script=owner_path(npc,arg).read_bytes();pin=files[arg]
            require((len(script),digest(script))==(pin[1],pin[2]) and pin[2]==argsha,"original argument identity")
            script.decode("cp950","strict")
            script_cache[arg]=(len(script),argsha)
        n,sh=script_cache[arg]
        require(sh==argsha,"shared argument identity")
        archived=creates.get(key)
        if archived is None:
            counts["unindexed_create"]+=1
            out[key]=dict(row,name=name,sections=[],indexed=False)
            continue
        require(archived["source_create_sha256"]==files[ref][2] and archived["original_source_script_path"]==arg
                and archived["original_source_script_sha256"]==argsha and archived["floor_id"]==floor
                and archived["graphic_alias_numeric"]==row["graphic"],"historical exact source correspondence")
        if key!= (archived["source_create_path"],archived["source_create_brace_ordinal"]):
            require(src[4]=="1f089373ac9d11099e61c22ab38c2e31eaa5ff2556064d07cd98dbf3d2869479"
                    and src[11]=="npcgen_warpman","corrected live original source block")
            counts["corrected_historical_ordinals"]+=1
        meta=scripts[arg]
        require(meta["source_sha256"]==argsha and meta["original_size_bytes"]==n,"historical argument file identity")
        seen_scripts.add(arg)
        branch_rows=[]
        ordered=sorted(sections[arg],key=lambda s:s["source_segment_ordinal"])
        require(len(ordered)==meta["segment_count"] and [s["source_segment_ordinal"] for s in ordered]==list(range(len(ordered))),
                "original control segment order")
        for s in ordered:
            require(s["original_file_sha256"]==argsha,"original segment file identity")
            source_marker=s["source_header_marker"];markers[source_marker]+=1
            counts["indexed_segments"]+=1
            if s["source_condition_keywords"]:counts["condition_segments"]+=1
            if "MONEY" in s["source_key_occurrences"]:counts["money_segments"]+=1
            candidate=[]
            for t in s["source_warp_coordinate_triples"]:
                disposition=target_status(topology,t);targets[disposition]+=1
                if disposition=="COORDINATE_IN_BOUNDS_ONLY":target_floors.add(t[0])
                candidate.append((tuple(t),disposition))
            branch_rows.append(dict(number=s["source_segment_ordinal"]+1,marker=source_marker,
                               conditions=tuple(sorted(s["source_condition_keywords"])),
                               fields=tuple(sorted(s["source_key_occurrences"])),
                               targets=candidate,source_has_money="MONEY" in s["source_key_occurrences"],
                               unknown_fields=tuple(s["source_unparsed_numeric_fields"])))
        out[key]=dict(row,name=name,sections=branch_rows,indexed=True)
    require(len(out)==len(functions) and counts["corrected_historical_ordinals"]==(1 if extra_functions is None else 0),
            "complete original warp reference coverage and corrected ordinal")
    if extra_functions is not None:
        require(all(x["indexed"] for x in out.values()),"all additional warp sources indexed")
    return out,dict(schema="stoneage.character-npc.warp-reference.r1",source_rows=len(out),
                    source_floors=len({x["floor"] for x in out.values()}),
                    indexed_create_rows=sum(x["indexed"] for x in out.values()),
                    distinct_indexed_scripts=len(seen_scripts),source_counts=dict(counts),
                    segment_markers=dict(markers),target_status_counts=dict(targets),
                    in_bounds_target_floors=len(target_floors),topology_floors=len(topology.maps),
                    new_edges_admitted=0,native_condition_execution=False,fee_debit_enabled=False,
                    actual_warp_executed=False,user_save_modified=False,quest_unlocked=False,raw_assets_published=False)

def bind_paid_returns(warps,npc):
    """Bind only original floor40 paid-return entities already admitted.
    
    The existing reference verifies the exact CREATE, argument files and
    prior map ingress/return evidence. No new edge or free warp is added.
    """
    from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference,RETURN_SITES,DESTINATIONS,FEE
    verified=PaidReturnReference.from_original(npc)
    bound=0
    for ordinal,(xy,target) in enumerate(zip(RETURN_SITES,DESTINATIONS)):
        key=("genout/40npc.create",ordinal)
        row=warps.get(key)
        if row is None:continue
        require(row["indexed"] and row["floor"]==40 and (row["x"],row["y"])==xy
                and xy in verified.qualified,"paid return exact source placement")
        sections=row["sections"]
        require(len(sections)==1 and sections[0]["source_has_money"] and
                not sections[0]["conditions"] and
                sections[0]["targets"]==[(target,"COORDINATE_IN_BOUNDS_ONLY")],
                "paid return original branch correspondence")
        row["paid_return_site"]=xy
        row["paid_return_target"]=target
        row["paid_return_fee"]=FEE
        bound+=1
    return dict(original_paid_return_routes=len(verified.qualified),bound_live_npc_routes=bound,
                new_topology_edges=0,original_native_execution_verified=False)

# Two previously audited pure-LV candidates. Pin source identities without
# requiring the historical research index in the frozen Windows package.
LEVEL_ROUTES=(
    (("genout/11100npc.create",6),100,(443,127),(11101,33,29),
     "bf0b094b588a60be6f87fc79536fc795f5f589e5dd50beb85a35ee5426ad2f85",
     "genout/wpm_100_443_127","36f1e52fada28a08b84df5fe4d50fab58179495a425754042b9d9bfa2ae96d62"),
    (("genout/20600npc.create",3),20604,(11,53),(20605,4,71),
     "245ab7ab71d299710b7828edfe6ee10219e6350f598b9cf9d579426e495e20b7",
     "genout/wpm_20604_11_53","f2d88a4178515a26aa4d270cbd28f3f67554811d4043a2fde899aa318c3ec99b"),
)

# Two more exact pure-LV records in the frozen historical census. They
# were not part of the old ingress-only proof. Qualify separately against
# actual admitted entities, original scripts and canonical topology.
ADDITIONAL_LEVEL_ROUTES=(
    (("genout/20600npc.create",4),20605,(51,4),(20606,64,3),
     "245ab7ab71d299710b7828edfe6ee10219e6350f598b9cf9d579426e495e20b7",
     "genout/wpm_20605_51_4","866519632592048da9f21c5497795f8783bff5eaaee4259520a94f41f12e07c5"),
    (("genout/20600npc.create",5),20606,(9,23),(20607,7,5),
     "245ab7ab71d299710b7828edfe6ee10219e6350f598b9cf9d579426e495e20b7",
     "genout/wpm_20606_9_23","6936519676f71b1478d4208241cd20b3437d61af7ac1c0d7ad4780e60b2e51de"),
)

def bind_10202_negative_level(warps,npc,topology,maxlevel):
    """One exact gate with retained original selector/response evidence.

    The reference transaction retains the stricter unchanged-session check.
    The original callback's condition recheck did not prove a denial before
    coordinate handoff; this is not a claim of native callback equivalence.
    """
    from tools.stoneage_map_world_10202_predicate import accepted_cases,accepted_replies,accepted_changes
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    from tools.stoneage_map_world_priority_warpman import key_fields
    from tools.stoneage_transport_usage_probe import merge_file
    key=("genout/event04n.create",0);arg="genout/wpm_10202_31_13"
    target=(10204,2,6);site=[10202,31,13]
    gate,=(g for g in pinned(ROOT/"STONEAGE-MAP-WORLD-10202-ACCESS-SOURCE-CI-20261221.json",
                            "7ef94a96b83d3f6ab0643e570f3ca5ad652c7ad9")["result"]["gates"] if g["point"]==site)
    require((gate["create"],gate["ordinal"])==key and gate["destination"]==list(target)
            and gate["predicate"]=="LV>29" and gate["money_raw"]==-1
            and gate["script_sha256"]=="b940ac0290b837f1cfc4e3616ded0c9cd8b329b61f24935adee4abb8fb98c3fe",
            "10202 original source receipt")
    original=owner_path(npc,arg)
    require(digest(original.read_bytes())==gate["script_sha256"],"10202 original argument")
    fields=key_fields(merge_file(original))
    require(fields.get(b"free")==[b"LV>29"] and fields.get(b"money")==[b"-1"]
            and fields.get(b"warp")==[b"10204,2,6"] and len(fields.get(b"freemsg",[]))==1,
            "10202 exact free branch fields")
    source=indexed(read(next(iter(PINS)))["create_rows"])[key]
    require(source[4]==gate["create_slice_sha256"] and
            digest(owner_path(npc,key[0]).read_bytes()[source[2]:source[3]])==source[4],
            "10202 original create block")
    cases=accepted_cases()
    evidence,=(x for x in cases["fields"] if x["site"]==site)
    require(evidence["script_sha256"]==gate["script_sha256"] and evidence["free"]=="LV>29"
            and evidence["money"]=="-1" and not evidence["action_tokens"],
            "10202 exact selector source")
    selector,=(x["cases"] for x in cases["rows"] if x["site"]==site)
    for n in (1,28,29,30,31,160):
        case=selector[str(n)]
        require(case["passed"]==int(n>29) and case["minus_test"]==(n<=29)
                and case["window"]==[0,12 if n>29 else 1,271]
                and [w for w in case["work"] if w[1]==89]==([[29,89,-1]] if n>29 else []),
                "10202 original selector outcome")
    cancel,confirm=accepted_replies()["responses"][2]
    require(cancel["choice"]==8 and cancel["boundary"]=="RETURN" and cancel["events"]==0
            and confirm["choice"]==4 and confirm["boundary"]=="_MAP_IsValidCoordinate"
            and confirm["requested"]==list(target) and confirm["work_reads"][-1]==[29,89,-1],
            "10202 original response boundary")
    changed,=(x["cases"] for x in accepted_changes()["rows"] if x["site"]==site)
    require(changed["29"]["checks"]==[["_NPC_ActionPassCheck",0]]
            and changed["29"]["requested"]==list(target),
            "10202 original callback recheck limitation")
    row=warps[key]
    require(maxlevel==160 and row["indexed"] and [row["floor"],row["x"],row["y"]]==site
            and target_status(topology,target)=="COORDINATE_IN_BOUNDS_ONLY"
            and len(row["sections"])==1 and row["sections"][0]["conditions"]==("LV",)
            and row["sections"][0]["source_has_money"]
            and row["sections"][0]["targets"]==[(target,"COORDINATE_IN_BOUNDS_ONLY")],
            "10202 admitted source correspondence")
    row["level_route"]=dict(target=target,operator=">",operand=29,maxlevel=maxlevel,
                            allowed_level_count=131,source_kind="EXACT_10202_NEGATIVE_FREE_REFERENCE")
    return dict(source_floor=10202,target_floor=10204,operator=">",operand=29,maxlevel=maxlevel,
                allowed_level_count=131,denied_level_count=29,
                source_kind="EXACT_10202_NEGATIVE_FREE_REFERENCE")

def bind_pending_negative_levels(warps,npc,topology,maxlevel):
    """Bind only the 19 original-source rows with accepted instruction receipts."""
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    from tools.stoneage_map_world_priority_warpman import key_fields
    from tools.stoneage_transport_usage_probe import merge_file
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-NEGATIVE-LEVEL-SOURCE-CI-20261222.json","698f549548f0321655504aa9899d4296a7dc42ad")
    result=receipt["result"]
    require(receipt["run_id"]==51077075942 and receipt["job_id"]==157712197251
            and result["schema"]=="stoneage.character-npc.negative-level-source.r1"
            and result["synthetic_actors"] and not any(result[k] for k in
                ("native_process","actual_warp","actual_gold_debit","actual_item_mutation","quest_unlocked"))
            and result["new_active_edges"]==0 and result["selector_cases"]==42
            and result["response_cases"]==38 and maxlevel==160,"pending level source receipt")
    source=indexed(read(next(iter(PINS)))["create_rows"])
    domains=[];counts=Counter();seen=set()
    for proof,ev in zip(result["pins"],result["rows"],strict=True):
        key=tuple(proof["key"]);site=proof["site"];target=tuple(ev["target"]);threshold=ev["threshold"]
        require(key not in seen and key!=("genout/event04n.create",0)
                and ev["key"]==proof["key"] and ev["site"]==site and threshold in (0,4,49),
                "pending level evidence identity")
        seen.add(key);counts[threshold]+=1
        src=source[key];create=owner_path(npc,key[0]);raw=create.read_bytes()
        require(digest(raw)==proof["create_sha256"] and src[4]==proof["block_sha256"]
                and digest(raw[src[2]:src[3]])==src[4] and src[5]==site[0]
                and [proof["script"],"EXACT_SAME_NPC_SUBTREE_PATH",proof["script_sha256"]] in src[15],
                "pending level live original source block")
        script=owner_path(npc,proof["script"])
        require(digest(script.read_bytes())==proof["script_sha256"],"pending level original script")
        fields=key_fields(merge_file(script))
        require(fields.get(b"free")==[("LV>"+str(threshold)).encode("ascii")]
                and fields.get(b"money")==[b"-1"]
                and fields.get(b"warp")==[b",".join(str(n).encode() for n in target)],
                "pending level exact original fields")
        required={1,160,threshold+1}|({threshold} if threshold else set())
        require(set(ev["selector"])=={str(n) for n in required},"pending level legal fixture scope")
        for n in required:
            case=ev["selector"][str(n)];passed=int(n>threshold)
            require(case["passed"]==passed and case["minus_test"]==(not passed)
                    and case["window"]==[0,12 if passed else 1,271]
                    and [v for v in case["work"] if v[1]==89]==([[29,89,-1]] if passed else []),
                    "pending level original selector")
        require(ev["cancel"]["boundary"]=="RETURN" and ev["cancel"]["events"]==0
                and ev["confirm"]["boundary"]=="_MAP_IsValidCoordinate"
                and ev["confirm"]["requested"]==list(target)
                and ev["confirm"]["work_reads"][-1:]==[[29,89,-1]],
                "pending level original response boundary")
        row=warps[key]
        require(row["indexed"] and [row["floor"],row["x"],row["y"]]==site
                and target_status(topology,target)=="COORDINATE_IN_BOUNDS_ONLY"
                and len(row["sections"])==1 and row["sections"][0]["conditions"]==("LV",)
                and row["sections"][0]["source_has_money"]
                and row["sections"][0]["targets"]==[(target,"COORDINATE_IN_BOUNDS_ONLY")]
                and row.get("level_route") is None and row.get("paid_return_site") is None,
                "pending level live admission")
        row["level_route"]=dict(target=target,operator=">",operand=threshold,maxlevel=maxlevel,
                                allowed_level_count=maxlevel-threshold,
                                source_kind="EXACT_BATCH_NEGATIVE_FREE_REFERENCE")
        domains.append(dict(source_floor=site[0],target_floor=target[0],operator=">",operand=threshold,
                            maxlevel=maxlevel,allowed_level_count=maxlevel-threshold,denied_level_count=threshold,
                            source_kind="EXACT_BATCH_NEGATIVE_FREE_REFERENCE"))
    require(len(domains)==19 and counts=={0:17,4:1,49:1},"accepted batch extent")
    return domains

def bind_level_routes(warps,npc,setup,topology):
    from tools.stoneage_map_world_priority_warpman import screen_plain,key_fields
    from tools.stoneage_shadowed_branch_warpman_satisfiability_probe import _configured_maxlevel,parse_free_predicates,_compare
    from tools.stoneage_transport_usage_probe import merge_file
    from tools.stoneage_preserved_item_shop_r44 import EXPECTED
    setup_raw=Path(setup).read_bytes()
    require((len(setup_raw),digest(setup_raw))==EXPECTED["setup.cf"],"exact original level domain setup identity")
    maxlevel=_configured_maxlevel(setup)
    bound=0;domain_rows=[];additional=[]
    for key,floor,xy,target,create_hash,arg,arg_hash in LEVEL_ROUTES+ADDITIONAL_LEVEL_ROUTES:
        optional=any(key==r[0] for r in ADDITIONAL_LEVEL_ROUTES)
        create=owner_path(npc,key[0]);script=owner_path(npc,arg)
        require(digest(create.read_bytes())==create_hash and digest(script.read_bytes())==arg_hash,
                "exact level warp original source files")
        blocks=list(iter_blocks(create));fields=dict(blocks[key[1]])
        refs=[x for k,x in blocks[key[1]] if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii")
                and fields[b"floorid"]==str(floor).encode("ascii"),"exact level warp source assignment")
        merged=merge_file(script);report=screen_plain(merged,target,maxlevel)
        if optional and not report["ready_for_level_only_gate_replay"]:
            additional.append(dict(source_floor=floor,target_floor=target[0],status=report["status"]));continue
        require(report["ready_for_level_only_gate_replay"],"original pure level gate")
        atom=parse_free_predicates(key_fields(merged)[b"free"][0])[0][0]
        allowed=tuple(n for n in range(1,maxlevel+1) if _compare(n,atom.operator,atom.operand))
        require(bool(allowed) and len(allowed)==report["allowed_level_count"],"level route source domain witness")
        row=warps.get(key)
        if optional:
            if row is None:
                additional.append(dict(source_floor=floor,target_floor=target[0],status="NOT_LIVE_ADMITTED"));continue
            status=target_status(topology,target)
            if status!="COORDINATE_IN_BOUNDS_ONLY":
                additional.append(dict(source_floor=floor,target_floor=target[0],status=status));continue
        if row is None:continue
        require(row["indexed"] and row["floor"]==floor and (row["x"],row["y"])==xy
                and target_status(topology,target)=="COORDINATE_IN_BOUNDS_ONLY","level warp live source identity")
        sections=row["sections"]
        require(len(sections)==1 and sections[0]["conditions"]==("LV",)
                and not sections[0]["source_has_money"] and sections[0]["targets"]==[(target,"COORDINATE_IN_BOUNDS_ONLY")],
                "level warp archived segment correspondence")
        row["level_route"]=dict(target=target,operator=atom.operator,operand=atom.operand,maxlevel=maxlevel,
                                allowed_level_count=len(allowed))
        domain_rows.append(dict(source_floor=floor,target_floor=target[0],operator=atom.operator,operand=atom.operand,
                                maxlevel=maxlevel,allowed_level_count=len(allowed),denied_level_count=maxlevel-len(allowed)))
        bound+=1
        if optional:additional.append(dict(source_floor=floor,target_floor=target[0],status="BOUND"))
    require(len(additional)==2 and bound-sum(r["status"]=="BOUND" for r in additional)==2,
            "prior level route scope preserved")
    domain_rows.append(bind_10202_negative_level(warps,npc,topology,maxlevel))
    bound+=1
    batch=bind_pending_negative_levels(warps,npc,topology,maxlevel)
    domain_rows.extend(batch);bound+=len(batch)
    return dict(original_level_routes=len(LEVEL_ROUTES)+len(ADDITIONAL_LEVEL_ROUTES)+1+len(batch),bound_live_npc_routes=bound,new_topology_edges=0,
                level_domain_rows=domain_rows,additional_level_dispositions=additional,original_native_execution_verified=False)

def bind_wallet117(warps,npc,topology):
    """One exact original wallet source and its independently observed zero destination."""
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    from tools.stoneage_map_world_priority_warpman import key_fields
    from tools.stoneage_transport_usage_probe import merge_file
    from tools.stoneage_character_npc_wallet117_reference import SITE,PAID_TARGET,ZERO_TARGET,CAPS,wallet_terms
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-WALLET117-DOMAIN-CI-20261223.json","ddecddb30577619200853aebf2472e2d1cde156f")
    result=proof["result"]
    require(proof["run_id"]==51279871210 and proof["job_id"]==158404656829
            and result["schema"]=="stoneage.character-npc.wallet117-domain-source.r1"
            and result["synthetic_actor"] and not result["actual_gold_debit"]
            and not result["actual_warp"] and not result["quest_unlocked"]
            and result["local_caps"]==list(CAPS) and len(result["rows"])==321,
            "wallet117 source domain receipt")
    balances=[r["balance"] for r in result["rows"]]
    require(balances==sorted(set(balances)) and set(range(101))<=set(balances)
            and set(CAPS)<=set(balances),"wallet117 boundary coverage")
    for r in result["rows"]:
        terms=wallet_terms(r["balance"],CAPS[-1])
        require(terms==(r["fee"],tuple(r["target"])) and
                r["outcome"]==("PRE_WARP_CALL" if not r["balance"] else "PRE_WORK_WRITE"),
                "wallet117 original balance branch")
    old=pinned(ROOT/"STONEAGE-MAP-WORLD-ORIGINAL-117-FEE-HANDOFF-CI-20261221.json",
               "ae1b04a332ea229131cc60b898858ea4558affc9")["result"]
    require(old["synthetic_work_handoff"] and not old["actual_gold_debit"] and not old["actual_warp"]
            and all(r["write"]==[29,89,r["fee"]] and r["read"]==[29,89]
                    and r["debit"]==[29,r["fee"]] for r in old["rows"]),
            "wallet117 original fee handoff")
    key=("genout/manmoshall.create",18);arg="genout/wpm_117_6_5"
    src=indexed(read(next(iter(PINS)))["create_rows"])[key]
    raw=owner_path(npc,key[0]).read_bytes()
    arg_hash="1e53e423f6de50cb5065b84b01cba1f589712c2a3cced224b7368df0a1626458"
    require(digest(raw)=="d09462b9627049b9efb6cb1c05a640c841bd1a15f4e62aceda79efaec41cd40b"
            and src[4]=="7cd964262a05598ec5e2231ecc83bd08ba0f07daf52066bb81f606c734c233ec"
            and digest(raw[src[2]:src[3]])==src[4] and src[5]==117 and src[7]==[6,5,6,5]
            and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",arg_hash] in src[15],
            "wallet117 original create identity")
    script=owner_path(npc,arg)
    require(digest(script.read_bytes())==arg_hash,"wallet117 original argument identity")
    fields=key_fields(merge_file(script))
    require(fields.get(b"free")==[b""] and fields.get(b"money")==[b"1"]
            and fields.get(b"warp")==[b"110,23,27"],"wallet117 original fields")
    row=warps[key]
    require(row["indexed"] and (row["floor"],row["x"],row["y"])==SITE
            and all(target_status(topology,t)=="COORDINATE_IN_BOUNDS_ONLY" for t in (PAID_TARGET,ZERO_TARGET))
            and len(row["sections"])==1 and not row["sections"][0]["conditions"]
            and row["sections"][0]["source_has_money"]
            and row["sections"][0]["targets"]==[(PAID_TARGET,"COORDINATE_IN_BOUNDS_ONLY")]
            and not any(row.get(k) for k in ("level_route","paid_return_site","multiplier_route")),
            "wallet117 live identity and two target bounds")
    row["wallet117_reference"]=True
    return dict(bound_live_npc_routes=1,original_balance_cases=321,zero_target=ZERO_TARGET,
                paid_target=PAID_TARGET,original_native_execution_verified=False,new_topology_edges=0)

def bind_multiplier_routes(warps,npc,topology,maxlevel):
    """Only two original multiplier sources with accepted full-domain calculation."""
    from tools.stoneage_map_world_gate_facing_replay import ROOT,pinned
    from tools.stoneage_character_npc_multiplier_fee_source import gather
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-MULTIPLIER-FEE-SOURCE-CI-20261223.json","8c21d228de84e612ffdb3d0851051c6341888244")
    result=receipt["result"]
    require(receipt["run_id"]==51079711307 and receipt["job_id"]==157721321360
            and result["schema"]=="stoneage.character-npc.multiplier-fee-source.r1"
            and result["synthetic_actors"] and not result["actual_gold_debit"] and not result["actual_warp"]
            and not result["quest_unlocked"] and maxlevel==160,"multiplier original receipt")
    sources=gather(npc)
    require(sources==result["sources"] and len(sources)==2
            and result["rows"]==[dict(floor=s["site"][0],level=n,fee=n*5)
                                 for s in sources for n in range(1,maxlevel+1)],
            "multiplier exact source and fee domain")
    for s in sources:
        row=warps[tuple(s["key"])];target=tuple(s["target"])
        require(row["indexed"] and [row["floor"],row["x"],row["y"]]==s["site"]
                and target_status(topology,target)=="COORDINATE_IN_BOUNDS_ONLY"
                and len(row["sections"])==1 and not row["sections"][0]["conditions"]
                and row["sections"][0]["source_has_money"]
                and row["sections"][0]["targets"]==[(target,"COORDINATE_IN_BOUNDS_ONLY")]
                and row.get("level_route") is None and row.get("paid_return_site") is None,
                "multiplier exact live source")
        row["multiplier_route"]=dict(target=target,multiplier=5,maxlevel=maxlevel)
    return dict(bound_live_npc_routes=2,original_fee_calculation_cases=320,
                original_full_selector_verified=False,original_native_execution_verified=False,new_topology_edges=0)

def multiplier_quote(session,row):
    cfg=row.get("multiplier_route")
    if cfg is None or session.world_profile!="recovered25":return "UNQUALIFIED",0
    p=session.player_position
    if p.floor_id!=row["floor"] or abs(p.x-row["x"])+abs(p.y-row["y"])!=1:return "NOT_ADJACENT",0
    c=session.player_state.character
    level=c.fields.get("level") if c is not None else None
    gold=c.fields.get("gold") if c is not None else None
    if type(level) is not int or not 1<=level<=cfg["maxlevel"]:return "UNKNOWN_LEVEL",0
    if type(gold) is not int or gold<0:return "UNKNOWN_STONE",0
    fee=level*cfg["multiplier"]
    return ("AVAILABLE",fee) if gold>=fee else ("INSUFFICIENT_STONE",fee)

def dispatch_multiplier(facade,session,row,*,confirmed,expected_fee):
    from dataclasses import replace
    from types import MappingProxyType
    why,fee=multiplier_quote(session,row)
    if why!="AVAILABLE":return session,why,0
    if confirmed is not True:return session,"CANCELLED",0
    if type(expected_fee) is not int or expected_fee!=fee:return session,"QUOTE_CHANGED",0
    facade.read_viewport(session,radius=1)
    target=MapPosition(*row["multiplier_route"]["target"])
    facade.read_viewport(replace(session,player_position=target),radius=1)
    state=session.player_state
    fields=dict(state.character.fields);fields["gold"]-=fee
    updated=replace(session,player_position=target,player_state=replace(state,
                    character=replace(state.character,fields=MappingProxyType(fields))))
    return updated,"REFERENCE_COMPLETE",fee

def classify_money_literal(fields,floor):
    """Read-only classification, not fee interpretation or admission."""
    values=fields.get(b"money",[])
    if not values:return "ABSENT"
    if len(values)!=1:return "DUPLICATE_HELD"
    if floor==117:return "FLOOR117_SPECIAL_WALLET_HELD"
    import re
    value=values[0]
    if value==b"-1":return "NEGATIVE_SENTINEL_HELD"
    if re.fullmatch(rb"[0-9]+",value):return "UNSIGNED_LITERAL_REFERENCE"
    if re.fullmatch(rb"LV\s*\*\s*[0-9]+",value,re.I):return "LEVEL_MULTIPLIER_HELD"
    return "OTHER_MONEY_GRAMMAR_HELD"

def simple_literal_reference(fields,floor,maxlevel):
    """Expose only a proven scalar grammar, not admission or a quoted fee."""
    import re
    from tools.stoneage_shadowed_branch_warpman_satisfiability_probe import _compare
    require(type(maxlevel) is int and 1<=maxlevel<=10000,"validated level domain")
    free=fields.get(b"free",[])
    result=dict(free_shape="UNRESOLVED",money_shape=classify_money_literal(fields,floor))
    if len(free)==1:
        if not free[0]:
            result["free_shape"]="EMPTY_LITERAL_NOT_UNCONDITIONAL"
        else:
            m=re.fullmatch(rb"LV\s*(=|<|>)\s*([+-]?[0-9]{1,9})",free[0],re.I)
            if m:
                op=m[1].decode("ascii");n=int(m[2])
                allowed=sum(_compare(v,op,n) for v in range(1,maxlevel+1))
                result.update(free_shape="SINGLE_LEVEL_LITERAL",operator=op,operand=n,
                              maxlevel=maxlevel,allowed_level_count=allowed,
                              denied_level_count=maxlevel-allowed)
    values=fields.get(b"money",[])
    if len(values)==1:
        val=values[0]
        if re.fullmatch(rb"[+-]?[0-9]{1,9}",val):
            result["money_literal"]=int(val)
        else:
            m=re.fullmatch(rb"LV\s*\*\s*([0-9]{1,9})",val,re.I)
            if m:result["money_level_multiplier"]=int(m[1])
    return result

def audit_simple_frontier(warps,npc,topology,*,maxlevel):
    """Exact original 30 historical simple-shape records, no activation.

    The historical index lists only selected keys; the original merged
    bytes establish actual message/control field presence. Report only
    field names/shape and counts, never original dialog text.
    """
    from tools.stoneage_map_world_priority_warpman import key_fields
    from tools.stoneage_transport_usage_probe import merge_file
    c=pinned_json(WARP);segments=defaultdict(list)
    for seg in c["source_control_segments"]:segments[seg["script_path"]].append(seg)
    rows=[];groups=Counter();live=Counter();dispositions=Counter();literal_shapes=Counter()
    allowed={"FREE","WARP","MONEY","nomal_msg","warp_msg"}
    for src in c["source_create_references"]:
        arg=src["original_source_script_path"];ss=segments[arg]
        if len(ss)!=1:continue
        seg=ss[0];target=seg["source_warp_coordinate_triples"]
        if (seg["source_header_marker"]!="PLAIN" or len(target)!=1 or target[0][0]<=0
            or set(seg["source_condition_keywords"])-{"LV"} or set(seg["source_key_occurrences"])-allowed):continue
        historical_key=(src["source_create_path"],src["source_create_brace_ordinal"])
        key=corrected_create_key(src)
        group=("lv" if seg["source_condition_keywords"] else "no_keyword")+("_money" if "MONEY" in seg["source_key_occurrences"] else "_no_money")
        groups[group]+=1
        path=owner_path(npc,arg)
        require(digest(path.read_bytes())==src["original_source_script_sha256"],"simple frontier exact script SHA")
        create=owner_path(npc,key[0])
        require(digest(create.read_bytes())==src["source_create_sha256"],"simple frontier exact create SHA")
        entries=list(iter_blocks(create));block=entries[key[1]]
        refs=[v for k,v in block if k==b"enemy"]
        require(len(refs)==1 and refs[0].partition(b"|")[2]==b"file:"+arg.encode("ascii")
                and dict(block).get(b"floorid")==str(src["floor_id"]).encode("ascii"),
                "simple frontier exact argument assignment: "+str(key))
        if key!=historical_key:
            source=indexed(read(next(iter(PINS)))["create_rows"])
            corrected=source[key];old=source[historical_key]
            require(corrected[4]=="1f089373ac9d11099e61c22ab38c2e31eaa5ff2556064d07cd98dbf3d2869479"
                    and digest(create.read_bytes()[corrected[2]:corrected[3]])==corrected[4]
                    and corrected[5:7]==[1020,16065] and corrected[11]=="npcgen_warpman"
                    and [arg,"EXACT_SAME_NPC_SUBTREE_PATH",src["original_source_script_sha256"]] in corrected[15]
                    and any(v[0]=="genout/signb_1020_14_9" for v in old[15]),
                    "1020 corrected ordinal crosswalk")
        fields=key_fields(merge_file(path))
        field_names=[]
        for field in fields:
            try:name=field.decode("ascii")
            except UnicodeError:name="<nonascii>"
            if not name.replace("_","").isalnum():name="<other>"
            field_names.append(name[:40])
        row=warps.get(key);floor=src["floor_id"]
        if row is not None:live[group]+=1
        status=target_status(topology,tuple(target[0]))
        if row is None:disposition="NOT_LIVE_ADMITTED"
        elif row.get("wallet117_reference") is True:disposition="QUALIFIED_WALLET117_REFERENCE"
        elif row.get("multiplier_route") is not None:disposition="QUALIFIED_MULTIPLIER_REFERENCE"
        elif key!=historical_key:disposition="CORRECTED_ORDINAL_HELD_NOT_EXECUTABLE"
        elif row.get("paid_return_site") is not None:disposition="EXISTING_FIXED_PAID_RETURN"
        elif row.get("level_route",{}).get("source_kind") in ("EXACT_10202_NEGATIVE_FREE_REFERENCE","EXACT_BATCH_NEGATIVE_FREE_REFERENCE"):
            disposition="QUALIFIED_NEGATIVE_LEVEL_REFERENCE"
        elif row.get("level_route") is not None:disposition="QUALIFIED_LEVEL_REFERENCE"
        else:disposition="HELD_NOT_EXECUTABLE"
        dispositions[disposition]+=1
        literal=simple_literal_reference(fields,floor,maxlevel)
        literal_shapes[literal["free_shape"]]+=1
        if row is not None and disposition in ("HELD_NOT_EXECUTABLE","CORRECTED_ORDINAL_HELD_NOT_EXECUTABLE"):
            require(row["indexed"] and len(row["sections"])==1
                    and row["sections"][0]["targets"]==[(tuple(target[0]),status)]
                    and row["sections"][0]["source_has_money"]
                    and row.get("level_route") is None and row.get("paid_return_site") is None,
                    "held literal reference source correspondence")
            row["held_simple_literal"]=literal
        rows.append(dict(source_floor=floor,target_floor=target[0][0],target=list(target[0]),key=list(key),
                         historical_key=list(historical_key),ordinal_corrected=key!=historical_key,group=group,
                         actual_field_names=sorted(field_names),free_msg_present=b"freemsg" in fields,
                         pay_msg_present=b"paymsg" in fields,nomal_msg_present=b"nomalmsg" in fields or b"nomal_msg" in fields,
                         money_shape=literal["money_shape"],literal_reference=literal,target_status=status,
                         live_source=row is not None,disposition=disposition))
    require(groups=={"lv_money":20,"lv_no_money":4,"no_keyword_money":6} and len(rows)==30,
            "pinned simple frontier census")
    return dict(historical_rows=len(rows),live_rows=sum(live.values()),historical_groups=dict(groups),
                live_groups=dict(live),dispositions=dict(dispositions),literal_shapes=dict(literal_shapes),
                held_literal_windows=sum("held_simple_literal" in r for r in warps.values()),rows=rows,
                new_fee_rules_enabled=bool(dispositions["QUALIFIED_MULTIPLIER_REFERENCE"]),quest_unlocked=False)

def level_quote(session,row):
    from tools.stoneage_shadowed_branch_warpman_satisfiability_probe import _compare
    config=row.get("level_route")
    if config is None or session.world_profile!="recovered25":return "UNQUALIFIED"
    p=session.player_position
    if p.floor_id!=row["floor"] or abs(p.x-row["x"])+abs(p.y-row["y"])!=1:return "NOT_ADJACENT"
    c=session.player_state.character
    level=c.fields.get("level") if c is not None else None
    if type(level) is not int or not 1<=level<=config["maxlevel"]:return "UNKNOWN_LEVEL"
    if not _compare(level,config["operator"],config["operand"]):return "LEVEL_DENIED"
    return "AVAILABLE"

def dispatch_level(facade,session,row,*,confirmed):
    from dataclasses import replace
    reason=level_quote(session,row)
    if reason!="AVAILABLE":return session,reason
    if confirmed is not True:return session,"CANCELLED"
    facade.read_viewport(session,radius=1)
    target=MapPosition(*row["level_route"]["target"])
    updated=replace(session,player_position=target)
    facade.read_viewport(updated,radius=1)
    return updated,"REFERENCE_COMPLETE"

def warp_tag(key):return "npc_warp_"+reference_tag(key)

def warp_text(row):
    labels={"ZERO_SENTINEL_HELD":"零值占位，隔离",
            "AMBIGUOUS_FLOOR_147_HELD":"双布局未决，隔离",
            "OUTSIDE_CANONICAL_MAPS":"当前地图范围之外",
            "OUTSIDE_MAP_BOUNDS":"超出当前地图坐标范围",
            "COORDINATE_IN_BOUNDS_ONLY":"坐标在范围内，通行未证"}
    lines=["原始传送参数参考（不是可通行路线或任务提示）",""]
    if not row["indexed"]:lines.append("原件身份已核对；缺少对应历史源块索引，不推测目标。")
    for b in row["sections"]:
        lines.append(f'源段 {b["number"]} · {b["marker"]}')
        lines.append("条件类别："+("、".join(b["conditions"]) or "未记录；不代表无条件"))
        lines.append("原始字段："+("、".join(b["fields"]) or "未记录"))
        for t,status in b["targets"]:
            lines.append(f'目标参数 {t[0]} / ({t[1]}, {t[2]}) · {labels[status]}')
        if b["source_has_money"]:lines.append("存在费用字段；未计算或扣除费用。")
        lines.append("")
    held=row.get("held_simple_literal")
    if held is not None:
        if held["free_shape"]=="SINGLE_LEVEL_LITERAL":
            lines.append(f'原始 FREE 字段：LV {held["operator"]} {held["operand"]}（仅数值条件参考，非准入判定）')
        elif held["free_shape"]=="EMPTY_LITERAL_NOT_UNCONDITIONAL":
            lines.append("原始 FREE 字段为空；不表示无条件通行。")
        else:lines.append("原始 FREE 字段语法未确认，不推测通行条件。")
        if "money_literal" in held:
            lines.append(f'原始 MONEY 数值：{held["money_literal"]}（非实际扣费）')
        elif "money_level_multiplier" in held:
            lines.append(f'原始 MONEY 字段：LV × {held["money_level_multiplier"]}（非实际扣费）')
        if held["money_shape"]=="NEGATIVE_SENTINEL_HELD":
            lines.append("负值标记未获执行准入，不能当作负数扣费或免费传送。")
        elif held["money_shape"]=="FLOOR117_SPECIAL_WALLET_HELD":
            lines.append("117 地图有专门钱包分支，不能按字段数值直接扣费。")
        lines.append("")
    if row.get("paid_return_site") is not None:
        lines.append("此人物另有已验付费返回参考按钮，确认后扣除300石币并变更位置；不执行任务或事件。")
    elif row.get("wallet117_reference") is True:
        lines.append("此人物另有特殊钱包参考按钮：余额为0去117(225,13)，1–9扣全部，10以上扣90%向下取整去110(23,27)；须确认，不执行任务。")
    elif row.get("multiplier_route") is not None:
        lines.append("此人物另有等级乘数付费参考按钮：等级 × 5 石币，确认并核验余额后变更位置；不执行任务或事件。")
    elif row.get("level_route") is not None:
        cfg=row["level_route"]
        lines.append(f'此人物另有原始等级传送参考：LV {cfg["operator"]} {cfg["operand"]}；无费用或任务状态变更。')
        if cfg.get("source_kind") in ("EXACT_10202_NEGATIVE_FREE_REFERENCE","EXACT_BATCH_NEGATIVE_FREE_REFERENCE"):
            lines.append("原始 MONEY=-1；仅此已核原始选择分支的满足等级参考执行，不是负数扣费。")
    else:
        lines.append("不执行此窗口的传送、付费、物品变更或事件标志。既有已验传送入口不变。")
    return "\n".join(lines)

def show_warp(root,row,*,paid_return=None,level_warp=None,multiplier_warp=None,wallet117_warp=None):
    import tkinter as tk
    from tkinter import ttk
    win=tk.Toplevel(root);win.title((row["name"] or "（原名为空）")+" · 原始传送参考");win.transient(root)
    frame=ttk.Frame(win,padding=8);frame.pack(fill="both",expand=True)
    text=tk.Text(frame,width=68,height=20,wrap="word")
    bar=ttk.Scrollbar(frame,orient="vertical",command=text.yview);text.configure(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y");text.pack(side="left",fill="both",expand=True)
    text.insert("1.0",warp_text(row));text.configure(state="disabled")
    if paid_return is not None and row.get("paid_return_site") is not None:
        ttk.Button(win,text="返回 · 300石币（参考）",command=paid_return).pack(pady=4)
    if level_warp is not None and row.get("level_route") is not None:
        ttk.Button(win,text="等级条件传送（参考）",command=level_warp).pack(pady=4)
    if multiplier_warp is not None and row.get("multiplier_route") is not None:
        ttk.Button(win,text="等级 × 5 石币（参考）",command=multiplier_warp).pack(pady=4)
    if wallet117_warp is not None and row.get("wallet117_reference") is True:
        ttk.Button(win,text="特殊钱包传送（参考）",command=wallet117_warp).pack(pady=4)
    ttk.Button(win,text="确定",command=win.destroy).pack(pady=6)
    return win,text

def main():
    from tools.stoneage_map_world_947_stack_candidate import run as stack_run
    from tools.stoneage_map_world_start import apply_expansion_admissions
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","activity","spawn","graphics"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tk-smoke",action="store_true");a=p.parse_args()
    rows=records(exact(a.spawn.read_bytes(),SPAWN_BYTES,SPAWN_SHA),exact(a.graphics.read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA))
    cat=exact(a.activity.read_bytes(),ACTIVITY_BYTES,ACTIVITY_SHA)
    def inspect(stack):
        stack=apply_expansion_admissions(stack,a.server/"mapwarp.txt")
        warps,result=load_warps(a.npc,a.activity,rows,admitted_keys={tuple(x[:2]) for x in cat["function_rows"]},
                                 topology=stack.world_adapter.topology)
        if a.tk_smoke:
            import tkinter as tk
            root=tk.Tk();root.withdraw();checked=0
            try:
                for row in warps.values():
                    win,widget=show_warp(root,row)
                    require(widget.get("1.0","end-1c")==warp_text(row) and widget.cget("state")=="disabled","actual read-only warp window")
                    win.destroy();checked+=1
                require(checked==179,"actual reference window extent")
            finally:root.destroy()
            result["actual_tk_warp_windows"]=checked
        return result
    result=stack_run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,
                     include_five=True,include_server=True,include_residual_server=True,include_residual_client=True,
                     owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
                     inspect_stack=inspect)["runtime_viewport"]
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
