"""Route candidates for the 12 bound counters and 28 ordered bag matches.

An ordinary floor path is an upper bound. Screen known 10202 landing
separations before suggesting targets for courier_cross_walk.leg. Never
dispatch a gate, move a character, or treat a matching bag as a live handoff.
"""
from collections import Counter, deque
from hashlib import sha256
import json

from tools import stoneage_quest_request_access as access
from tools.stoneage_map_world_timed_warp_inventory import geometry_rows
from tools.stoneage_quest_courier_approach import geometry, require
from tools.stoneage_quest_exchange_audit import NPC, indexed, read
from tools.stoneage_quest_exchange_joint_smoke import plans, _handoff_pairs
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_singleplayer_domain import MapPosition


HOME = (1006, 2006, 3006, 4006)
CAVES = ("STONEAGE-MAP-WORLD-FOUR-BIRTH-ROUNDTRIPS-20261221.json",
         "ed808dc5382644cb4e0d490a0fb51f759df17aae")
LEVELS = ("STONEAGE-CHARACTER-NPC-NEGATIVE-LEVEL-SOURCE-CI-20261222.json",
          "698f549548f0321655504aa9899d4296a7dc42ad")
CANDIDATE = "ORDINARY_FLOOR_CANDIDATE"
SEPARATED = "HELD_10202_CROSSING"
ABSENT = "NO_ORDINARY_FLOOR_ROUTE"


def _ordinary(edges, timed, topology):
    """Use exact source and destination. Retain hidden time cells as exclusions."""
    if topology is not None:
        require(len(topology.maps) == 1067, "different desktop map count")
        active = [e for e in topology.legacy_warps if e.active]
        require(len(active) == len(edges), "different active warp count")
        for row in edges:
            p, q = MapPosition(*row.source), MapPosition(*row.destination)
            edge = topology.active_warp_at(p)
            require(edge is not None and edge.active and edge.time_token is None
                    and edge.source == p and edge.destination == q, "different ordinary warp")
    excluded = {e.source for e in timed}
    return [e for e in edges if not e.condition and e.source not in excluded and e.destination not in excluded]


def _network(topology):
    physical = geometry_rows(geometry())
    base, timed = access._classic()
    extra = access._extension()
    edges = base + extra
    owner = access._receipt("1067-OWNER")["report"]
    require(len(edges) == len({e.source for e in edges}) == owner["runtime_warp_count"] == 2814
            and owner["passed_floor_count"] == 1067 and not owner["all_floor_walkability_verified"],
            "unexpected desktop profile")
    # Use the CREATE-order winners, not all competing materializable rows.
    originals = {(r["placement"], r["source"], r["target"], r["timed"]) for r in physical}
    require(all((e.ref, e.source, e.destination, bool(e.condition)) in originals for e in base + timed),
            "missing materializable warp")
    physical.extend(dict(placement=e.ref, source=e.source, target=e.destination, timed=False) for e in extra)
    usable = _ordinary(edges, timed, topology)
    require(len(usable) == 2795 and len(timed) == 14, "time exclusion drift")
    return physical, access._graph(usable)


def _cave_exits():
    checks = _load(*CAVES)["result"]["cave_checks"]
    require([r["birth"] for r in checks] == [1, 2, 3, 4], "cave approach coverage")
    allowed = {}
    for row in checks:
        require(row["status"] == "DIRECTED_FRONTIER_EXHAUSTED"
                and row["ordinary_exits"] == [row["entry"]]
                and {row["entry"], row["attempted"]} == {10201, 10203}, "changed cave separation")
        allowed[tuple(row["landing"])] = tuple(row["ordinary_exits"])
    require(allowed == {(10202, 9, 7): (10201,), (10202, 33, 49): (10203,)}, "cave landing drift")
    return allowed


def _screened_path(graph, start, goal, restricted):
    # Track arrival side. Never remove a valid same-side return from the graph.
    queue = deque([(start, None, ())])
    seen = {(start, None)}
    while queue:
        floor, landing, hops = queue.popleft()
        if floor == goal:
            return hops
        for e in graph.get(floor, ()):
            dest = e.destination[0]
            if dest == floor or (landing in restricted and dest not in restricted[landing]):
                continue
            state = (dest, e.destination if e.destination in restricted else None)
            if state not in seen:
                seen.add(state)
                queue.append((*state, hops + (dest,)))
    return None


def _route(graph, start, goal, restricted):
    raw = access._path(graph, start, goal)
    hops = _screened_path(graph, start, goal, restricted)
    status = ABSENT if raw is None else SEPARATED if hops is None else CANDIDATE
    return dict(start=start, goal=goal, status=status,
                floor_path=[] if raw is None else [start, *(e.destination[0] for e in raw)],
                leg_targets=None if hops is None else list(hops))


