"""Original cross-region Airplane source/boarding approaches, not transport execution."""
from hashlib import sha256
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file, assigned_file
from tools.stoneage_versioned_world_geometry_probe import _template_functionsets, _rect_from_fields
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_chatroom_approach import require,position

CREATE="chatroom/airplane.create"
PINS=(
    (0,"chatroom/airplane.arg","6f433c230b7831ae3e479f5906a27be001a7a3676b4c6f1ff1fef5b696aab742",13,(2000,105,87),(6000,46,84)),
    (1,"chatroom/airplane2.arg","c476f4196dd6aea0383b6c35c37af829385a65d06418ae2e2713afc660029b88",14,(4000,92,72),(6000,44,84)),
    (2,"chatroom/airplane3.arg","37f05434f802c3aff6d6491d339b5bcfda8bed1915ab0c9697d09208cd950f49",16,(5100,43,37),(6000,42,84)),
)


def exact_field(data,key):
    matches=[]
    for word in data.split(b"|"):
        k,sep,value=word.strip().partition(b":")
        if sep and k.strip()==key:matches.append(value.strip())
    require(len(matches)<=1,"duplicate transport field")
    return matches[0] if matches else None


def route_points(raw):
    require(raw is not None,"missing route")
    points=[]
    for part in raw.split(b";"):
        if not part.strip():continue
        pieces=part.split(b",")
        require(len(pieces)==3,"Airplane route point arity")
        point=tuple(int(v.strip()) for v in pieces)
        require(all(n>=0 for n in point),"negative route point")
        points.append(point)
    return points


def source_rows(npc_dir):
    funcs=_template_functionsets(npc_dir)
    create=npc_dir/CREATE
    blocks=list(iter_blocks(create))
    digest=sha256(create.read_bytes()).hexdigest()
    rows=[]
    for ordinal,path,pin,count,first,last in PINS:
        require(ordinal<len(blocks),"original Airplane CREATE ordinal absent")
        block=blocks[ordinal];fields={k:v for k,v in block if k!=b"enemy"}
        require(int(fields[b"floorid"])==first[0],"Airplane floor drift")
        refs=[]
        for k,v in block:
            if k!=b"enemy":continue
            template,sep,arg=v.partition(b"|")
            if sep and funcs.get(template.strip().lower())==b"airplane" and assigned_file(arg)==path:
                refs.append(arg)
        require(len(refs)==1,"original Airplane template or file binding drift")
        rect=_rect_from_fields(fields,center_key=b"borncenter",corner_key=b"borncorner")
        require(rect is not None,"Airplane birth rectangle absent")
        f=npc_dir/path
        require(sha256(f.read_bytes()).hexdigest()==pin,"original Airplane arg SHA drift")
        raw=merge_file(f)
        route=route_points(exact_field(raw,b"routeto1"))
        require(len(route)==count and route[0]==first and route[-1]==last,"original route identity drift")
        numeric={k.decode():int(exact_field(raw,k)) for k in (b"routenum",b"waittime",b"needstone",b"oneway")}
        require(numeric==dict(routenum=1,waittime=180,needstone=1000,oneway=0),"original Airplane control drift")
        denied=exact_field(raw,b"denieditem")
        require(denied is not None,"original Airplane denieditem absent")
        # Keep raw item list private. Only confirm the previously recorded item.
        import re
        items=[int(v) for v in re.findall(rb"\d+",denied)]
        require(403 in items and 2403 not in items,"original denieditem scope drift")
        optional={k.decode():exact_field(raw,k) is not None for k in
                  (b"needlevel",b"maxlevel",b"allowitem",b"pickupitem",b"delitem",b"seflg",b"reverse",b"WAVE")}
        rows.append(dict(source_floor=first[0],create_path=CREATE,create_sha256=digest,
                         create_ordinal=ordinal,source_rect=list(rect),argument_path=path,
                         argument_sha256=pin,route_point_count=count,first=list(first),last=list(last),
                         route_floor_sequence=[p[0] for i,p in enumerate(route) if i==0 or p[0]!=route[i-1][0]],
                         route_numeric_sha256=sha256(repr(route).encode()).hexdigest(),
                         controls=numeric,denied_item_403_present=True,optional_fields_present=optional))
    return rows


def verify_airplane_approaches(facade,independent,starts,npc_dir):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    topology=facade.coordinator.topology
    rows=source_rows(npc_dir)
    for row in rows:
        first=MapPosition(*row["first"]);last=MapPosition(*row["last"])
        row.update(first_coordinate_canonical=topology.is_valid_position(first),
                   last_coordinate_canonical=topology.is_valid_position(last),
                   attempts=[],status="NO_VERIFIED_SOURCE_SAVE")
        x1,y1,x2,y2=row["source_rect"]
        row["first_inside_create_rect"]=x1<=first.x<=x2 and y1<=first.y<=y2
        # Only attempt movement adjacent to original CREATE geometry, not a
        # made-up teleport or a claim about boarding interaction semantics.
        keys=sorted((key for key,p in starts.items() if p.floor_id==first.floor_id),
                    key=lambda k:(max(abs(starts[k].x-first.x),abs(starts[k].y-first.y)),k))
        if (x2-x1+1)*(y2-y1+1)>64:
            row["status"]="SOURCE_RECT_SCOPE_BOUND";continue
        goals=[MapPosition(first.floor_id,x,y) for x in range(x1-1,x2+2) for y in range(y1-1,y2+2)
               if not (x1<=x<=x2 and y1<=y<=y2)]
        goals=[p for p in goals if topology.is_valid_position(p) and topology.active_warp_at(p) is None]
        for key in keys[:3]:
            state=facade.continue_game(key)
            require(state.player_position==starts[key] and independent.continue_game(key)==state,
                    "Airplane origin receipt drift")
            for p in sorted(goals,key=lambda p:(max(abs(p.x-state.player_position.x),abs(p.y-state.player_position.y)),p.x,p.y))[:8]:
                got,commands,expanded,status,_=planned_walk(facade,state,rect=(p.x,p.y,p.x,p.y))
                row["attempts"].append(dict(origin_save=key,goal=position(p),status=status,
                                            expanded=expanded,actual_commands=len(commands)))
                if got is None:continue
                require(got.player_position==p and got.player_state==state.player_state
                        and got.world_flags==state.world_flags,"Airplane approach state drift")
                slot=f"airplane-6000-approach-{first.floor_id}"
                replay_save(facade,independent,key,commands,got,slot)
                gold=got.player_state.character.fields.get("gold")
                row.update(status="ADJACENT_REACHED",approach=position(p),approach_save=slot,
                           current_gold=gold,nominal_fee_covered=type(gold) is int and gold>=row["controls"]["needstone"],
                           independent_replay_verified=True,independent_disk_reopen_verified=True,
                           payload_verified=True,player_state_preserved=True)
                break
            if row["status"]=="ADJACENT_REACHED":break
        if row["status"]=="NO_VERIFIED_SOURCE_SAVE" and row["attempts"]:row["status"]="APPROACH_NOT_REACHED"
    return dict(schema="stoneage.map-world.airplane-6000-approach.r1",rows=rows,
                adjacent_reached_count=sum(r["status"]=="ADJACENT_REACHED" for r in rows),
                transport_boarded=False,transport_execution_verified=False,fee_deducted=False,
                native_execution=False,new_active_edges=0,newly_verified_floor_ids=[])
