"""Full round trips through the existing 1067-floor reference configuration.

Use the supplied R3 runtime, not the Windows launcher. The sole non-walk
operations are the two already qualified floor-40 paid reference transactions.
No slot or character is imported. No production topology or save is modified.
"""
import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools.stoneage_map_collision_model import CollisionDecision
from tools.stoneage_map_world_floor40_first_ingress import admit_two
from tools.stoneage_map_world_floor40_paid_return import DESTINATIONS, FEE, PaidReturnReference, RETURN_SITES
from tools.stoneage_map_world_inventory_audit import ROOT, require
from tools.stoneage_map_world_mapwarp_frontier import reachable, scope
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_preserved_817 import INPUT_DIGEST, arguments, digest
from tools.stoneage_map_world_preserved_corridors import adjacent, save, walk
from tools.stoneage_map_world_priority_ingress_walk import plan_directed_collision, planned_walk
from tools.stoneage_map_world_r3_probe_stack import extended
from tools.stoneage_map_world_real_start_smoke import position_row
from tools.stoneage_map_world_region300_paths import explore, itinerary
from tools.stoneage_map_world_regional_access import collision, neighbors
from tools.stoneage_map_world_regional_overlap import screen_region
from tools.stoneage_map_world_start import facade_from_stack, load_initial_stone
from tools.stoneage_singleplayer_domain import MapPosition, PlayerState
from tools.stoneage_singleplayer_persistence import decode_persistent_state, encode_persistent_state

REPORT = ROOT / "STONEAGE-MAP-WORLD-REGION300-BIRTH-WALK-20261221.json"
PINS = {
    "REGIONAL-REPLAY-20261218": "12f83ce09e60ab4efcdae544638f969462661edc",
    "REGIONAL-ENTRY-AUDIT-20261219": "114757e13d8229c8bb33b0ac79bd6bc29bd161a3",
    "1067-WARP-CENSUS-CI-20261220": "9a2485eb8907297a3b7cb40d4fa094b638024dff",
    "FLOOR40-INGRESS-WARPMAN-CI-20261220": "0c92655e7c553ba485cfd0807406cf023b7b7cfe",
}
ENTRY = MapPosition(31301, 10, 104)
EXIT = MapPosition(40, 12, 1)
BLOCKED = MapPosition(31705, 25, 3)
BRIDGE = MapPosition(300, 118, 171)
SHARED = frozenset({MapPosition(300, 182, 162), MapPosition(300, 247, 222)})


def prior(key):
    return json.loads(pinned(ROOT / f"STONEAGE-MAP-WORLD-{key}.json", PINS[key]))


def baseline():
    graph, _, visited, ordinary, _ = scope()
    arcs = [(e.source.floor_id, e.destination.floor_id) for e in graph.legacy_warps
            if e.active and e.time_token is None]
    region = reachable({300}, arcs, set(graph.maps))
    require(len(region) == 79 and region.isdisjoint(ordinary) and len(visited) == 193
            and len(ordinary) == 223 and region == reachable({5100}, arcs, set(graph.maps))
            and region == reachable({5000}, arcs, set(graph.maps)), "regional baseline")
    old = prior("REGIONAL-ENTRY-AUDIT-20261219")
    inherited = set(old["shared_gate_dependent_ids"])
    require(old["remaining"] == [31706] and len(inherited) == 29 and inherited < region,
            "prior gate dependence")
    return graph, region, inherited


def configuration(args):
    stack = extended(args)
    adapter = admit_two(stack.world_adapter, args.npc_dir, include_regional=True, include_pair=True)
    require(len(adapter.topology.legacy_warps) == 2729 and len(stack.world_adapter.topology.legacy_warps) == 2724,
            "expected only the five existing floor-40 edges")
    connected = replace(stack, profile=adapter.profile, world_adapter=adapter)
    return facade_from_stack(connected, args), PaidReturnReference.from_original(args.npc_dir)


