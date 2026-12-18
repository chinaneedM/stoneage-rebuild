"""Four hash-qualified level-one free WarpMan reference routes.

Explicit reconstruction, not native NPC execution. No general teleport,
level/flag injection, money mutation, or change to the frozen coordinator.
"""
from dataclasses import dataclass,replace
from hashlib import sha256
from tools.stoneage_map_world_chatroom_approach import source_binding,require
from tools.stoneage_transport_usage_probe import iter_blocks
from tools.stoneage_singleplayer_domain import MapPosition

PINS=(
    (100, 412, 339, 10601, 28, 49, "genout/wpm_100_412_339", "3c8d9b42403ce284b3b39bac097129e420ec8bfe11eac13096be3f45c7dd92ea", "genout/nevent_03.create", "a949036b3b3080591378a67e08a7c82330158020c3be48d6188a84657c6c4c59", 8),
    (10918, 10, 23, 10919, 17, 14, "genout/wpm_10918_10_23", "c9d12398735bad760bd227a6f584d378975ee2c3736687ef2a04b01145c5f593", "genout/10900npc.create", "9a1213a1eeed372fd4d9d913f219b0f0a172588341b85aab06da7cc6651dc87b", 14),
    (1400, 100, 97, 10402, 25, 19, "genout/wpm_1400_100_97", "609bdcb58817537497cbd931fa64aac26f28cc63791145a6dede5eedd99065a7", "genout/1400npc_m.create", "c166b059a1d5d293f24ca950bc1cb3b9f88b68fef38211c5c0b1bce128f0ae15", 12),
    (20710, 6, 3, 20711, 4, 3, "genout/wpm_20710_6_3", "463561958e7f648c8e4055ffc4b4b49d8eb69436a0da976f9891807b945f749c", "genout/20700npc.create", "a7bfcfc57d866f887c512129f712f8382d113131d405da794fb5ed7ff73fd2ae", 12),
)
KEYS={b"WARP",b"FREE",b"MONEY",b"FreeMsg",b"PayMsg",b"PartyMsg",b"MoneyMsg"}


def plain_fields(data,target):
    """Parse original lines, not a lossy split on Big5 bytes or pipe."""
    out={}
    for line in data.splitlines():
        if not line.strip():continue
        k,sep,v=line.partition(b":")
        require(sep and k in KEYS and k not in out,"unexpected original field")
        require(bool(v.strip()),"empty original field")
        out[k]=v
    require(out.get(b"WARP")==",".join(map(str,target)).encode()
            and out.get(b"FREE")==b"LV>0" and out.get(b"MONEY")==b"-1"
            and b"FreeMsg" in out,"free level source drift")
    require(not any(b"%" in v for k,v in out.items() if k.endswith(b"Msg")),
            "uninterpreted original message format")
    return tuple(sorted(k.decode("ascii") for k in out))


@dataclass(frozen=True)
class FreeLevelReference:
    qualified: tuple

    @classmethod
    def from_original(cls,npc_dir):
        for s,x,y,t,tx,ty,script,digest,create,create_hash,ordinal in PINS:
            p=npc_dir/create
            require(sha256(p.read_bytes()).hexdigest()==create_hash,"free level create SHA")
            binding=source_binding(npc_dir,list(iter_blocks(p)),ordinal,s,(x,y),script,digest,"npcgen_warpman")
            require(binding["direction"]==6,"free level source facing")
            plain_fields((npc_dir/script).read_bytes(),(t,tx,ty))
        return cls(tuple(p[0] for p in PINS))

    def dispatch(self,facade,session,source,*,facing,confirmed):
        # Existing facade validates both current and target payload.
        facade.read_viewport(session,radius=1)
        pin=next((p for p in PINS if p[0]==source),None)
        if pin is None or source not in self.qualified or session.world_profile!="recovered25":
            return None,"UNQUALIFIED_SOURCE"
        s,x,y,t,tx,ty,*_=pin
        if session.player_position not in (MapPosition(s,x-1,y),MapPosition(s,x-2,y)) or facing!=(1,0):
            return None,"POSITION_OR_FACING_REQUIRED"
        if confirmed is not True:return None,"CONFIRMATION_REQUIRED"
        character=session.player_state.character
        level=None if character is None else character.fields.get("level")
        if type(level) is not int or level<1:return None,"LEVEL_REQUIRED"
        candidate=replace(session,player_position=MapPosition(t,tx,ty))
        facade.read_viewport(candidate,radius=1)
        return candidate,"REFERENCE_COMPLETE"


