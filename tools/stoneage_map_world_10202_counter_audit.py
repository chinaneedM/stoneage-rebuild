"""Audit the existing map counter and 10202 prerequisites at walked save points.

No grants, offers submitted, configuration changes, scripted warp or NPC creation.
Keep source placement, live occupancy and a visible offer as separate witnesses.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_item05_shop_stock import STOCK
from tools.stoneage_map_world_10202_access import source_bytes
from tools.stoneage_map_world_10202_roundtrips import (
    LOCAL, ROOT, Journey, MapPosition, exclusion_mask, load_initial_stone,
    pinned, plan, position_row, require, run,
)
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, arguments, digest
from tools.stoneage_map_world_shop import DIRECTION, SHOP, load_first_shop
from tools.stoneage_map_world_shop_entry_smoke import ENTRY, route
from tools.stoneage_map_world_start import desktop_sources, make_facade
from tools.stoneage_scene14_room_shop import IDS

REPORT = ROOT / "STONEAGE-MAP-WORLD-10202-COUNTER-AUDIT-R3-20261222.json"


def category(floor, location, duplicate, loaded, represented, matches):
    if len(location) != 4 or location[:2] != location[2:]:
        return "non_point"
    if duplicate:
        return "repeated_cell"
    if floor not in loaded:
        return "outside_maps"
    if floor not in represented:
        return "no_initial_placements_on_floor"
    if matches != 1:
        return "no_unique_shop_seed"
    return "single_matching_shop_seed"


def coverage(npc, facade):
    """Join only non-custom, unambiguous single cells to the frozen initial manifest."""
    rows = pinned(STOCK, "3bde3b7df43725f28cdac355823667a0ba87e9b1")["npcgen_shop_creation_rows"]
    manifest = facade.coordinator.stack.npc_initial_occupancy
    represented = {r.floor_id for r in manifest.projection.intents}
    loaded = facade.coordinator.topology.maps.keys()
    shops = Counter(r.position for r in manifest.seedable_rows if r.functionset == "ItemShop")
    require(len(rows) == 191, "source placement count")
    files = {}
    cells = []
    for row in rows:
        for key, pin in (("create_path", "create_full_sha256"), ("argument_path", "argument_sha256")):
            path, expected = row[key], row[pin]
            if path not in files:
                source_bytes(npc, path, expected)
                files[path] = expected
            require(files[path] == expected, "inconsistent source pin")
        cells.append((row["source_floorid_raw"], tuple(map(int, row["source_location_raw"].split(",")))))
    multiplicity = Counter(cells)
    groups = defaultdict(list)
    for index, (floor, loc) in enumerate(cells):
        if rows[index]["create_path"].startswith("my/"):
            kind = "excluded_custom"
        else:
            kind = category(floor, loc, multiplicity[floor, loc] > 1, loaded, represented,
                            shops[MapPosition(floor, *loc[:2])])
        groups[kind].append(index)
    return dict(checked_files=len(files), rows=len(rows), floors=len({f for f, _ in cells}),
                groups=dict(sorted(groups.items())),
                floors_without_placements=sorted({cells[n][0]
                    for n in groups.get("no_initial_placements_on_floor", [])}))


def observe(facade, session, shop, site):
    p = session.player_position
    req = facade.read_viewport(session, radius=8).request
    box = req.x1, req.y1, req.x2, req.y2
    require(p.floor_id == site.floor_id == req.floor_id and req.x1 <= site.x <= req.x2
            and req.y1 <= site.y <= req.y2 and 1 <= max(abs(p.x-site.x), abs(p.y-site.y)) <= 2,
            "site outside walked inspection")
    manifest = facade.coordinator.stack.npc_initial_occupancy
    seeds = [s for s in manifest.seedable_rows if s.position == site]
    live = tuple(facade.coordinator.occupancy_registry.query(site).objects)
    require(len(seeds) == len(live) and
            all(any(o.object_id == s.object_id and o.provenance == s.provenance
                    and o.position == s.position and o.overable == s.overable for o in live)
                for s in seeds), "initial and current occupancy differ")
    counts = []
    for direction in DIRECTION:
        offers = shop.rows_at(facade, session, box, direction)
        require(not offers or [v[0] for v in offers] == IDS, "unverified stock")
        require(shop.detail_at(facade, session, box, direction, 2422) is None,
                "review newly available 2422")
        counts.append(len(offers))
    fields = session.player_state.character.fields
    return dict(birth=session.hometown_ordinal, site=position_row(site), standing=position_row(p),
                live=[[s.placement_id, s.functionset] for s in seeds],
                counter_visible=shop.visible(facade, session, box), offers_by_direction=counts,
                level=fields["level"], inventory_count=len(session.player_state.inventory),
                has_2422_detail=False)


def control(args, first, second, record):
    """Walk a fresh character to the one currently bound desktop counter."""
    trip = Journey((first, None), (second, None), 1, load_initial_stone(args.setup))
    held, _, _ = exclusion_mask(args.npc_dir)
    goals = [e.source for e in trip.graph.legacy_warps if e.active and e.time_token is None
             and e.source.floor_id == 1006 and e.destination.floor_id == 1000
             and e.source not in held and e.destination not in held]
    path, _, _ = plan(first, trip.current, goals, held)
    require(path and path[-1] in goals, "control village entrance")
    trip.move(path, held)
    for options in (dict(warps=ENTRY), dict(near=SHOP)):
        end, path, _ = route(first, trip.current, **options)
        trip.move(path, held)
        require(end == trip.current, "control walk mismatch")
    record(trip, SHOP)
    return dict(steps=len(trip.steps), checkpoints=trip.checkpoints,
                command_sha256=digest([position_row(p) for p in trip.steps]))


def audit(args, first, second, shop):
    visits = []

    def record(trip, site):
        before = trip.start.player_state
        one = observe(first, trip.current, shop, site)
        other = observe(second, trip.replay, shop, site)
        require(one == other and trip.current == trip.replay and trip.current.player_state == before
                and trip.current.world_flags == trip.start.world_flags, "reopened stop mismatch")
        visits.append(one)

    baseline = control(args, first, second, record)
    walked = run(args, first, second, on_stop=record)
    prior = pinned(LOCAL, "e1f3b20851ea8777e414b7bfb36a367892178cb4")
    require(prior == dict(runtime_sha256=INPUT_DIGEST, maps=826, warps=2724, result=walked),
            "four independent route results changed")
    return dict(schema="stoneage.map-world.10202-counter.r1", control=baseline,
                observations=visits, placement_scope=coverage(args.npc_dir, first),
                stock_source=shop.source, purchase_attempted=False, gates_activated=False,
                new_active_edges=0, original_ui_verified=False)


def check(result):
    """Reject both lost positive controls and unexpected eligibility on the route."""
    require(not result["purchase_attempted"] and not result["gates_activated"]
            and not result["original_ui_verified"] and result["new_active_edges"] == 0,
            "scope drift")
    visits = result["observations"]
    one = (1100, 86, 107)
    two = (4000, 99, 85)
    upper, lower, level = ((10202, 22, 28), (10202, 22, 32), (10202, 31, 13))
    first = (1001, 17, 13)
    expected = [(1, first)] + [(b, site) for b in range(1, 5)
                              for site in ((one, upper, level) if b <= 2 else (two, lower))]
    require([(row["birth"], tuple(row["site"])) for row in visits] == expected,
            "birth or control coverage")
    seeds = {first: [[2613, "ItemShop"]], one: [[2643, "ItemShop"]], two: [],
             upper: [[780, "WarpMan"]], lower: [[781, "WarpMan"]], level: [[1748, "WarpMan"]]}
    for row in visits:
        site = tuple(row["site"])
        nearby = [0]*8
        if site == first:
            nearby[2] = 17
        require(row["live"] == seeds[site] and row["offers_by_direction"] == nearby
                and row["counter_visible"] == (site == first) and not row["has_2422_detail"],
                "counter, offer or occupant changed")
        require(row["level"] == 1 and row["inventory_count"] == 0, "player prerequisite drift")
    scope = result["placement_scope"]
    groups = scope["groups"]
    require(scope["rows"] == 191 and scope["floors"] == 101 and scope["checked_files"] == 205
            and sorted(n for ids in groups.values() for n in ids) == list(range(191)),
            "incomplete placement partition")
    require({58, 68} <= set(groups["single_matching_shop_seed"])
            and 134 in groups["no_initial_placements_on_floor"], "target placement classes")


def accepted():
    return pinned(REPORT, "2dc5f96fb3869bb03a33c2c3a8dfae3d159512da")


def expanded(args, first, second):
    shop = load_first_shop(args.npc_dir, args.client_dat_dir)
    current = audit(args, first, second, shop)
    check(current)
    prior = accepted()
    check(prior)
    # The full PC input may include the item table. R3 loads only the verified index.
    # A map newly present on the expanded stack does not gain initial placements.
    scope = current["placement_scope"]
    expected = json.loads(json.dumps(prior["placement_scope"]))
    if 130 in first.coordinator.topology.maps:
        groups = expected["groups"]
        missing = groups.pop("outside_maps")
        require(missing == list(range(22, 31)), "floor 130 group drift")
        groups["no_initial_placements_on_floor"] = sorted(groups["no_initial_placements_on_floor"] + missing)
        expected["floors_without_placements"] = sorted(expected["floors_without_placements"] + [130])
    require(scope == expected and shop.source in ("ITEMSET", "INDEX_ONLY")
            and current == dict(prior, placement_scope=scope, stock_source=shop.source),
            "unexpected desktop differences")
    print(json.dumps(dict(schema="stoneage.map-world.10202-counter-expanded.r1",
                          stock_source=shop.source, floor130=130 in first.coordinator.topology.maps,
                          groups={k:len(v) for k,v in scope["groups"].items()},
                          matching_stops=len(current["observations"]), new_active_edges=0), sort_keys=True))


def local(runtime):
    with TemporaryDirectory(prefix="map-counter-") as tmp:
        args = arguments(runtime, Path(tmp))
        args.shop_preview = None
        first, _, shop, _ = desktop_sources(args)
        second = make_facade(args)
        graph = first.coordinator.topology
        require((len(graph.maps), len(graph.legacy_warps)) == (826, 2724), "default scope")
        return audit(args, first, second, shop)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    opt = parser.parse_args()
    result = local(opt.runtime)
    check(result)
    if opt.check:
        require(accepted() == result, "counter result drift")
    else:
        print(json.dumps(result, sort_keys=True))
