"""Witness both mine note visits without injecting any position or actor data."""
from dataclasses import replace

from tools import stoneage_quest_exchange_joint_smoke as joint
from tools import stoneage_quest_mine_messages as notes
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_preserved_corridors import walk
from tools.stoneage_map_world_priority_ingress_walk import planned_walk
from tools.stoneage_quest_courier_approach import point,require
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_station_walk import _frame, _legs, plan_routes
from tools.stoneage_singleplayer_domain import MapPosition


def _read(app, pack, state, key):
    _frame(app, pack, state, key)
    joint.inspect_mine_note(app,pack,state,key)


def verify(app,facade,pack,workspace):
    joint._disposable_only(app,facade,workspace)
    require(app.npc_visuals is pack and set(pack.quest_exchange_transactions.mine_notes)=={notes.DESK,notes.WORKER},
            "both notes must be bound")
    primary = facade.save_revision(SAVE_KEY)
    physical, _ = plan_routes(facade.coordinator.topology)
    excluded = {MapPosition(*r["source"]) for r in physical if r["source"][0]==1212}
    excluded.update(MapPosition(*s.site) for s in notes.SOURCES)
    rows = []
    for home in (1,2):
        start = facade.new_game(home)
        raw = encode(start)
        require(not start.player_state.inventory and not start.world_flags
                and start.player_state.character.fields["gold"]==10_000_000, "changed start")
        state, lengths = _legs(facade,start,(home*1000,100,10101,10102,10103,1200,1212),physical)
        require(state.player_position==MapPosition(1212,10,15), "different 1212 entry")
        for k, (key,x,y) in enumerate(((notes.DESK,15,15),(notes.WORKER,11,5))):
            arrived, path, _, status, _ = planned_walk(facade,state,rect=(x,y,x,y))
            require(status=="REACHED_SOURCE_RECT" and path and not excluded.intersection(path)
                    and arrived.player_position==MapPosition(1212,x,y) and walk(facade,state,path)==arrived
                    and encode(replace(arrived,player_position=start.player_position))==raw,
                    "different mine note approach")
            _read(app,pack,arrived,key)
            slot = f"mine-note-{home}-{k}"
            state = readback(facade,slot,arrived)
            revision = facade.save_revision(slot)
            _read(app,pack,state,key)
            require(revision is not None and facade.save_revision(slot)==revision
                    and encode(start)==raw, "note changed save or birth")
            rows.append(dict(birth=home,stop=point(state.player_position),steps=len(path),
                             arrival_steps=lengths if not k else []))
    require(facade.save_revision(SAVE_KEY)==primary, "mine notes changed primary save")
    return dict(rows=rows, views=2*len(rows), reloads=len(rows), source_notes=2, charged=0, accepted=0,
                rewards=0, actor_changes=0, position_substitutions=0, native_replies=False)
