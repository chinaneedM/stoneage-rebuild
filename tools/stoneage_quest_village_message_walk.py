"""Walk five village visits in the isolated Linux desktop, then reread each note from its save."""
from dataclasses import replace

from tools import stoneage_quest_exchange_joint_smoke as joint
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_regional_shop_walk import _travel
from tools.stoneage_quest_station_walk import _frame, plan_routes
from tools.stoneage_singleplayer_domain import MapPosition


PORU = ("poru/samugiru_grandfather.create", 0)
NEWBIE = "sa60/newbie/newbie.create"
# Birth, exact house exit, actual landing. An arrival on a return portal
# permits stepping off that cell, never a free reverse crossing.
HOMES = (
    ((1006, 15, 22), (1006, 10, 20), (1000, 98, 44)),
    ((2006, 20, 16), (2006, 20, 21), (2000, 56, 48)),
    ((3006, 21, 16), (3006, 20, 21), (3000, 90, 60)),
    ((4006, 14, 20), (4006, 10, 20), (4000, 80, 90)),
)
# These lengths are observations for comparison, not pathfinding instructions.
VISITS = (
    (1, PORU, (), (1000, 72, 48), (1000, 72, 49), (5, 28)),
    (1, (NEWBIE, 4), ((1000, 69, 72), (1003, 16, 21)), (1003, 19, 15), (1003, 19, 16), (5, 43, 6)),
    (2, (NEWBIE, 5), ((2000, 75, 57), (2003, 10, 15)), (2003, 11, 12), (2003, 11, 13), (5, 22, 3)),
    (3, (NEWBIE, 6), ((3000, 77, 91), (3003, 15, 21)), (3003, 16, 19), (3003, 16, 20), (5, 36, 1)),
    (4, (NEWBIE, 7), ((4000, 99, 72), (4003, 10, 15)), (4003, 14, 17), (4003, 14, 16), (4, 68, 4)),
)


def _read(app, pack, state, key, site):
    raw = encode(state)
    _frame(app, pack, state, key)
    row = pack.exchanges[key]
    require((row["floor"], row["x"], row["y"]) == site and pack.source_present(key),
            "different village note actor")
    joint.inspect_village_note(app, pack, state, key)
    require(app.session is state and not app.dirty and encode(state) == raw, "village note changed state")


def verify(app, facade, pack, workspace):
    joint._disposable_only(app, facade, workspace)
    keys = {key for _, key, *_ in VISITS}
    require(app.npc_visuals is pack and set(pack.quest_exchange_transactions.village_notes) == keys,
            "expected five village note bindings")
    primary = facade.save_revision(SAVE_KEY)
    physical, _ = plan_routes(facade.coordinator.topology)
    protected = {MapPosition(*r["source"]) for r in physical if r["timed"]}
    protected.update(MapPosition(*site) for _, _, _, site, _, _ in VISITS)
    protected.add(MapPosition(1000, 71, 48))
    blocked = protected | {MapPosition(*r["source"]) for r in physical}
    rows, revisions = [], {}
    for home, key, room, site, stop, observed in VISITS:
        birth, gate, landing = HOMES[home-1]
        start = facade.new_game(home)
        raw = encode(start)
        require(start.hometown_ordinal == home and start.player_position == MapPosition(*birth)
                and not start.player_state.inventory and not start.world_flags
                and start.player_state.character.fields["gold"] == 10_000_000, "changed village birth")
        route = [(gate, landing)]
        if room:
            route.append(room)
        at, lengths = start, []
        for source, target in route:
            p, q = MapPosition(*source), MapPosition(*target)
            require(p in blocked and p not in protected and q not in protected, "protected village entrance")
            at, n = _travel(facade, at, {p}, blocked, q)
            lengths.append(n)
        at, steps = _travel(facade, at, {MapPosition(*stop)}, blocked)
        require(at.player_position == MapPosition(*stop) and stop[0] == site[0]
                and abs(stop[1]-site[1])+abs(stop[2]-site[2]) == 1
                and encode(replace(at, player_position=start.player_position)) == raw,
                "village approach drift")
        _read(app, pack, at, key, site)
        slot = f"village-note-{home}-{key[1]}"
        saved = readback(facade, slot, at)
        revisions[slot] = facade.save_revision(slot)
        _read(app, pack, saved, key, site)
        require(encode(start) == raw and encode(saved) == encode(at), "village note or original actor drift")
        rows.append(dict(birth=home, start=point(start.player_position), gates=[list(p) for p, _ in route],
                         landings=[list(q) for _, q in route], arrival_steps=lengths, site=list(site),
                         stop=point(saved.player_position), steps=steps, step_counts_match=(*lengths, steps) == observed))
    require(len(revisions) == 5 and all(v is not None and facade.save_revision(k) == v for k, v in revisions.items())
            and facade.save_revision(SAVE_KEY) == primary, "village note save drift")
    return dict(rows=rows, views=2*len(rows), reloads=len(revisions), sites=len(keys), births=4,
                charged=0, accepted=0, rewards=0, actor_changes=0, position_substitutions=0, native_replies=False)