def _gates():
    """Selected conditional references for otherwise isolated station groups."""
    src = _load(access.WARP, access.WARP_PIN)
    actors = indexed(read(NPC)["create_rows"])
    levels = _load(*LEVELS)["result"]
    require(levels["synthetic_actors"] and levels["new_active_edges"] == 0 and not levels["actual_warp"],
            "changed WarpMan evidence scope")
    results = []
    for key, target, expression, stations in (
        (("genout/nevent_03.create", 8), 10601, "LV>0", 10605),
        (("genout/20700npc.create", 12), 20711, "LV>0", 20712),
        (("genout/10900npc.create", 4), 10920, "ITEM=2479", 10920),
        (("genout/20700npc.create", 6), 20712, "ITEM=2480", 20712),
    ):
        actor = actors[key]
        script, lookup, script_sha = actor[15][0]
        segment, = [s for s in src["source_control_segments"] if s["script_path"] == script]
        x, y, x2, y2 = actor[7]
        site = [actor[5], x, y]
        arrival, = segment["source_warp_coordinate_triples"]
        require(len(actor[15]) == 1 and lookup == "EXACT_SAME_NPC_SUBTREE_PATH"
                and actor[11] == "npcgen_warpman" and (x, y) == (x2, y2)
                and segment["original_file_sha256"] == script_sha and arrival[0] == target
                and segment["original_FREE_decoded_cp950_utf8_sha256"] == sha256(expression.encode()).hexdigest(),
                "conditional station gate drift")
        if expression == "LV>0":
            row, = [r for r in levels["rows"] if r["key"] == list(key)]
            require(row["site"] == site and row["target"] == row["confirm"]["requested"] == arrival
                    and row["threshold"] == 0 and row["selector"]["1"]["passed"] == 1,
                    "unverified level gate reference")
        results.append(dict(key=list(key), source=site, landing=arrival, condition=expression,
                            station_floor=stations, dispatched=False))
    return results


def plan_routes(topology=None):
    """Return (physical, report). Only pass leg_targets to leg, never floor_path.

    With a topology, also compare all 2,814 ordinary active edges to the
    public owner receipts. The physical index keeps excluded timed cells.
    """
    physical, graph = _network(topology)
    restricted = _cave_exits()
    cases = plans()
    keys = sorted({p.site.key for p in cases})
    require(len(keys) == 12, "different station count")
    routes = {}

    def route(a, b):
        if (a, b) not in routes:
            routes[a, b] = _route(graph, a, b, restricted)
        return routes[a, b]

    stations = []
    for key in keys:
        indices = [i for i, p in enumerate(cases) if p.site.key == key]
        first = cases[indices[0]]
        site = first.site
        require(all(cases[i].site == site and cases[i].script == first.script for i in indices),
                "conflicting station")
        if topology is not None:
            require(topology.is_valid_position(MapPosition(site.floor, site.x, site.y)), "invalid station")
        stations.append(dict(key=list(key), site=[site.floor, site.x, site.y], cases=indices,
                             ticket=first.script.startswith("chatroom/ticket"),
                             births=[route(home, site.floor) for home in HOME]))
    handoffs = []
    for i, j in _handoff_pairs(cases):
        src, dst = cases[i].site, cases[j].site
        handoffs.append(dict(source_case=i, target_case=j, source_station=keys.index(src.key),
                             target_station=keys.index(dst.key), **route(src.floor, dst.floor)))
    gates = _gates()
    for gate in gates:
        gate["approaches"] = [route(home, gate["source"][0]) for home in HOME]
        gate["after_gate"] = route(gate["landing"][0], gate["station_floor"])
    starts = [dict(station=i, hometown=n, leg_targets=row["leg_targets"])
              for i, station in enumerate(stations) if not station["ticket"]
              for n, row in enumerate(station["births"], 1) if row["status"] == CANDIDATE]
    summary = dict(stations=len(stations), non_ticket_stations=sum(not s["ticket"] for s in stations),
                   cases=len(cases), handoffs=len(handoffs),
                   birth_status=dict(Counter(r["status"] for s in stations for r in s["births"])),
                   handoff_status=dict(Counter(r["status"] for r in handoffs)),
                   runtime_topology_checked=topology is not None, walks_executed=0, gates_executed=0)
    return physical, dict(schema="stoneage.quest.exchange.station-routes.r1", summary=summary,
                          stations=stations, non_ticket_starts=starts, handoffs=handoffs,
                          excluded_gates=gates, physical_walk_verified=False, item_acquisition_verified=False)


if __name__ == "__main__":
    print(json.dumps(plan_routes()[1], sort_keys=True))