def gate_points(npc, graph, region):
    screen = screen_region(npc, graph, region)
    require(json.loads(json.dumps(screen)) == prior("REGIONAL-REPLAY-20261218")["regional_gate_screen"]
            and screen["verified_sources"] == len(screen["rows"]) == 14, "WarpMan placement or target")
    points = set()
    for row in screen["rows"]:
        x, y, x2, y2 = row["source_rect"]
        require((x, y) == (x2, y2) and row["condition_keywords"], "expected a single conditioned cell")
        points.add(MapPosition(row["floor"], x, y))
    shared = {MapPosition(*overlap["source"]) for row in screen["rows"]
              for overlap in row["active_ordinary_overlaps"]}
    require(len(points) == 14 and shared == SHARED and (shared | {BRIDGE}) <= points, "gate set drift")
    return frozenset(points)


def money(session):
    return session.player_state.character.fields["gold"]


def verify_charge(before, after, original, target, fee):
    require(encode_persistent_state(before.player_state) == original
            and type(fee) is int and fee == FEE == 300 and money(before) >= fee, "fee or input changed")
    expected = decode_persistent_state(original)
    fields = dict(expected.character.fields)
    fields["gold"] -= fee
    expected.character = PlayerState(MappingProxyType(fields))
    require(after.player_state == expected and after.player_position == MapPosition(*target)
            and after.world_flags == before.world_flags and after.contract_id == before.contract_id
            and after.hometown_ordinal == before.hometown_ordinal and after.world_profile == before.world_profile,
            "paid return changed unrelated state")


def payment_approach(facade, session, xy):
    p = session.player_position
    coord = facade.coordinator
    blocked = {MapPosition(40, *site) for site in (*RETURN_SITES, (10, 9), (6, 3))}
    goals = neighbors(coord.topology, MapPosition(40, *xy), blocked)

    def decision(a, b):
        if b in blocked:
            return CollisionDecision(False, "floor40_occupied_or_transfer")
        return collision(coord, a, b)

    path, status, _ = plan_directed_collision(coord.topology, p, goals, decision, 4096)
    require(p.floor_id == 40 and status == "PLANNED" and not blocked.intersection(path),
            "cannot approach return NPC")
    return path


