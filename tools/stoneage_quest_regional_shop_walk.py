"""What can a new character actually reach for the six keyword exchanges?

One existing, paid reference per character. The bus and target checks use
directed collision only. Never create a character on a transport endpoint.
"""
from collections import deque
from dataclasses import replace
import json
from unittest.mock import patch

from tools import stoneage_quest_exchange_joint_smoke as joint
from tools.stoneage_character_npc_purchase_runtime import quote
from tools.stoneage_character_npc_shop_reference import shop_tag
from tools.stoneage_character_npc_text_reference import can_read
from tools.stoneage_local_runtime_core import encode_local_runtime_session as encode
from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_corridors import adjacent, walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision
from tools.stoneage_map_world_region300_birth_walk import REPORT, payment_approach, verify_charge
from tools.stoneage_map_world_regional_access import bus_endpoints, collision, neighbors
from tools.stoneage_quest_courier_approach import point, require
from tools.stoneage_quest_exchange_station_routes import plan_routes
from tools.stoneage_quest_exchange_supply_check import SHOP
from tools.stoneage_quest_first_counter_walk import readback
from tools.stoneage_quest_station_walk import _frame
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_persistence import encode_persistent_state


PIN = "424630c3f7529eb846c843cb16c6bd5ca689e808"
PAY = ("genout/40npc.create", 1)
TARGET = MapPosition(300, 407, 298)
MERCHANT = MapPosition(30504, 10, 11)
START = MapPosition(300, 394, 340)
END = MapPosition(300, 407, 301)
# Preserve the direction and entrance *within* each cave. A floor-only
# graph incorrectly skips 30510 and drops the character on the wrong side.
SELECT = (2, 11, 30, 31, 34, *range(35, 49), *range(51, 60), 62, 63)


def routes(physical):
    doc = json.loads(pinned(REPORT, PIN))
    crossings = doc["region"]["crossings"]
    excluded = {MapPosition(*v) for v in doc["excluded_cells"]}
    require(len(excluded) == 14 and len(crossings) == 147 and not doc["synthetic_relocation"],
            "regional route record drift")
    forbidden = excluded | {MERCHANT, TARGET, START, END}
    portals = {MapPosition(*r["source"]) for r in physical}
    timed = {MapPosition(*r["source"]) for r in physical if r["timed"]}
    def pairs(seq):
        result = tuple((MapPosition(*p), MapPosition(*q)) for _, p, q in seq)
        require(all(p in portals and p not in forbidden | timed and q not in forbidden | timed
                    for p, q in result) and all(q.floor_id == p.floor_id
                    for (_, q), (p, _) in zip(result, result[1:])), "broken regional passage")
        return result
    births = tuple(pairs(record["outbound"]) for record in doc["loops"])
    approach = pairs([crossings[i] for i in SELECT])
    back = pairs([crossings[66]])
    require(len(births) == 4 and all(len(row) == 4 and row[0][0].floor_id == i*1000+6
            and row[-1][1].floor_id == 40 for i, row in enumerate(births, 1))
            and len(approach) == 30 and approach[23:25] == (
                (MapPosition(30509,10,40), MapPosition(30510,8,32)),
                (MapPosition(30510,46,17), MapPosition(30509,59,26)))
            and approach[0][0].floor_id == 31301 and approach[-1][1] == MapPosition(30504,22,19)
            and back == ((MapPosition(30504,22,19), MapPosition(300,388,337)),),
            "different regional gates")
    return births, approach, back, forbidden | portals


def _travel(facade, state, goals, blocked, landing=None):
    c = facade.coordinator
    graph, origin = c.topology, state.player_position
    require(origin not in (MERCHANT, TARGET, START, END), "not a player approach position")
    require(goals and all(p.floor_id == origin.floor_id and graph.is_valid_position(p) for p in goals),
            "invalid regional destination")
    if landing is not None:
        gate, = goals
        edge = graph.active_warp_at(gate)
        require(edge and edge.active and edge.time_token is None and edge.destination == landing
                and gate != origin, "missing regional crossing")
    else:
        require(all(p not in blocked and graph.active_warp_at(p) is None for p in goals),
                "invalid conversation stop")
    def check(p, q):
        if (q in blocked and q not in goals) or (p in blocked and p != origin):
            return CollisionDecision(False, "excluded regional cell")
        return collision(c, p, q)
    path, status, _ = plan_directed_collision(graph, origin, goals, check, 160000)
    require(status == "PLANNED" and path and path[-1] in goals
            and not blocked.intersection(path[:-1]), f"regional path failed on {origin.floor_id}: {status}")
    original = encode(state)
    reached = walk(facade, state, path)
    require(reached.player_position == (landing or path[-1]) and encode(state) == original
            and encode(replace(reached, player_position=origin)) == original, "regional walk changed state")
    return reached, len(path)


