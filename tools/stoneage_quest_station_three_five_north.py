"""North-side 3/5 route, source grids plus actual isolated modern movement.

The sole starting position substitution is the north neighbor of the original
guard. Neither direction may traverse its cell. This is not evidence that a
birth character can clear the guard; it measures the remaining ordinary route.
"""
from dataclasses import replace
from pathlib import Path

from tools import stoneage_quest_request_lab as chain
from tools import stoneage_quest_request_villages as villages
from tools import stoneage_quest_request_postfare as path
from tools import stoneage_quest_request_walk as walk
from tools import stoneage_quest_two_station_walk as shared
from tools import stoneage_quest_station_three_five as guard
from tools.stoneage_quest_exchange_probe import digest

NORTH = (100, 472, 296)
STATION = villages.STANDS[0]
FORWARD, BACK = 908, 911


def segments(edges):
    a, b = edges[FORWARD], edges[BACK]
    shared.require(not a.condition and not b.condition and a.source[0] == b.destination[0] == NORTH[0]
                   and a.destination[0] == b.source[0] == STATION[0],
                   "different north-side ordinary gates")
    rows = ((NORTH, a.source), (a.destination, STATION),
            (STATION, b.source), (b.destination, NORTH))
    shared.require(all(p[0] == q[0] and p != q and guard.GUARD not in (p,q)
                       for p,q in rows), "different endpoints")
    return rows


def _measure(grids, pair, diagonal):
    a,b = pair
    g = grids[a[0]]
    start,end = a[1:],b[1:]
    shared.require(g.free(start) and g.point(end), "unwalkable north-side endpoint")
    # A terminal ordinary trigger is already reserved; a normal standing
    # endpoint is reserved only for the duration of the route finder.
    reserve = end not in g.blocked
    if reserve:
        shared.require(b in (NORTH,STATION) and g.free(end), "unexpected endpoint")
        g.blocked.add(end)
    else:
        shared.require(b not in (NORTH,STATION), "occupied standing endpoint")
    try:
        moves = path._find(g,start,end,diagonal)
    finally:
        if reserve:
            g.blocked.remove(end)
    path._replay(g,start,end,moves,diagonal)
    return dict(steps=len(moves), sha256=digest([pair,diagonal,moves]))


def source_check(root):
    rows, blocked, edges = villages._scope()
    villages._originals(root,rows,edges)
    profile = path.parse_mapset_collision_profile((root/"data/map/mapset.txt").read_bytes())
    shared.require(profile.payload_sha256 == walk.MAPSET and guard.GUARD in blocked
                   and NORTH not in blocked and STATION not in blocked,
                   "different source collision or guard occupancy")
    grids = {f:path._Grid(root,f,profile.images,blocked,spec=villages.MAPS[f]) for f in (100,1400)}
    result = []
    for pair in segments(edges):
        result.append(dict(start=list(pair[0]), end=list(pair[1]),
                           diagonal=_measure(grids,pair,True),
                           cardinal=_measure(grids,pair,False)))
    return dict(ordinary_placements=[FORWARD,BACK], rows=result,
                guard_cell_excluded=True, original_grid_rechecked=True,
                native_guard_clearance_verified=False)


def verify(app,facade,pack,workspace,npc):
    shared._disposable_only(app,facade,workspace)
    root = Path(npc).resolve().parent.parent
    static = source_check(root)
    site = chain._chain()[0].site
    shared.require((site.floor,site.x+1,site.y)==STATION, "different first station")
    cat = guard.frozen_catalogue()
    link, = [r for r in cat["source_creation_references"]
             if (r["create_source_path"],r["create_brace_ordinal"])==site.key]
    sections = {0:tuple((b["script_block_ordinal"]+1,b["raw_type"],b["source_type_line"])
                       for b in cat["source_event_blocks"] if b["script_path"]==link["original_script_path"])}
    stands = {0:(STATION,"z")}
    speaker = (site.floor,site.x,site.y)
    exclusions = (speaker,guard.GUARD)
    pos = shared.MapPosition(*guard.GUARD)
    reg = facade.coordinator.occupancy_registry
    occupants = tuple(reg.query(pos).objects)
    shared.require(occupants and facade.coordinator.topology.active_warp_at(pos) is None,
                   "guard missing or unexpectedly a warp")
    primary = facade.save_revision(shared.SAVE_KEY)
    birth = facade.new_game(1)
    start = replace(birth,player_position=shared.MapPosition(*NORTH))
    before = shared.encode(start)
    out, lengths = shared.walk_route(facade,start,(FORWARD,),STATION,exclusions)
    shared._visit(app,facade,pack,out,0,site,stands=stands,sections=sections[0])
    slot = "quest-three-five-north-station"
    out = shared.readback(facade,slot,out)
    saved = facade.save_revision(slot)
    shared._visit(app,facade,pack,out,0,site,stands=stands,sections=sections[0])
    back, reverse = shared.walk_route(facade,out,(BACK,),NORTH,exclusions)
    back = shared.readback(facade,"quest-three-five-north-return",back)
    shared.require(shared.encode(start)==before==shared.encode(back)
                   and facade.save_revision(shared.SAVE_KEY)==primary
                   and facade.save_revision(slot)==saved
                   and tuple(reg.query(pos).objects)==occupants,
                   "north-side route changed state or guard occupancy")
    return dict(source=static, modern_out_steps=lengths, modern_return_steps=reverse,
                total_modern_steps=sum(lengths)+sum(reverse), readonly_station_contacts=2,
                temporary_readbacks=2, north_position_substitutions=1,
                natural_birth_to_north=False, native_guard_clearance_verified=False,
                battle_run=False, guard_removed=False, user_save_modified=False)