def verify_free_level_routes(facade,independent,starts,npc_dir):
    from tools.stoneage_map_world_priority_ingress_walk import planned_walk,replay_save
    left=FreeLevelReference.from_original(npc_dir)
    right=FreeLevelReference.from_original(npc_dir)
    rows=[]
    for s,x,y,t,tx,ty,*_ in PINS:
        row=dict(source=s,target=t,attempts=[],status="NO_VERIFIED_SOURCE")
        rows.append(row)
        keys=sorted((k for k,p in starts.items() if p.floor_id==s),
                    key=lambda k:(max(abs(starts[k].x-x),abs(starts[k].y-y)),k))
        for key in keys:
            for distance in (1,2):
                start=facade.continue_game(key)
                require(start.player_position==starts[key] and independent.continue_game(key)==start,
                        "free level verified seed drift")
                got,commands,expanded,status,_=planned_walk(facade,start,rect=(x-distance,y,x-distance,y))
                row["attempts"].append(dict(origin=key,distance=distance,expanded=expanded,
                                            commands=len(commands),status=status))
                if got is None:continue
                approach=f"free-level-reference-{s}-approach"
                replay_save(facade,independent,key,commands,got,approach)
                require(got.player_position==MapPosition(s,x-distance,y)
                        and got.player_state==start.player_state and got.world_flags==start.world_flags,
                        "free level walk changed state")
                require(left.dispatch(facade,got,s,facing=(1,0),confirmed=False)[0] is None,
                        "unconfirmed free level reference admitted")
                require(left.dispatch(facade,got,s,facing=(-1,0),confirmed=True)[0] is None,
                        "wrong facing free level reference admitted")
                a,reason=left.dispatch(facade,got,s,facing=(1,0),confirmed=True)
                b,other=right.dispatch(independent,independent.continue_game(approach),s,facing=(1,0),confirmed=True)
                require(a is not None and a==b and reason==other=="REFERENCE_COMPLETE","independent reference drift")
                require(a.player_position==MapPosition(t,tx,ty) and a.player_state==got.player_state
                        and a.world_flags==got.world_flags,"free level reference mutation")
                require(facade.read_viewport(a,radius=1)==independent.read_viewport(b,radius=1),
                        "free level arrival payload drift")
                dest=f"free-level-reference-{s}-{t}"
                facade.save_game(dest,a)
                require(independent.continue_game(dest)==a,"free level arrival reopen drift")
                row.update(status="REACHED_REFERENCE",arrival=[t,tx,ty],arrival_save=dest,
                           independent_replay=True,independent_disk_reopen=True,payload_verified=True,
                           persistent_player_and_flags_preserved=True)
                break
            if row["status"]=="REACHED_REFERENCE":break
        if row["status"]!="REACHED_REFERENCE" and row["attempts"]:row["status"]="APPROACH_NOT_REACHED"
    return dict(schema="stoneage.map-world.free-level-reference.r1",rows=rows,
                new_reference_arrival_floor_ids=sorted(r["target"] for r in rows if r["status"]=="REACHED_REFERENCE"),
                native_execution=False,desktop_enabled=False,negative_money_native_semantics_verified=False)


FREE_LEVEL_CHILDREN=frozenset((10403,10404,10405,10406,10407,10408,10602,10603,10604,10605,20712))


def verified_seed_positions(report):
    """Validate receipt scope; never invent a missing arrival."""
    expected={p[3]:(p[0],p[4],p[5]) for p in PINS}
    rows=report["rows"]
    require(len(rows)==len(expected) and {r["target"] for r in rows}==set(expected),
            "free level receipt scope drift")
    seeds={}
    for row in rows:
        target=row["target"]
        source,x,y=expected[target]
        require(row["source"]==source,"free level source identity drift")
        if row["status"]!="REACHED_REFERENCE":continue
        require(all(row.get(k) is True for k in ("independent_disk_reopen","independent_replay",
                    "payload_verified","persistent_player_and_flags_preserved")),
                "free level seed lacks verification")
        require(row["arrival"]==[target,x,y] and
                row["arrival_save"]==f"free-level-reference-{source}-{target}",
                "free level seed identity drift")
        seeds[row["arrival_save"]]=MapPosition(target,x,y)
    require(sorted(p.floor_id for p in seeds.values())==report["new_reference_arrival_floor_ids"],
            "free level arrival inventory drift")
    return seeds


def expand_free_level_arrivals(facade,independent,report,ordinary_origins):
    """Ordinary canonical moves only, seeded with actual independent arrivals."""
    from tools.stoneage_map_world_priority_ingress_walk import expand_priority_arrivals,ordinary_reachable
    seeds=verified_seed_positions(report)
    ordinary=ordinary_reachable(facade.coordinator.topology,ordinary_origins)
    initial={p.floor_id for p in seeds.values()}
    potential=ordinary_reachable(facade.coordinator.topology,initial)-ordinary-initial
    require(not initial&ordinary and potential<=FREE_LEVEL_CHILDREN,
            "free level child graph scope drift")
    if len(seeds)==len(PINS):
        require(potential==FREE_LEVEL_CHILDREN,"free level full child graph drift")
    result=expand_priority_arrivals(facade,independent,seeds,ordinary_origins,max_attempts=32)
    require(set(result["graph_additional_candidate_floor_ids"])==potential and
            set(result["newly_verified_floor_ids"])<=potential,"free level expansion scope drift")
    return dict(**result,reference_seed=True,native_execution=False,desktop_enabled=False,
                total_reference_arrival_floor_ids=sorted(initial|set(result["newly_verified_floor_ids"])))