def _legs(facade, state, route, blocked):
    lengths = []
    for source, target in route:
        state, size = _travel(facade, state, {source}, blocked, target)
        lengths.append(size)
    return state, lengths


def _stop(facade, state, point, blocked):
    candidates = neighbors(facade.coordinator.topology, point, blocked)
    return _travel(facade, state, candidates, blocked)


def boundary(facade, origin, blocked):
    """Work backwards from all eight interaction cells, testing p -> q.

    Count ordinary arrivals and bus-side neighbors. This measures terrain
    only. An endpoint or its neighborhood is never a legal player spawn.
    """
    c = facade.coordinator
    graph = c.topology
    require(origin in neighbors(graph, START, blocked), "not a witnessed near-side stop")
    goals = {p for p in adjacent(graph, TARGET) if p not in blocked}
    queue, seen = deque(goals), set(goals)
    while queue:
        q = queue.popleft()
        for p in adjacent(graph, q):
            if p in seen or p in blocked or not collision(c, p, q).allowed:
                continue
            seen.add(p)
            queue.append(p)
        require(len(seen) <= 65536, "regional reverse component changed")
    arrivals = {e.destination for e in graph.legacy_warps if e.active and e.time_token is None
                and e.destination.floor_id == 300}
    def touches(pos):
        if pos in seen:
            return True
        if pos not in blocked:
            return False
        return any(q in seen and collision(c, pos, q).allowed for q in adjacent(graph, pos))
    return dict(goals=len(goals), reverse_cells=len(seen), ordinary_landings=len(arrivals),
                matching_landings=sum(touches(p) for p in arrivals), from_observed_stop=touches(origin),
                near_neighbor_hits=len(seen & neighbors(graph, START, blocked)),
                far_neighbor_hits=len(seen & neighbors(graph, END, blocked)))


def _pay(app, pack, current, blocked):
    facade = app.facade
    path = payment_approach(facade, current, (13,1))
    require(path and not blocked.intersection(path), "protected cell on payment approach")
    before = walk(facade, current, path)
    require(replace(before, player_position=current.player_position) == current, "different payment actor")
    _frame(app, pack, before, PAY, warp=True)
    row = pack.warps[PAY]
    target = (31301,10,104)
    require(app._paid_return_sites() == ((13,1),) and app._bound_paid_return_site(PAY) == (13,1)
            and row["paid_return_target"] == target and row["paid_return_fee"] == 300,
            "different live paid reference")
    raw = encode(before)
    snapshot = encode_persistent_state(before.player_state)
    # The isolated joint desktop has a live NPC canvas but no map renderer.
    app._pending_move = None
    with patch("tools.stoneage_map_world_desktop.messagebox.askyesno", side_effect=[False,True]) as ask, \
            patch.object(app,"render",return_value=True) as draw:
        app._paid_return_dialogue(npc_key=PAY)
        require(ask.call_count==1 and not draw.called and app.session is before and not app.dirty
                and encode(before)==raw and app._pending_move is None, "cancelled paid entry changed actor")
        app._paid_return_dialogue(npc_key=PAY)
        require(ask.call_count==2 and draw.call_count==1 and app.session is not before
                and app.dirty and encode(before)==raw, "missing paid entry")
    verify_charge(before, app.session, snapshot, target, row["paid_return_fee"])
    app._pending_move = None
    return app.session, len(path)


