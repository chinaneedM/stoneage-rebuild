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
    return dict(floor=floor, xy=list(xy), create_ordinal=ordinal, script=script, script_sha256=digest)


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
        rows.append(dict(floor=floor, ticket=item, issuer=issuer, gate=gate, return_gate=back,
                         target=[110,37,y], return_target=[floor,13,13]))
    return rows


def position(p):
    return [p.floor_id,p.x,p.y]


def verify_chatroom_approaches(facade, independent, starts, npc_dir, *, planner=None, replayer=None):
    """Use existing verified arrival saves. Only walking, never a dialogue.
    
    A one-cell rectangle is a geometric observation, not native talk range.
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
        row = dict(**source, issuer_attempts=[], gate_attempt=None, status="NO_VERIFIED_FLOOR_SAVE")
        rows.append(row)
        def approach(key, expected, point, name):
            start = facade.continue_game(key)
            require(start.player_position == expected and independent.continue_game(key) == start,
                    "chatroom verified origin drift")
            px,py = point
            got, commands, expanded, status, _ = planner(
                facade,start,rect=(px-1,py-1,px+1,py+1),limit=32768)
            result = dict(origin_save=key, origin=position(expected), status=status,
                          expanded=expanded, actual_commands=len(commands))
            if got is None:
                require(not commands and status != "REACHED_SOURCE_RECT","chatroom false approach")
                return result, None
            p = got.player_position
            require(status == "REACHED_SOURCE_RECT" and p.floor_id == floor
                    and max(abs(p.x-px),abs(p.y-py)) <= 1,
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
            if p is None:
                continue
            gate_result,_ = approach(issue_result["destination_save"],p,gate["xy"],"gate")
            row["gate_attempt"] = gate_result
            row["status"] = ("BOTH_POSITIONS_REACHED" if gate_result["status"] == "REACHED_SOURCE_RECT"
                             else "GATE_NOT_REACHED")
            break
    return dict(schema="stoneage.map-world.chatroom-approach.r1",rows=rows,
                reached_both_count=sum(r["status"] == "BOTH_POSITIONS_REACHED" for r in rows),
                ticket_issued=False, dialogue_dispatched=False, new_active_edges=0,
                new_verified_floor_ids=[], original_native_talk_range_verified=False)
