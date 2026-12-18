"""Source-pinned, movement-only observation of the four chatroom ticket approaches.

No ticket issuance, interaction dispatch, gold mutation or new topology edge.
"""
from hashlib import sha256
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_singleplayer_domain import MapPosition

CREATE_ISSUER = "chatroom/chatroom.create"
CREATE_GATE = "genout/chatroom.create"
CREATE_HASHES = {
    CREATE_ISSUER: "068c36b326759fde126bc6cc72796645468c0823c46deb3a328e6a98814345cd",
    CREATE_GATE: "b22738c60c5b57513e23ae7abba4f20f7c5ecb41827aa72ba28b65aaa1c51bf0",
}
PINS = (
    (1012, 2521, 21, "bea28a8d292d1d19c6e42bb4fda549c417da1014462c99118fb3aa2b695762be", "31360c8f1e45e17f7903085c10b46dd92bea7f928d4c49cb5d94b5127b524ae1", "9e08f80f4142e5153fd12d0eb95ee7b6138634f328668356915ed9001853cb74"),
    (2012, 2522, 25, "7c9ab5110098a53a372c5e37edd98f33c78e2c2509526093c959c33e6ed91c78", "51fabd12f09d5ad37014d6c9e178048e32edfebde2b339b6abb38f9aa418db3b", "46bf99e0232c14730737dcf5a550e1dc25019e8d04f89c54ca5243864a57e350"),
    (3012, 2523, 29, "3cbe67519fc92a668394fabcdc28860c4e26cde2b48b6a95297e779472c77bbd", "5cb627b55dfaefe87e40e72ec520914f7bf2d425ccd2564bf02e05c15a152f8d", "8329c203915768877a042938a0261ab71be0bb985f839b915a30d502aeed2190"),
    (4012, 2524, 33, "d5084197bc6f83f7044eae19ccc8f2914498e98dc560b54de42e9ef22838cd3d", "1954132d2687c51a34ceff3735210eed7092d8b6ab42a334a83c33f514b75dc1", "13c2ef88e402ee80c45cc1cce99a6baf028b0901a7df6451f29abc5b3a1f792f"),
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def source_binding(npc_dir, blocks, ordinal, floor, xy, script, digest, family):
    require(0 <= ordinal < len(blocks), "chatroom create ordinal drift")
    block = blocks[ordinal]
    x, y = xy
    require([v for k, v in block if k == b"floorid"] == [str(floor).encode()]
            and [v for k, v in block if k == b"borncorner"] == [f"{x},{y},{x},{y}".encode()]
            and [v for k, v in block if k == b"enemy"] == [f"{family}|file:{script}".encode()],
            "chatroom create binding drift")
    raw = (npc_dir / script).read_bytes()
    require(sha256(raw).hexdigest() == digest, "chatroom script SHA drift")
    direction = [v for k,v in block if k == b"dir"]
    require(len(direction) == 1 and direction[0] in tuple(str(i).encode() for i in range(8)),
            "chatroom source direction drift")
    return dict(floor=floor, xy=list(xy), direction=int(direction[0]), create_ordinal=ordinal,
                script=script, script_sha256=digest)


def chatroom_source_rows(npc_dir):
    blocks = {}
    for name, digest in CREATE_HASHES.items():
        p = npc_dir / name
        require(sha256(p.read_bytes()).hexdigest() == digest, "chatroom create SHA drift")
        blocks[name] = list(iter_blocks(p))
    rows = []
    for i, (floor, item, y, issue_hash, gate_hash, return_hash) in enumerate(PINS):
        issuer = source_binding(npc_dir, blocks[CREATE_ISSUER], 2*i, floor, (18,16),
                                f"chatroom/ticket{floor}", issue_hash, "changeevent")
        gate = source_binding(npc_dir, blocks[CREATE_GATE], i, floor, (14,13),
                              f"genout/wpm_{floor}_14_13", gate_hash, "npcgen_warpman")
        back = source_binding(npc_dir, blocks[CREATE_GATE], 14+i, 110, (37,y-1),
                              f"genout/wpm_110_37_{y-1}", return_hash, "npcgen_warpman")
        require((issuer["direction"],gate["direction"],back["direction"]) == (6,4,6),
                "chatroom source facing drift")
        rows.append(dict(floor=floor, ticket=item, issuer=issuer, gate=gate, return_gate=back,
                         target=[110,37,y], return_target=[floor,13,13]))
    return rows


def position(p):
    return [p.floor_id,p.x,p.y]


def front_cell(source, distance):
    """Pinned descendant CHAR_getDXDY ray, not a native talk-execution claim."""
    require(type(distance) is int and distance in (1,2), "chatroom ray distance")
    directions=((0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1))
    direction=source["direction"]
    require(type(direction) is int and 0<=direction<8,"chatroom direction")
    dx,dy=directions[direction]
    x,y=source["xy"]
    return x+distance*dx,y+distance*dy


def verify_chatroom_approaches(facade, independent, starts, npc_dir, *, planner=None, replayer=None):
    """Use existing verified arrival saves. Only walking, never a dialogue.
    
    Keep the historical one-cell rectangle attempt. If it fails, walk to the
    exact two-cell facing ray endpoint across the original counter. The ray is
    supported by a fixed descendant, not evidence of native dialogue execution.
    """
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk, replay_save
    planner = planned_walk if planner is None else planner
    replayer = replay_save if replayer is None else replayer
    rows = []
    for source in chatroom_source_rows(npc_dir):
        floor = source["floor"]
        issuer = source["issuer"]
        gate = source["gate"]
        x,y = issuer["xy"]
        keys = sorted((key for key,p in starts.items() if p.floor_id == floor),
                      key=lambda key:(max(abs(starts[key].x-x),abs(starts[key].y-y)),key))
        row = dict(**source, issuer_attempts=[], counter_attempts=[], gate_attempt=None, status="NO_VERIFIED_FLOOR_SAVE")
        rows.append(row)
        def approach(key, expected, point, name, *, exact=False):
            start = facade.continue_game(key)
            require(start.player_position == expected and independent.continue_game(key) == start,
                    "chatroom verified origin drift")
            px,py = point
            rect=(px,py,px,py) if exact else (px-1,py-1,px+1,py+1)
            got, commands, expanded, status, _ = planner(
                facade,start,rect=rect,limit=32768)
            result = dict(origin_save=key, origin=position(expected), status=status,
                          expanded=expanded, actual_commands=len(commands), target_rect=list(rect))
            if got is None:
                require(not commands and status != "REACHED_SOURCE_RECT","chatroom false approach")
                return result, None
            p = got.player_position
            require(status == "REACHED_SOURCE_RECT" and p.floor_id == floor
                    and max(abs(p.x-px),abs(p.y-py)) <= (0 if exact else 1),
                    "chatroom approach position drift")
            require(got.player_state == start.player_state and got.world_flags == start.world_flags,
                    "chatroom movement changed persistent player or world flags")
            slot = f"chatroom-approach-{floor}-{name}"
            replayer(facade,independent,key,commands,got,slot)
            result.update(destination=position(p), destination_save=slot,
                          level=got.player_state.character.fields["level"],
                          distance=max(abs(p.x-px),abs(p.y-py)), independent_replay_verified=True,
                          independent_disk_reopen_verified=True, payload_verified=True,
                          persistent_player_and_flags_preserved=True)
            return result,p
        for key in keys:
            issue_result,p = approach(key,starts[key],issuer["xy"],"issuer")
            row["issuer_attempts"].append(issue_result)
            row["status"] = "ISSUER_NOT_REACHED"
            counter = False
            if p is None:
                issue_result,p = approach(key,starts[key],front_cell(issuer,2),"issuer-counter",exact=True)
                row["counter_attempts"].append(issue_result)
                if p is None:
                    continue
                counter=True
            # Facing endpoint only: no rotation, interaction, wall crossing or grant.
            gate_result,_ = approach(issue_result["destination_save"],p,front_cell(gate,1),"gate-facing",exact=True)
            row["gate_attempt"] = gate_result
            row["status"] = (("COUNTER_AND_GATE_REACHED" if counter else "BOTH_POSITIONS_REACHED")
                             if gate_result["status"] == "REACHED_SOURCE_RECT" else "GATE_NOT_REACHED")
            break
    return dict(schema="stoneage.map-world.chatroom-approach.r2",rows=rows,
                reached_both_count=sum(r["status"] in ("BOTH_POSITIONS_REACHED","COUNTER_AND_GATE_REACHED") for r in rows),
                counter_and_gate_count=sum(r["status"] == "COUNTER_AND_GATE_REACHED" for r in rows),
                facing_basis="PINNED_DESCENDANT_GEOMETRY_ONLY", facing_state_verified=False,
                ticket_issued=False, dialogue_dispatched=False, new_active_edges=0,
                new_verified_floor_ids=[], original_native_talk_range_verified=False)


# Original time-gated overlap entrances, not dialogue WarpMan.
TIMED_CREATE_HASHES={
    "genout/warp_y.create":"859ff2ed23baadb20382508874cd3a63e603b84c7205c6f5d8998229f4f4c8b1",
    "genout/warp_y2.create":"a2e60d39af1d008b1f1d3c8d084cfdf36ad275c896a83895b4c295531a361352",
}
TIMED_PINS=(
    ((1000,63,117),(1011,10,15),"M","genout/warp_y.create"),
    ((1000,63,118),(1014,10,16),"A","genout/warp_y.create"),
    ((2000,103,80),(2011,15,21),"M","genout/warp_y.create"),
    ((2000,102,80),(2014,16,21),"A","genout/warp_y.create"),
    ((3000,105,66),(3011,15,21),"M","genout/warp_y2.create"),
    ((3000,106,66),(3014,16,21),"A","genout/warp_y2.create"),
    ((4000,55,93),(4011,15,21),"M","genout/warp_y2.create"),
    ((4000,56,93),(4014,16,21),"A","genout/warp_y2.create"),
)


def match_timed_block(block,source,target,token,functionsets):
    from tools.stoneage_versioned_world_geometry_probe import _rect_from_fields
    floor,x,y=source
    fields={k:v for k,v in block if k!=b"enemy"}
    if fields.get(b"floorid")!=str(floor).encode():return False
    if _rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")!=(x,y,x,y):return False
    expected=b"|".join(str(v).encode() for v in (*target,token))
    matches=[]
    for k,v in block:
        if k!=b"enemy":continue
        name,sep,arg=v.partition(b"|")
        if sep and functionsets.get(name.strip().lower())==b"warp" and arg==expected:
            matches.append(v)
    require(len(matches)<=1,"duplicate timed Warp reference")
    return bool(matches)


def timed_village_source_rows(npc_dir):
    from tools.stoneage_versioned_world_geometry_probe import _template_functionsets
    functions=_template_functionsets(npc_dir)
    blocks={}
    for path,digest in TIMED_CREATE_HASHES.items():
        p=npc_dir/path
        require(sha256(p.read_bytes()).hexdigest()==digest,"timed Warp CREATE SHA drift")
        blocks[path]=list(iter_blocks(p))
    rows=[]
    for source,target,token,path in TIMED_PINS:
        ordinals=[i for i,b in enumerate(blocks[path]) if match_timed_block(b,source,target,token,functions)]
        require(len(ordinals)==1,"timed Warp exact source not unique")
        rows.append(dict(source=list(source),target=list(target),time_token=token,
                         create_path=path,create_sha256=TIMED_CREATE_HASHES[path],
                         create_ordinal=ordinals[0],source_hash_verified=True))
    return rows


def verify_timed_village_approaches(facade,independent,starts,npc_dir):
    """Exact original source and actual adjacent approach, without time activation."""
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    topology=facade.coordinator.topology
    rows=timed_village_source_rows(npc_dir)
    timed={MapPosition(*r["source"]) for r in rows}
    for row in rows:
        p=MapPosition(*row["source"]);target=MapPosition(*row["target"])
        require(topology.is_valid_position(p) and topology.is_valid_position(target),
                "timed Warp coordinate outside canonical maps")
        require(topology.active_warp_at(p) is None,"unqualified timed Warp already active")
        backs=[e for e in topology.legacy_warps if e.active and e.time_token is None
               and e.source==target and e.destination==p]
        require(len(backs)==1,"timed Warp reciprocal ordinary return drift")
        row.update(reciprocal_ordinary_edge_verified=True,attempts=[],status="NO_VERIFIED_SOURCE")
        keys=sorted((k for k,v in starts.items() if v.floor_id==p.floor_id),
                    key=lambda k:(max(abs(starts[k].x-p.x),abs(starts[k].y-p.y)),k))
        goals=[MapPosition(p.floor_id,p.x+dx,p.y+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
        goals=[q for q in goals if topology.is_valid_position(q) and q not in timed
               and topology.active_warp_at(q) is None]
        for key in keys:
            initial=facade.continue_game(key)
            require(initial.player_position==starts[key] and independent.continue_game(key)==initial,
                    "timed Warp verified seed drift")
            for q in sorted(goals,key=lambda v:(max(abs(v.x-initial.player_position.x),
                    abs(v.y-initial.player_position.y)),v.x,v.y)):
                got,commands,expanded,status,_=planned_walk(facade,initial,rect=(q.x,q.y,q.x,q.y))
                attempt=dict(origin_save=key,goal=position(q),status=status,expanded=expanded,
                             actual_commands=len(commands))
                row["attempts"].append(attempt)
                if got is None:continue
                if any(c in timed for c in commands):
                    attempt["status"]="PLAN_CROSSES_UNQUALIFIED_TIMED_CELL"
                    continue
                require(got.player_position==q and got.player_state==initial.player_state
                        and got.world_flags==initial.world_flags,"timed Warp approach state drift")
                slot=f"timed-village-approach-{target.floor_id}"
                replay_save(facade,independent,key,commands,got,slot)
                row.update(status="ADJACENT_REACHED",approach=position(q),approach_save=slot,
                           independent_replay_verified=True,payload_verified=True,
                           independent_disk_reopen_verified=True,player_state_preserved=True)
                break
            if row["status"]=="ADJACENT_REACHED":break
        if row["status"]!="ADJACENT_REACHED" and row["attempts"]:
            row["status"]="ADJACENT_NOT_REACHED"
    return dict(schema="stoneage.map-world.timed-village-approach.r1",rows=rows,
                original_time_token_semantics_verified=False,native_execution=False,
                time_gate_activated=False,new_active_edges=0,newly_verified_floor_ids=[],
                adjacent_reached_count=sum(r["status"]=="ADJACENT_REACHED" for r in rows))


# Exact isolated original getLSTime result (accepted #993) and predicate (#994).
# This is a test-only reference, not a verified original overlap call path.
TIMED_PHASE={"N":0,"M":1,"A":2}


def recovered25_reference_phase(hour):
    require(type(hour) is int and 0<=hour<1024,"reference hour outside original domain")
    if 701<=hour<=930:return 1
    if 201<=hour<=300:return 3
    if 301<=hour<=700:return 0
    return 2


def timed_reference_allowed(token,hour):
    require(token in TIMED_PHASE,"unqualified original time token")
    return TIMED_PHASE[token]==recovered25_reference_phase(hour)


def verified_timed_approaches(report):
    expected={target[0]:(source,target,token,path) for source,target,token,path in TIMED_PINS}
    rows=report["rows"]
    require(len(rows)==len(expected) and {r["target"][0] for r in rows}==set(expected),
            "timed approach scope drift")
    seeds=[]
    for row in rows:
        s,t,token,path=expected[row["target"][0]]
        require(row["source"]==list(s) and row["target"]==list(t) and row["time_token"]==token
                and row["create_path"]==path and row["create_sha256"]==TIMED_CREATE_HASHES[path]
                and row["source_hash_verified"] is True and row["reciprocal_ordinary_edge_verified"] is True,
                "timed original receipt drift")
        if row["status"]!="ADJACENT_REACHED":continue
        p=row["approach"]
        require(p[0]==s[0] and abs(p[1]-s[1])+abs(p[2]-s[2])==1
                and row["approach_save"]==f"timed-village-approach-{t[0]}"
                and all(row.get(k) is True for k in ("independent_replay_verified","payload_verified",
                    "independent_disk_reopen_verified","player_state_preserved")),
                "timed approach seed not qualified")
        seeds.append(row)
    require(len(seeds)==report["adjacent_reached_count"],"timed approach count drift")
    return seeds


def timed_reference_step(facade,state,source,target,token,hour):
    """Explicit fixture-phase, real cell-entry command, bounded reference arrival."""
    from dataclasses import replace
    p=state.player_position
    if state.world_profile!="recovered25" or p.floor_id!=source.floor_id or abs(p.x-source.x)+abs(p.y-source.y)!=1:
        return None,"SOURCE_NOT_ADJACENT"
    if not timed_reference_allowed(token,hour):return None,"TIME_DENIED"
    topology=facade.coordinator.topology
    require(topology.active_warp_at(source) is None and topology.is_valid_position(target),
            "timed reference topology drift")
    step=facade.move_one_cell(state,destination=source)
    if not step.resolution.moved:return None,"ENTRY_COLLISION_REFUSED"
    require(step.session.player_position==source and not step.resolution.warp_triggered
            and step.session.player_state==state.player_state and step.session.world_flags==state.world_flags,
            "timed reference actual cell entry drift")
    facade.read_viewport(step.session,radius=1)
    arrived=replace(step.session,player_position=target)
    facade.read_viewport(arrived,radius=1)
    return arrived,"REACHED_REFERENCE"


def verify_timed_village_reference_roundtrips(facade,independent,report):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    rows=[];reached_ids=[]
    for seed in verified_timed_approaches(report):
        source=MapPosition(*seed["source"]);target=MapPosition(*seed["target"])
        token=seed["time_token"];key=seed["approach_save"]
        state=facade.continue_game(key)
        require(state.player_position==MapPosition(*seed["approach"]) and independent.continue_game(key)==state,
                "timed reference origin drift")
        hour={"N":500,"M":800,"A":100}[token]
        row=dict(source=seed["source"],target=seed["target"],token=token,hour_fixture=hour,
                 phase_fixture_only=True,denied_hours=[],status="NOT_REACHED",return_leg=None)
        rows.append(row)
        for wrong in (100,250,500,800):
            if timed_reference_allowed(token,wrong):continue
            denied,reason=timed_reference_step(facade,state,source,target,token,wrong)
            require(denied is None and reason=="TIME_DENIED","wrong phase admitted")
            row["denied_hours"].append(wrong)
        require(len(row["denied_hours"])==3,"timed denial scope drift")
        a,status=timed_reference_step(facade,state,source,target,token,hour)
        b,other=timed_reference_step(independent,independent.continue_game(key),source,target,token,hour)
        require(a==b and status==other,"timed reference independent replay drift")
        row["status"]=status
        if a is None:continue
        require(a.player_position==target and a.player_state==state.player_state and a.world_flags==state.world_flags
                and facade.read_viewport(a,radius=1)==independent.read_viewport(b,radius=1),
                "timed reference arrival state or payload drift")
        slot=f"timed-village-reference-{target.floor_id}"
        facade.save_game(slot,a)
        require(independent.continue_game(slot)==a,"timed reference reopen drift")
        row.update(arrival=position(target),arrival_save=slot,actual_entry_commands=1,
                   independent_replay_verified=True,independent_disk_reopen_verified=True,payload_verified=True,
                   player_state_preserved=True)
        reached_ids.append(target.floor_id)
        got,commands,expanded,why,_=planned_walk(facade,a,target_floor=source.floor_id)
        leg=dict(status=why,actual_commands=len(commands),expanded=expanded)
        row["return_leg"]=leg
        if got is not None:
            require(got.player_position==source and got.player_state==state.player_state
                    and got.world_flags==state.world_flags,"timed ordinary return drift")
            back=slot+"-return"
            replay_save(facade,independent,slot,commands,got,back)
            leg.update(arrival=position(source),arrival_save=back,independent_replay_verified=True,
                       payload_verified=True,independent_disk_reopen_verified=True)
    return dict(schema="stoneage.map-world.timed-village-reference-roundtrip.r1",rows=rows,
                reference_arrival_floor_ids=sorted(reached_ids),original_overlap_admission_verified=False,
                original_clock_leaf_and_predicate_fixtures_verified=True,phase_fixture_only=True,
                native_execution=False,desktop_enabled=False,game_clock_mutated=False,
                new_active_edges=0,newly_verified_floor_ids=[])
