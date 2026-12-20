"""Screen candidate map crossings omitted by the four transport families.

Coordinates in NPCEnemy arguments are not ordinary exits. Only check local
directed approaches on each side. No enemy action or quest is dispatched.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_collision_model import ordinary_step_allowed
from tools.stoneage_map_world_event40_access import (
    ENEMIES, INPUT_SHA, adjacent, catalog_join, serialize, verify_argument, with_inputs,
)
from tools.stoneage_map_world_conditional_components import closure, portal_steps
from tools.stoneage_map_world_gate_facing_replay import ROOT, pinned
from tools.stoneage_map_world_gate_prerequisites import STEPS, distances, require
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_npcenemy_usage_probe import merge_arg_file
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_transport_usage_probe import iter_blocks

RECEIPT = ROOT / "STONEAGE-MAP-WORLD-ENEMY-FRONTIER-20261220.json"
KING = "king/event69_alpha.create"
STACK = ROOT / "STONEAGE-MAP-WORLD-1067-STACK-CI-20261219.json"
CLASSIC = ROOT / "STONEAGE-MAP-WORLD-CLASSIC-FRONTIER-SOURCE-BINDINGS-CI-20261220.json"
TWENTY = ROOT / "STONEAGE-MAP-WORLD-TWENTY-VISUAL-CI-20261219.json"
PAIR = ROOT / "STONEAGE-MAP-WORLD-EXACT-PAIR-EXTENSION-CI-20261219.json"


def added_floors():
    result = pinned(STACK, "b3e2a2dec1ed8850aad0702137f00db72c954982")["result"]
    rows = result["rows"] + result["server_only_rows"]
    ids = {r["floor"] for r in rows}
    require(len(rows) == len(ids) == 241 and result["candidate_count"] == 1067, "expanded map scope")
    return ids


def census(chars, catalog, base, original=None):
    extra = added_floors()
    require(len(base) == 826 and not base.intersection(extra), "overlapping baselines")
    maps = base | extra
    refs = catalog["create_refs"]
    require(len(refs) == len({tuple(r[:2]) for r in refs}) == 279, "duplicate or missing placement")
    counts = Counter()
    crossings = []
    visited = set()
    for row, template, arg in catalog_join(chars, catalog, refs):
        script = arg[0]
        if original is not None:
            original(row, template, arg)
        visited.add(script)
        src, dest = row[5], arg[10]
        require(src in maps, "unclassified origin")
        if row[0].startswith("my/") or script.startswith("my/"):
            counts["custom_held"] += 1
        elif arg[13]:
            counts["new_format_held"] += 1
        elif arg[7] == 0:
            counts["no_transfer_action"] += 1
        else:
            require(arg[7] == 1 and dest in maps, "unqualified destination")
            if src == dest:
                counts["same_floor"] += 1
            elif (src in extra) == (dest in extra):
                counts["within_expansion" if src in extra else "within_base"] += 1
            else:
                require(row[7] and row[7][:2] == row[7][2:] and row[8] is None, "nonpoint origin")
                direction = "from_expansion" if src in extra else "to_expansion"
                counts[direction] += 1
                crossings.append(dict(direction=direction, create=row[0], ordinal=row[1], script=script,
                                      point=(src, *row[7][:2]), target=tuple(arg[10:13]),
                                      dieact=arg[7], onebattle=arg[9]))
    require(len(visited) == len(catalog["argument_files"]) == 260, "argument coverage")
    return dict(counts=dict(counts), placements=len(refs), arguments=len(visited),
                crossings=sorted(crossings, key=lambda r: r["point"]))


def verify_sources(npc, base):
    chars = char_index()
    catalog = pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
    files = {r[0]: r[2] for r in chars["source_files"]}
    # Reproduce the usage probe digest in placement order. Preserve repeated
    # arguments and avoid a second recursive template scan.
    aggregate = sha256()

    def original(row, template, arg):
        for name in (row[0], template, arg[0]):
            require(sha256((npc / name).read_bytes()).hexdigest() == files[name], "NPC file drift")
        raw = (npc / row[0]).read_bytes()
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and files[arg[0]] == arg[1],
                "CREATE window or argument identity")
        verify_argument(npc, arg)
        data = merge_arg_file(npc / arg[0])
        aggregate.update(f"{len(data)}|{sha256(data).hexdigest()}\n".encode("ascii"))

    report = census(chars, catalog, base, original)
    require(aggregate.hexdigest() == "7ad24c5b0ebd38ed4ef2e3efbdaaa61ea61be6e19cf40fac65d7765f590e0379",
            "secondary argument aggregate")
    blocks = list(iter_blocks(npc / KING))
    expected = [(3, "king/event69_5.arg"), (4, "king/event69_6"), (20, "king/event69_23.arg"),
                (21, "king/event69_24"), (23, "king/event69_26")]
    points = []
    for i, script in expected:
        row, = (r for r in chars["create_rows"] if r[:2] == [KING, i])
        block = blocks[i]
        require(row[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", files[script]]]
                and [v.split(b"|")[0] for k, v in block if k == b"enemy"] == [row[11].encode()]
                and sha256((npc / script).read_bytes()).hexdigest() == files[script]
                and [int(v) for k, v in block if k == b"floorid"] == [row[5]]
                and list(placement_rectangle(block)) == row[7] == row[7][:2]*2, "control identity")
        points.append((row[5], *row[7][:2]))
    require([r["point"] for r in report["crossings"]] == [points[0], points[2]], "unexpected crossing scope")
    gate, = (r for r in pinned_json(WARP)["source_control_segments"]
             if r["script_path"] == expected[-1][1] and r["source_warp_coordinate_triples"])
    anchor, = gate["source_warp_coordinate_triples"]
    require(gate["original_file_sha256"] == files[expected[-1][1]] and anchor == [30689, 12, 34]
            and gate["source_segment_ordinal"] == 1 and gate["source_condition_keywords"] == {"ENDEV": 4, "NOWEV": 1},
            "conditional anchor identity")
    return report, points, tuple(anchor)


def expansion_grids(stack, root, client_dir=None, server_dir=None):
    """Use the two attested collision sources without mounting any expansion map."""
    client_dir = root / "client-map" if client_dir is None else client_dir
    server_dir = root / "server-map" if server_dir is None else server_dir
    rows = pinned(TWENTY, "987ebf4d38ab2ed6384d8250efad2ab758956ea2")["result"]["rows"]
    source = pinned(PAIR, "a98206aca9e6d0b02b4ce8a4313070a7ad46e7d9")["result"]["rows"]
    server, = (r for r in source if r["floor"] == 30607)
    grids = {}
    for f in (30607, 30689):
        row, = (r for r in rows if r["floor"] == f)
        path, = (p for p in client_dir.iterdir() if p.is_file() and p.name.casefold() == f"{f}.dat")
        w, h, tile, parts, events = parse_dat(path)
        require([w, h] == row["geometry"] and sha256(path.read_bytes()).hexdigest() == row["source_sha256"],
                "candidate DAT drift")
        if f == 30607:
            parsed = parse_ls2map((server_dir / "king/dun_3-06-07").read_bytes())
            require(parsed.floor_id == f and parsed.payload_sha256 == server["server_sha256"]
                    and (parsed.width, parsed.height) == (w, h)
                    and (parsed.tile_ids, parsed.object_ids) == (tuple(tile), tuple(parts)),
                    "30607 server pair mismatch")
            grid = parsed.collision_map()
            profile = stack.collision_provider.mapset.collision_profile_for(parsed)

            def allowed(p, q):
                return ordinary_step_allowed(grid, profile, origin=MapPosition(30607, *p),
                                             destination=MapPosition(30607, *q)).allowed
            grids[f] = w, h, allowed
        else:
            hit = build_client_hit_map(width=w, height=h, tile=tile, parts=parts, event=events,
                                       profile=stack.client_collision_provider.collision_profile)
            require(sha256(bytes(hit.cells)).hexdigest() == row["hit_sha256"], "30689 hit grid drift")
            grids[f] = w, h, lambda p, q: not hit.blocked_at(*q)
    return grids


def route(origin, goal, portals, grid):
    """One floor, multiple directed landing components. Never cross an external portal."""
    f = origin[0]
    require(f == goal[0], "different floors")
    w, h, allowed = grid
    require(0 <= origin[1] < w and 0 <= origin[2] < h, "origin bounds")
    require(0 <= goal[1] < w and 0 <= goal[2] < h and origin != goal, "invalid goal")
    require(all(0 <= x < w and 0 <= y < h for x, y in portals), "portal bounds")
    neighbors = [(origin[1]+dx, origin[2]+dy) for dx, dy in STEPS
                 if 0 <= origin[1]+dx < w and 0 <= origin[2]+dy < h]
    approaches_to_origin = sum(allowed(p, origin[1:]) for p in neighbors)
    hits, approaches = {}, {}

    def exits(p):
        start = p[1:]
        require(p != goal, "landing on a control")
        seen = distances(w, h, start, portals, {goal[1:]}, allowed)
        approaches[p] = adjacent(seen, goal[1:], portals)
        costs = portal_steps(start, seen, portals, allowed, STEPS)
        hits[p] = [(q, portals[q], n) for q, n in sorted(costs.items()) if portals[q] is not None]
        return hits[p]

    paths = closure(origin, exits, {f})
    options = [(sum(s[3] for s in paths[p]) + a[0], p, a[1]) for p, a in approaches.items() if a]
    sample = None
    if options:
        total, p, stand = min(options)
        sample = dict(steps=total, stand=stand, local_steps=approaches[p][0],
                      transfers=[dict(source=xy, target=dest, steps=n) for _, xy, dest, n in paths[p]])
    return dict(origin=origin, goal=goal, portal_sources=len(portals), landings=len(paths),
                static_entry_directions=approaches_to_origin, approach=sample)


def inspect(stack, npc, client_dir=None, server_dir=None):
    topology = stack.world_adapter.topology
    summary, (first, next_site, second, last_site, gate), anchor = verify_sources(npc, set(topology.maps))
    left, right = (r["target"] for r in summary["crossings"])
    grids = expansion_grids(stack, npc.parent, client_dir, server_dir)
    portals = {f: {} for f in (30605, 30607, 30689, 30670, 30695)}
    for f in set(portals) - set(grids):
        m = topology.maps[f]
        grids[f] = m.width, m.height, lambda p, q, f=f: stack.collision_router.routed_step_verdict(
            origin=MapPosition(f, *p), destination=MapPosition(f, *q)).decision.allowed
    for edge in topology.legacy_warps:
        p, q = edge.source, edge.destination
        if edge.active and p.floor_id in portals:
            require((p.x, p.y) not in portals[p.floor_id] and p.floor_id not in (30607, 30689),
                    "unexpected active source")
            portals[p.floor_id][p.x, p.y] = (q.floor_id, q.x, q.y) if edge.time_token is None else None
    bound = pinned(CLASSIC, "e874e64b0cdd2c0b06838829ad666a242afb9727")["result"]["rows"]
    for row in bound:
        f, x, y, x2, y2 = row["source"]
        if f not in (30607, 30689):
            continue
        ref, = row["source_bindings"]
        raw = (npc / ref["path"]).read_bytes()
        i, j = ref["byte_window"]
        require((x, y) == (x2, y2) and (x, y) not in portals[f] and not row["timed"]
                and sha256(raw).hexdigest() == ref["create_sha256"]
                and sha256(raw[i:j]).hexdigest() == ref["block_sha256"], "candidate portal drift")
        portals[f][x, y] = tuple(row["destination"])
    require(len(portals[30689]) == 32 and portals[30607] == {(7, 24): (30604, 20, 53)}, "portal scope")
    require(portals[30605][7, 24] == (30604, 20, 53)
            and topology.active_warp_at(MapPosition(30604, 20, 53)).destination == MapPosition(30605, 7, 24),
            "ordinary arrival drift")
    legs = []
    for origin, goal, exit_xy in (((30605, 7, 24), first, None), (left, next_site, (7, 24)),
                                  (anchor, second, None), (right, last_site, (15, 29))):
        f = origin[0]
        result = route(origin, goal, portals[f], grids[f])
        if exit_xy is not None and result["approach"]:
            w, h, allowed = grids[f]
            stand = tuple(result["approach"]["stand"])
            seen = distances(w, h, stand, portals[f], {goal[1:]}, allowed)
            result["exit"] = dict(source=exit_xy, destination=portals[f][exit_xy], steps=seen.get(exit_xy),
                                  candidate_only=f == 30607)
        legs.append(result)
    arrival = portals[30670][15, 29]
    require(arrival == (30695, 41, 27), "30670 exit drift")
    legs.append(route(arrival, gate, portals[arrival[0]], grids[arrival[0]]))
    return dict(schema="stoneage.map-world.enemy-frontier.r1", inputs_sha256=INPUT_SHA, census=summary,
                segments=legs, static_only=True, events_evaluated=False, native_warp_verified=False,
                dynamic_occupancy_verified=False, battle_executed=False, player_created=False,
                new_active_edges=0, actual_arrivals=[])



def missing_occupancy_points(chars, catalog, base, stable, reachable):
    """Separate missing point placements from unknown spawn/runtime semantics."""
    result = []
    for row, template, arg in catalog_join(chars, catalog, catalog["create_refs"]):
        f = row[5]
        if f in stable:
            continue
        if row[7] is not None:
            require(row[7][:2] == row[7][2:], "nonpoint rectangle")
            xy = row[7][:2]
        elif row[8] is not None:
            require(row[8][2:] == [1, 1], "nonpoint center")
            xy = row[8][:2]
        else:
            require(f == 2000 and arg[0].startswith("my/"), "unlocated placement")
            continue
        point = (f, *xy)
        target = None if arg[10] is None else tuple(arg[10:13])
        result.append(dict(point=point, create=row[0], ordinal=row[1], template=template,
                           argument=arg[0], dieact=arg[7], target=target,
                           base=f in base, birth_graph=f in reachable))
    require(len(result) == 12 and len({r["point"] for r in result}) == 12, "point coverage drift")
    return sorted(result, key=lambda r: r["point"])


def cell_directions(point, grid):
    """Static entry/exit counts, not an occupancy or interaction verdict."""
    f, x, y = point
    w, h, allowed = grid
    require(0 <= x < w and 0 <= y < h, "point outside map")
    p = (x, y)
    neighbors = [(x + dx, y + dy) for dx, dy in STEPS
                 if 0 <= x + dx < w and 0 <= y + dy < h]
    return dict(entry=sum(bool(allowed(q, p)) for q in neighbors),
                exit=sum(bool(allowed(p, q)) for q in neighbors))


def inspect_missing_occupancy(stack, npc, client_dir=None, server_dir=None):
    """Private R1 replay candidate; never insert actors or enable transfers."""
    from tools.stoneage_map_world_region_frontier import COVERAGE, read_pinned
    import json
    topology = stack.world_adapter.topology
    base = set(topology.maps)
    verify_sources(npc, base)
    stable = set(stack.npc_initial_occupancy.projection.spawn_catalogue.world_geometry.world.topology.maps)
    graph = json.loads(read_pinned(COVERAGE))["graph"]
    rows = missing_occupancy_points(char_index(), pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75"),
                                    base, stable, set(graph["reachable_floor_ids"]))
    expanded = expansion_grids(stack, npc.parent, client_dir, server_dir)
    def screen(point):
        f, x, y = point
        p = MapPosition(f, x, y)
        if f in base:
            m = topology.maps[f]
            grid = m.width, m.height, lambda a, b: stack.collision_router.routed_step_verdict(
                origin=MapPosition(f, *a), destination=MapPosition(f, *b)).decision.allowed
        else:
            grid = expanded[f]
        return dict(static_directions=cell_directions(point, grid),
                    active_source_count=sum(e.active and e.source == p for e in topology.legacy_warps),
                    active_landing_count=sum(e.active and e.destination == p for e in topology.legacy_warps))

    for row in rows:
        row.update(screen(row["point"]))
        if row["target"] is not None:
            row["target_screen"] = screen(row["target"])
    return dict(schema="stoneage.map-world.missing-occupancy.r1", inputs_sha256=INPUT_SHA,
                rows=rows, static_only=True, dynamic_occupancy_verified=False,
                battle_executed=False, new_active_edges=0, actual_arrivals=[])


PRESERVED_ARCHIVE_SHA = "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"


def from_extracted_archive(bundle, client, npc, server, setup, mapset, adrn):
    """Distinct source replay: the workflow extracts the hash-pinned archive.

    The prior ZIP is not reconstructed or asserted byte-identical. Check the
    existing derived frontier independently before emitting new observations.
    """
    from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
    from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
    h = sha256()
    with bundle.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            h.update(block)
    require(h.hexdigest() == PRESERVED_ARCHIVE_SHA, "preservation archive identity")

    def no_player(*args):
        raise ValueError("analysis cannot create a player")

    stack = Recovered25LocalRuntimeStack.from_verified_bundle(
        profile=load_runtime_bootstrap_file(ROOT.parents[1] / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"),
        player_state_factory=no_player, client_dat_dir=client, npc_dir=npc, setup=setup,
        server_map_root=server, mapset_path=mapset, client_adrn_path=adrn)
    require(len(stack.world_adapter.topology.maps) == 826, "wrong map profile")
    # The old schema included a ZIP identity. Compare only the derived fields,
    # not that field; never assert the ZIP was present.
    import json
    actual = inspect(stack, npc, client, server)
    expected = json.loads(RECEIPT.read_bytes())
    actual.pop("inputs_sha256")
    expected.pop("inputs_sha256")
    require(json.loads(json.dumps(actual)) == expected, "prior frontier result drift")
    report = inspect_missing_occupancy(stack, npc, client, server)
    report.pop("inputs_sha256")
    report.update(source_archive_sha256=PRESERVED_ARCHIVE_SHA,
                  source_mode="WORKFLOW_EXTRACTED_ARCHIVE", prior_frontier_derived_match=True,
                  private_r1_zip_replayed=False)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--inputs-zip", type=Path)
    source.add_argument("--bundle", type=Path)
    for key in ("client", "npc", "server", "setup", "mapset", "adrn"):
        parser.add_argument("--" + key, type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--missing-occupancy", action="store_true", help="read-only missing point collision probe")
    args = parser.parse_args()
    if args.bundle is not None:
        require(args.missing_occupancy and not args.verify, "archive mode is read-only missing occupancy")
        paths = [getattr(args, k) for k in ("client", "npc", "server", "setup", "mapset", "adrn")]
        require(all(p is not None for p in paths), "all extracted source paths required")
        print(serialize(from_extracted_archive(args.bundle, *paths)), end="")
        raise SystemExit(0)
    if args.missing_occupancy:
        require(not args.verify, "no accepted missing-occupancy receipt yet")
        print(serialize(with_inputs(args.inputs_zip, inspect_missing_occupancy)), end="")
        raise SystemExit(0)
    data = serialize(with_inputs(args.inputs_zip, inspect))
    if args.verify:
        require(data.encode() == RECEIPT.read_bytes(), "frontier receipt drift")
        print("Enemy frontier matched")
    else:
        print(data, end="")