class Journey:
    """Two fresh games. Only the second reloads the first game's temporary checkpoints."""

    def __init__(self, first, second, birth, initial):
        self.first, self.ref = first
        self.second, self.other = second
        self.current = self.first.new_game(birth)
        self.replay = self.second.new_game(birth)
        self.start = self.current
        self.graph = self.first.coordinator.topology
        self.steps, self.crossings, self.charges = [], [], []
        self.checkpoints = 0
        require(self.current == self.replay and self.current.player_position.floor_id == birth*1000+6
                and money(self.current) == initial, "birth state")
        self.checkpoint()

    def checkpoint(self):
        require(self.current == self.replay, "independent replay mismatch")
        self.checkpoints += 1
        slot = f"loop-{self.current.hometown_ordinal}-{self.checkpoints}"
        self.replay = save(self.first, self.second, slot, self.current)

    def move(self, path, excluded=frozenset()):
        """Close each segment at a trigger. Do not skip checks between distinct landings."""
        last = 0
        for index, q in enumerate(path, 1):
            edge = self.graph.active_warp_at(q)
            require(q not in excluded and (edge is None or edge.destination not in excluded),
                    "issued command or landing touched a held cell")
            if edge is None and index < len(path):
                continue
            segment = path[last:index]
            self.current = walk(self.first, self.current, segment)
            self.replay = walk(self.second, self.replay, segment)
            self.steps.extend(segment)
            if edge is not None:
                self.crossings.append([len(self.steps), position_row(q), position_row(edge.destination)])
            self.checkpoint()
            last = index

    def to_floor(self, target):
        expected, path, _, status, _ = planned_walk(self.first, self.current, target_floor=target, limit=160000)
        require(status == "REACHED" and path, "ordinary exterior route incomplete")
        self.move(path)
        require(expected == self.current and self.current.player_position.floor_id == target, "exterior route")

    def pay(self, index):
        xy, target = RETURN_SITES[index], DESTINATIONS[index]
        self.move(payment_approach(self.first, self.current, xy))
        p = self.current.player_position
        facing = xy[0]-p.x, xy[1]-p.y
        require(p.floor_id == 40 and sum(map(abs, facing)) == 1, "not cardinally adjacent")
        snapshot = encode_persistent_state(self.current.player_state)
        for aim, consent, reason in ((facing, False, "CONFIRMATION_REQUIRED"),
                                     ((-facing[0], -facing[1]), True, "POSITION_OR_FACING_REQUIRED")):
            check = self.ref.dispatch(self.first, self.current, xy, facing=aim, confirmed=consent)
            require(check == (self.current, reason, 0), "rejected dialogue changed session")
        actual = self.ref.dispatch(self.first, self.current, xy, facing=facing, confirmed=True)
        other = self.other.dispatch(self.second, self.replay, xy, facing=facing, confirmed=True)
        after, status, fee = actual
        require(actual == other and status == "REFERENCE_COMPLETE", "independent payment")
        verify_charge(self.current, after, snapshot, target, fee)
        self.charges.append(dict(step=len(self.steps), adjacent=position_row(p), site=[40, *xy],
                                 target=list(target), debit=fee, balance=money(after)))
        self.current, self.replay = after, other[0]
        self.checkpoint()

    def enter(self):
        birth = self.current.hometown_ordinal
        for target in (birth*1000, 100 if birth < 3 else 200, 31401 if birth < 3 else 31501, 40):
            self.to_floor(target)
        self.pay(1)
        require(self.current.player_position == ENTRY, "regional arrival")

    def region(self, segments, sites):
        begin, offset = len(self.steps), len(self.crossings)
        approaches = {}
        for path, expected in segments:
            self.move(path, sites.keys())
            require(self.current.player_position == expected, "route stop mismatch")
            for gate, choices in sites.items():
                if expected in choices and gate not in approaches:
                    approaches[gate] = [position_row(gate), position_row(expected), len(self.steps)-begin]
        require(self.current.player_position == EXIT and approaches.keys() == {g for g in sites if sites[g]},
                "exit or gate approaches")
        return dict(commands=len(self.steps)-begin, command_sha256=digest([position_row(p) for p in self.steps[begin:]]),
                    crossings=[[n-begin, p, q] for n, p, q in self.crossings[offset:]],
                    cardinal_stops=[approaches[g] for g in sorted(approaches, key=position_row)])

    def finish(self, initial, regional_count):
        birth = self.current.hometown_ordinal
        self.pay(0 if birth < 3 else 2)
        for target in (100 if birth < 3 else 200, birth*1000, birth*1000+6):
            self.to_floor(target)
        require(len(self.charges) == 2 and money(self.current) == initial-2*FEE
                and self.current.world_flags == self.start.world_flags
                and self.current.hometown_ordinal == birth, "return or balance")
        return dict(start=position_row(self.start.player_position), end=position_row(self.current.player_position),
                    commands=len(self.steps), command_sha256=digest([position_row(p) for p in self.steps]),
                    outbound=self.crossings[:4], charges=self.charges, homebound=self.crossings[4+regional_count:],
                    checkpoints=self.checkpoints, replay_and_reopen=True, balance=money(self.current))


def sensitivity(graph, region, gates, strict, allowed):
    """Compare cell exclusions only. None of the relaxed cases executes a walk."""
    rows = []
    for name, excluded in (
        ("all_controls", gates), ("except_118", gates - {BRIDGE}),
        ("except_182", gates - {MapPosition(300, 182, 162)}),
        ("except_247", gates - {MapPosition(300, 247, 222)}),
        ("three_only", SHARED | {BRIDGE}), ("overlaps_only", SHARED),
        ("118_only", {BRIDGE}), ("none", set()),
    ):
        component = strict if excluded == gates else explore(graph, ENTRY, region, EXIT, excluded, allowed)
        require(strict.positions <= component.positions, "nonmonotone cell control")
        rows.append(dict(case=name, excluded_count=len(excluded), floor_count=len(component.floor_ids),
                         cells=len(component.positions)-1, reachable_triggers=len(component.triggers),
                         added_vs_all_controls=sorted(component.floor_ids - strict.floor_ids)))
    return rows


