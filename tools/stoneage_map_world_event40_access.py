"""Owner-local, read-only reachability audit for the event 40 map controls.

Only ordinary untimed exits can be traversed. A configured gate or enemy
destination starts a separate analysis, never a simulated player transfer.
Run from the repository root with --inputs-zip pointing to the R1 inputs.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.stoneage_local_runtime_core import load_runtime_bootstrap_file
from tools.stoneage_map_world_airplane_approach import exact_field
from tools.stoneage_map_world_conditional_components import closure, portal_steps
from tools.stoneage_map_world_gate_facing_replay import ROOT, pinned
from tools.stoneage_map_world_gate_item_sources import event_sources
from tools.stoneage_map_world_gate_prerequisites import SINK, STEPS, bindings, distances, require
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_regional_overlap import placement_rectangle
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json
from tools.stoneage_recovered25_local_runtime_stack import Recovered25LocalRuntimeStack
from tools.stoneage_runtime_dynamic_occupancy import resolve_runtime_collision_with_occupancy
from tools.stoneage_runtime_occupancy_registry import RuntimeDynamicOccupancyRegistry
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_transport_usage_probe import iter_blocks, merge_file

INPUT_SHA = "887403e939b555a13c1d5633de6730126b6b98574fa517691d155f36e82a1b90"
RECEIPT = ROOT / "STONEAGE-MAP-WORLD-EVENT40-ACCESS-20261220.json"
ENEMIES = ROOT / "STONEAGE-CHARACTER-NPC-MODULE-09-ORIGINAL-NPCENEMY-ROSTER-BRIDGE-R1.json"
SITES = ROOT / "STONEAGE-QUEST18-GIIRU-SINK-SOURCE-R1.json"
DUNGEON = ROOT / "STONEAGE-INTEGRATION105-DUNGEON02-151-ORIGINAL-STATIC-ROUTES-R1.json"
PICKUP = frozenset(range(20301, 20310))
DELIVERY = frozenset(range(30001, 30017))
GATES = ("genout/wpm_20301_200_39", "genout/wpm_30502_45_41", "genout/wpm_30503_26_5")


def enemy_rows(chars, catalog):
    """Join exact CREATE blocks, templates and arguments, including repeated files."""
    refs = [r for r in catalog["create_refs"] if r[0] in ("200/sb_fusi.create", "300/sb_sinku.create")]
    require(len(refs) == len({tuple(r[:2]) for r in refs}) == 7, "enemy placement scope")
    for row, template, a in catalog_join(chars, catalog, refs):
        require(row[8] and row[8][2:] == [1, 1], "expected single-cell center")
        yield row, template, a


def catalog_join(chars, catalog, refs):
    for ref in refs:
        create, ordinal, block, floor, template, t_index, t_hash, arg, digest = ref
        row, = (r for r in chars["create_rows"] if r[:2] == [create, ordinal])
        t, = (r for r in chars["template_rows"] if r[:2] == [template, t_index])
        a, = (r for r in catalog["argument_files"] if r[0] == arg)
        require(row[4:6] == [block, floor] and row[13] == [[template, t_index]]
                and t[2:5] == [t_hash, row[11], "NPCEnemy"]
                and row[15] == [[arg, "EXACT_SAME_NPC_SUBTREE_PATH", digest]] and a[1] == digest,
                "enemy identity drift")
        require(all(x is None for x in a[10:13]) or all(type(x) is int for x in a[10:13]),
                "partial enemy destination")
        yield row, template, a


def verify_argument(npc, a):
    fields = merge_file(npc / a[0])
    for i, key in enumerate((b"dieact", b"entype", b"onebattle", b"warpfl", b"warpx", b"warpy"), 7):
        require(exact_field(fields, key) == (None if a[i] is None else str(a[i]).encode()),
                "enemy field drift")


def verify_enemies(npc, manifest):
    chars = char_index()
    catalog = pinned(ENEMIES, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
    files = {r[0]: r[2] for r in chars["source_files"]}
    enemies = []
    for row, template, a in enemy_rows(chars, catalog):
        for path in (row[0], template, a[0]):
            require(sha256((npc / path).read_bytes()).hexdigest() == files[path], "source bytes")
        raw = (npc / row[0]).read_bytes()
        block = list(iter_blocks(npc / row[0]))[row[1]]
        x, y = row[8][:2]
        point = (row[5], x, y)
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                and placement_rectangle(block) == (x, y, x, y)
                and [int(v) for k, v in block if k == b"floorid"] == [row[5]]
                and [v for k, v in block if k == b"enemy"] == [(row[11] + "|file:" + a[0]).encode()]
                and files[a[0]] == a[1], "CREATE or argument drift")
        verify_argument(npc, a)
        actor, = (r for r in manifest.seedable_rows if r.functionset == "NPCEnemy"
                  and r.position == MapPosition(*point))
        enemies.append(dict(point=point, placement=actor.placement_id, argument=a[0],
                            overable=actor.overable, classification=actor.overability_classification,
                            dieact=a[7], target=None if a[10] is None else tuple(a[10:13])))
    return sorted(enemies, key=lambda r: r["placement"])


def controls(npc):
    """NpcWarp coordinates are unselected candidates, never player portals."""
    story = pinned(SITES, "3924e900e265a957429aff2fbc7d51ac3dd5d937")
    sites = {s["script"]: s["point"] for s in bindings(npc)}
    events = event_sources(npc)
    require(events["indexed_noncustom_getitem"][2706] == [(SINK + "01", 1)], "item source")
    pickup, delivery = sites[SINK + "01"], sites[SINK + "02"]
    row, = (s for s in story["repeated_NpcWarp_lists"] if s["script"] == SINK + "01")
    sections = (npc / row["script"]).read_bytes().split(b"EventEnd")
    lines = sections[1].splitlines()
    require(all(v in lines for v in (b"TYPE:ACCEPT", b"EVENT:NOWEV=40&ITEM!=2706", b"GetItem:2706")),
            "pickup section mismatch")
    raw, = (s.split(b":", 1)[1] for s in lines if s.startswith(b"NpcWarp:"))
    candidates = [tuple(map(int, p.split(b"."))) for p in raw.split(b",")]
    require([list(p) for p in candidates] == row["one_verified_repeated_candidate_list"]
            and len(set(candidates)) == len(candidates) == 4 and pickup in candidates
            and all(p[0] == pickup[0] for p in candidates), "pickup positions")
    warps = pinned_json(WARP)
    anchors = []
    for script in GATES:
        seg, = (r for r in warps["source_control_segments"] if r["script_path"] == script)
        ref, = (r for r in warps["source_create_references"] if r["original_source_script_path"] == script)
        target, = seg["source_warp_coordinate_triples"]
        data = merge_file(npc / script)
        require(sha256((npc / ref["source_create_path"]).read_bytes()).hexdigest() == ref["source_create_sha256"]
                and sha256((npc / script).read_bytes()).hexdigest() == seg["original_file_sha256"]
                == ref["original_source_script_sha256"]
                and exact_field(data, b"WARP") == ",".join(map(str, target)).encode()
                and sha256(exact_field(data, b"FREE")).hexdigest() == seg["original_FREE_decoded_cp950_utf8_sha256"],
                "conditional gate drift")
        anchors.append(tuple(target))
    return anchors, pickup, candidates, delivery


def branch_targets(npc, portals):
    """Keep the two source rows separate from the runtime-selected destination."""
    source = pinned(DUNGEON, "c53a6991d281301877ac53194c4cfa8820462b22")
    original = Path(source["provenance"]["original_source_path"]).relative_to("npc")
    raw = (npc / original).read_bytes()
    require(sha256(raw).hexdigest() == source["provenance"]["original_source_sha256"], "dungeon identity")
    result = []
    for row in source["rows"]:
        if row["source_floor"] != 30008 or row["source_xy"] != [50, 54]:
            continue
        start, end = row["original_byte_span"]
        require(sha256(raw[start:end]).hexdigest() == row["original_block_sha256"], "dungeon source row")
        p = (row["target_floor"], *row["target_xy"])
        result.append(dict(ordinal=row["ordinal"], target=p, active=p == portals[30008][50, 54]))
    require(len(result) == 2 and sum(r["active"] for r in result) == 1, "ambiguous 30016 landing")
    return result


def portal_index(topology):
    portals = defaultdict(dict)
    for edge in topology.legacy_warps:
        p, q = edge.source, edge.destination
        if edge.active and p.floor_id in PICKUP | DELIVERY:
            require((p.x, p.y) not in portals[p.floor_id], "duplicate active source")
            portals[p.floor_id][p.x, p.y] = (q.floor_id, q.x, q.y) if edge.time_token is None else None
    return portals


def adjacent(seen, target, stops):
    """Eight adjacent cells only. No inference about dialogue or battle range."""
    x, y = target
    return min(((seen[p], p) for dx, dy in STEPS if (p := (x + dx, y + dy)) in seen
                and p not in stops), default=None)


def witness(path):
    return dict(steps=sum(leg[3] for leg in path),
                legs=[dict(source=(p[0], *xy), target=q, steps=n) for p, xy, q, n in path])


class Screen:
    """Use an independent initial registry. Extra exclusions exist only in this search."""
    def __init__(self, stack):
        self.topology = stack.world_adapter.topology
        self.portals = portal_index(self.topology)
        self.router = stack.collision_router
        self.registry = RuntimeDynamicOccupancyRegistry()
        stack.npc_initial_occupancy.populate_registry(self.registry)
        self.exits = lru_cache(maxsize=128)(self._exits)

    def scan(self, origin, exclusions):
        f, x, y = origin
        blocked = {p[1:] for p in exclusions if p[0] == f}
        require((x, y) not in blocked, "excluded start")
        m = self.topology.maps[f]
        stops = self.portals[f]

        def allowed(a, b):
            dest = MapPosition(f, *b)
            return resolve_runtime_collision_with_occupancy(
                router=self.router, origin=MapPosition(f, *a), destination=dest,
                destination_occupants=self.registry.query(dest).occupants).decision.allowed

        seen = distances(m.width, m.height, (x, y), stops, blocked, allowed)
        hits = portal_steps((x, y), seen, stops, allowed, STEPS)
        exits = [(p, stops[p], n) for p, n in sorted(hits.items()) if stops[p] is not None]
        return seen, exits

    def _exits(self, origin):
        return self.scan(origin, ())[1]

    def paths(self, origin, scope):
        return closure(origin, self.exits, scope)

    def returns(self, stand, scope, excluded=()):
        """Follow ordinary exits to the first outside floor. Keep a witness per exit floor."""
        def arcs(point):
            if any(p[0] == point[0] for p in excluded):
                return self.scan(point, excluded)[1]
            return self.exits(point)
        paths = closure(stand, arcs, scope)
        choices = defaultdict(list)
        for p, chain in paths.items():
            for xy, target, count in arcs(p):
                if target[0] not in scope:
                    choices[target[0]].append(chain + ((p, xy, target, count),))
        return [witness(min(choices[f], key=lambda path: (len(path), sum(r[3] for r in path), path)))
                for f in sorted(choices)]

    def pickup(self, anchor, candidates, placed, guards):
        paths = self.paths(anchor, PICKUP)
        rows = []
        for p in sorted(p for p in paths if p[0] == placed[0]):
            f = p[0]
            stops = self.portals[f]
            seen, _ = self.scan(p, [placed])
            guard, = (g for g in guards if g[0] == f and g[1:] in seen)
            row = dict(origin=p, path=witness(paths[p]), guard=guard,
                       guard_approach=adjacent(seen, guard[1:], stops), comparisons=[])
            for target in candidates:
                # The four script alternatives are mutually exclusive as targets here.
                # Change just the intervening guard cell between the two measurements.
                normal, _ = self.scan(p, [target])
                held, _ = self.scan(p, [target, guard])
                best = adjacent(normal, target[1:], stops)
                comparison = dict(target=target, initial=best, guard_excluded=adjacent(held, target[1:], stops))
                if best is not None:
                    stand = (f, *best[1])
                    comparison["back_to_landing"] = self.scan(stand, [target])[0].get(p[1:])
                    comparison["return_with_guard_excluded"] = self.scan(stand, [target, guard])[0].get(p[1:])
                    if target == placed:
                        comparison["outbound"] = self.returns(stand, PICKUP, [target])
                row["comparisons"].append(comparison)
            rows.append(row)
        return dict(anchor=anchor, landings=len(paths), placed=placed, candidates=candidates, rows=rows)

    def segment(self, anchor, guard, target=None):
        stop_floor = guard[0]
        paths = self.paths(anchor, DELIVERY)
        # The reset on the same floor can produce a second, distinct landing.
        local = sorted(q for q in paths if q[0] == stop_floor)
        p, = (q for q in local if paths[q][-1][0][0] != stop_floor)
        stops = self.portals[stop_floor]
        normal, hits = self.scan(p, ())
        held, _ = self.scan(p, [guard])
        row = dict(anchor=anchor, floors=sorted({q[0] for q in paths}), landing=p, other_landings=[q for q in local if q != p],
                   path=witness(paths[p]),
                   guard=guard, approach=adjacent(held, guard[1:], stops), steps_to_guard=normal.get(guard[1:]),
                   reset_hits=[(xy, dest, n) for xy, dest, n in hits if dest[0] == stop_floor])
        if target:
            require(target[0] == stop_floor, "delivery scope")
            row["delivery_checks"] = [dict(landing=q, adjacent=adjacent(
                self.scan(q, [target])[0], target[1:], stops)) for q in local]
        return row


def inspect(stack, npc):
    (cave, first_end, second_end), placed, alternatives, delivery = controls(npc)
    enemies = verify_enemies(npc, stack.npc_initial_occupancy)
    guards = {r["point"] for r in enemies}
    inner = {r["point"][0]: r for r in enemies if r["target"] is not None}
    require(set(inner) == {30007, 30009, 30016}, "enemy destinations")
    screen = Screen(stack)
    branch = branch_targets(npc, screen.portals)
    upstream = []
    downstream = []
    for start, floor in ((first_end, 30007), (second_end, 30009)):
        guard = inner[floor]
        upstream.append(screen.segment(start, guard["point"]))
        downstream.append(screen.segment(guard["target"], inner[30016]["point"], delivery))
    beyond = inner[30016]["target"]
    require(beyond[0] == delivery[0], "delivery anchor")
    approach = adjacent(screen.scan(beyond, guards | {delivery})[0], delivery[1:], screen.portals[delivery[0]])
    # Include all three gate cells in the return exclusion. No guard needs to
    # remain passable after reaching the destination for these exit witnesses.
    blocked = guards | {delivery}
    returns = screen.returns((delivery[0], *approach[1]), DELIVERY, blocked) if approach else []
    return dict(schema="stoneage.map-world.event40-access.r1", inputs_sha256=INPUT_SHA,
                scope="recovered25_initial_occupancy", enemies=enemies,
                static_only=True, candidate_selection_verified=False, conditional_transfers=0,
                pickup=screen.pickup(cave, alternatives, placed, guards), branch=branch,
                outer=upstream, center=downstream,
                delivery=dict(anchor=beyond, target=delivery, approach=approach,
                              outbound_excluding_guards=returns),
                player_created=False, event_executed=False, battle_executed=False, new_active_edges=0,
                actual_arrivals=[], native_execution_verified=False)


def with_inputs(path, check):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == INPUT_SHA, "private input identity")

    def no_player(*args):
        raise ValueError("analysis cannot create a player")

    with TemporaryDirectory() as work, ZipFile(BytesIO(data)) as archive:
        root = Path(work)
        archive.extractall(root)
        stack = Recovered25LocalRuntimeStack.from_verified_bundle(
            profile=load_runtime_bootstrap_file(ROOT.parents[1] / "game/RUNTIME-BOOTSTRAP-RECOVERED25-R1.json"),
            player_state_factory=no_player, client_dat_dir=root / "client-map", npc_dir=root / "npc",
            setup=root / "setup.cf", server_map_root=root / "server-map",
            mapset_path=root / "mapset.txt", client_adrn_path=root / "adrn_15.bin")
        require(len(stack.world_adapter.topology.maps) == 826, "wrong map profile")
        return check(stack, root / "npc")


def run(path):
    return with_inputs(path, inspect)


def serialize(report):
    # Keep the point tuples readable without collapsing nested records to a single line.
    return re.sub(r"\[[0-9,\s]+\]", lambda m: json.dumps(json.loads(m.group())),
                  json.dumps(report, sort_keys=True, indent=2)) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs-zip", type=Path, required=True)
    parser.add_argument("--verify", action="store_true", help="compare with the public numeric receipt")
    args = parser.parse_args()
    result = serialize(run(args.inputs_zip))
    if args.verify:
        require(result.encode() == RECEIPT.read_bytes(), "event 40 receipt drift")
        print("Event 40 map evidence matched")
    else:
        print(result, end="")