def _stock(app, pack, at):
    """Display the owner's original listing. A price field is not an offer."""
    from tools.stoneage_character_npc_shop_reference import stock_text, show_stock
    p = at.player_position
    raw = encode(at)
    region = app.facade.read_viewport(at, radius=8).request
    rect = region.x1, region.y1, region.x2, region.y2
    row = pack.shops[SHOP]
    require(region.floor_id == p.floor_id == 30504 and (row["floor"],row["x"],row["y"]) == tuple(point(MERCHANT))
            and (abs(p.x-10)+abs(p.y-11))==1 and row["items"][0]["item_id"] == 2708
            and not row["ordinary_offers"] and quote(row,2708) is None, "different material listing")
    app.session, app.ready, app.dirty = at, True, False
    app.frame_receipt = {"local_reference_rectangle":rect}
    app.canvas.delete("all")
    app.npc_visible_keys = set(pack.draw(app.canvas,p,rect,app.size))
    tag = shop_tag(SHOP)
    require(SHOP in app.npc_visible_keys and pack.source_present(SHOP)
            and can_read(row,p,app.npc_visible_keys) and app.canvas.find_withtag(tag)
            and app.canvas.tag_bind(tag,"<Button-1>"), "missing shop interaction")
    visits = []
    def inspect(root, source, *, buy, sell):
        require(source is row, "different shop opened")
        window, text = show_stock(root,source,buy=buy,sell=sell)
        try:
            require(str(text.cget("state"))=="disabled" and text.get("1.0","end-1c")==stock_text(row)
                    and "#2708" in text.get("1.0","end")
                    and not any(str(widget.cget("text")).startswith("购买") for widget in window.winfo_children()
                                if widget.winfo_class()=="TButton"), "unverified shop button or missing item")
            visits.append(True)
        finally:
            window.destroy()
    with patch("tools.stoneage_character_npc_shop_reference.show_stock",side_effect=inspect), \
            patch("tools.stoneage_map_world_desktop.simpledialog.askinteger",return_value=None) as ask:
        app._open_original_shop(SHOP)
        app._buy_original_item(SHOP)
        require(visits == [True] and not ask.called and app.session is at and not app.dirty
                and encode(at)==raw, "ordinary purchase unexpectedly available")


def verify(app, facade, pack, workspace, npc):
    joint._disposable_only(app, facade, workspace)
    require(app.npc_visuals is pack and app.paid_return is None, "different joint application")
    plan = [p for p in joint.plans() if p.keyword]
    require(len(plan)==6 and all(p.site.key==("giiru/event/sink/sink.create",5)
            and (p.site.floor,p.site.x,p.site.y)==tuple(point(TARGET))
            and p.ids in ((2708,),(2708,2708)) for p in plan), "keyword site drift")
    bus = bus_endpoints(npc)
    require(bus["endpoints"] == [point(START),point(END)] and bus["route_point_count"] == 11,
            "transport endpoints changed")
    physical,_ = plan_routes(facade.coordinator.topology)
    births, approach, back, blocked = routes(physical)
    primary = facade.save_revision(SAVE_KEY)
    rows, slots = [], {}
    with patch.object(app,"paid_return",PaidReturnReference.from_original(npc)):
        for home,birth in enumerate(births,1):
            original = facade.new_game(home)
            initial = encode(original)
            require(original.hometown_ordinal == home and not original.world_flags
                    and not original.player_state.inventory and original.player_state.character.fields["gold"]==10_000_000,
                    "different paid-route birth")
            front, lengths = _legs(facade,original,birth,blocked)
            paid, line = _pay(app,pack,front,blocked)
            room, interior = _legs(facade,paid,approach,blocked)
            shop, gap = _stop(facade,room,MERCHANT,blocked)
            slot = f"quest-regional-{home}-stock"
            loaded = readback(facade,slot,shop)
            slots[slot] = facade.save_revision(slot)
            _stock(app,pack,loaded)
            village, exit_steps = _legs(facade,loaded,back,blocked)
            end, final = _stop(facade,village,START,blocked)
            slot = f"quest-regional-{home}-stop"
            saved = readback(facade,slot,end)
            slots[slot] = facade.save_revision(slot)
            result = boundary(facade,saved.player_position,blocked)
            require(result["goals"]==8 and not result["from_observed_stop"] and result["matching_landings"]==0
                    and result["near_neighbor_hits"]==0 and result["far_neighbor_hits"]>0,
                    "review changed approach to keyword site")
            require(encode(replace(saved,player_position=paid.player_position))==encode(paid)
                    and encode(original)==initial, "paid route or original state drift")
            rows.append(dict(home=home, to_payment=sum(lengths)+line, to_listing=sum(interior)+gap,
                             exit_to_stop=sum(exit_steps)+final, merchant_stop=point(shop.player_position),
                             stop=point(end.player_position), balance=saved.player_state.character.fields["gold"],
                             boundary=result))
    require(len(rows)==4 and len(slots)==8 and all(v is not None and facade.save_revision(k)==v
            for k,v in slots.items()) and facade.save_revision(SAVE_KEY)==primary, "regional save drift")
    return dict(rows=rows, paid_entries=len(rows), cancelled_entries=len(rows), fee_each=300,
                visible_listings=len(rows), save_reloads=len(slots), purchases=0, position_substitutions=0,
                transport_rides=0, keyword_handovers=0, synthetic_modal_responses=True, map_render_mocked=True)