def block_31706(graph, region, coordinator):
    entrances = [e for e in graph.legacy_warps if e.active and e.time_token is None
                 and e.source.floor_id in region - {31706} and e.destination.floor_id == 31706]
    edge, = entrances
    require(edge.source == BLOCKED and edge.destination == MapPosition(31706, 44, 74), "31706 entrance")
    decisions = [collision(coordinator, p, BLOCKED) for p in adjacent(graph, BLOCKED)]
    require(len(decisions) == 8 and not any(d.allowed for d in decisions), "new 31706 approach")
    return dict(source=position_row(BLOCKED), target=position_row(edge.destination),
                reasons=dict(Counter(d.reason for d in decisions)))


def run_with_arguments(args, *, runtime_sha256):
    """Run the same isolated journey using verified inputs supplied by the caller."""
    base, region, inherited = baseline()
    for key in PINS:
        prior(key)
    gates = gate_points(args.npc_dir, base, region)
    initial = load_initial_stone(args.setup)
    first, second = configuration(args), configuration(args)
    coord = first[0].coordinator
    graph = coord.topology
    require(coord.stack.collision_router is not second[0].coordinator.stack.collision_router,
            "shared collision router")

    def allowed(p, q):
        return collision(coord, p, q).allowed

    loops = []
    for birth in (1, 2, 3, 4):
        journey = Journey(first, second, birth, initial)
        journey.enter()
        if not loops:
            strict = explore(graph, journey.current.player_position, region, EXIT, gates, allowed)
            segments, sites = itinerary(graph, ENTRY, EXIT, strict, gates, allowed)
        report = journey.region(segments, sites)
        if not loops:
            common = report
            touched = {ENTRY.floor_id} | {q[0] for _, _, q in common["crossings"] if q[0] != 40}
            require(touched == strict.floor_ids, "walked floor set differs from search")
        require(report == common, "birth-dependent regional replay")
        loops.append(journey.finish(initial, len(common["crossings"])))
    controls = sensitivity(graph, region, gates, strict, allowed)
    return dict(schema="stoneage.map-world.region300-birth-walk.r1", runtime_sha256=runtime_sha256,
                input_blobs=PINS, initial_stone=initial, fee_per_transaction=FEE,
                ordinary_base=dict(floors=826, walked=193, graph=223), test_floors=len(graph.maps),
                configured_edges=len(graph.legacy_warps), reference_paid_operations_per_loop=2,
                loops=loops, region=common, regional_floor_count=len(region),
                walked_regional_floors=sorted(touched), held_floors=sorted(region-touched),
                previous_shared_group_reached_without_overlap=sorted(inherited & touched),
                excluded_cells=sorted(map(position_row, gates)),
                no_cardinal_approach=sorted(position_row(g) for g, choices in sites.items() if not choices),
                coordinate_controls=controls, blocked_31706=block_31706(graph, region, coord),
                temporary_saves_only=True, refusal_and_wrong_facing_checked=True,
                synthetic_relocation=False, conditional_predicates_evaluated=False,
                new_active_edges=0, production_topology_changed=False, ordinary_base_additions=[],
                native_dialogue_verified=False, original_client_verified=False,
                historical_encounters_verified=False, windows_verified=False)


def run(runtime):
    with TemporaryDirectory(prefix="region-300-walk-") as folder:
        args = arguments(runtime, Path(folder))
        return run_with_arguments(args, runtime_sha256=INPUT_DIGEST)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    result = run(options.runtime)
    if options.check:
        require(result == json.loads(REPORT.read_bytes()), "regional birth walk drift")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
