"""Read-only analysis downstream of the three held WarpMan destinations.

An anchor is a coordinate, never a spawned player. Keep occupancy, quest
execution, native event priority and real movement outside this static model.
"""
from collections import defaultdict, deque
from hashlib import sha256
import json


QUIZ = "STONEAGE-MAP-WORLD-QUIZ-JANKEN-AND-20301-COLLISION-20261218.json"
QUIZ_BLOB = "e24d1447cbe7f0d299339f216e763cecba7ad459"
RESET = (200, 40)
CAVE = 20301


def require(condition, issue):
    if not condition:
        raise ValueError(issue)


def portal_steps(start, distance, stops, allowed, steps):
    """Landings are not triggers. Re-entry needs an actual directed final step."""
    hits = {p: distance[p] for p in stops if p != start and p in distance}
    if start in stops:
        options = [distance[q] + 1 for dx, dy in steps
                   if (q := (start[0] + dx, start[1] + dy)) in distance
                   and q not in stops and allowed(q, start)]
        if options:
            hits[start] = min(options)
    return hits


def closure(anchor, exits, floors):
    """One witness per distinct landing, stopping at any out-of-scope exit."""
    require(anchor[0] in floors, "anchor outside component")
    paths = {anchor: ()}
    todo = deque([anchor])
    while todo:
        current = todo.popleft()
        for xy, target, count in exits(current):
            require(count > 0, "a transfer requires movement")
            if target[0] not in floors or target in paths:
                continue
            paths[target] = paths[current] + ((current, xy, target, count),)
            todo.append(target)
    return paths


def downstream(anchor, exits, floors):
    paths = closure(anchor, exits, floors)
    witnesses = []
    for floor in sorted({p[0] for p in paths} - {anchor[0]}):
        route = min((v for p, v in paths.items() if p[0] == floor),
                    key=lambda path: (len(path), sum(s[3] for s in path), path))
        witnesses.append(dict(floor=floor, transfers=len(route), steps=sum(s[3] for s in route),
                              last_source=[route[-1][0][0], *route[-1][1]], landing=list(route[-1][2])))
    return dict(anchor=list(anchor), distinct_landings_including_anchor=len(paths),
                witnesses=witnesses, missing=sorted(floors - {p[0] for p in paths}))


def quiz_controls(npc, receipt, char):
    """Bind every selected control to both a CREATE byte range and its parameter file."""
    digests = {r[0]: r[2] for r in char["source_files"]}
    selected = [r for r in receipt["rows"] if r["floor"] in {*range(800, 810), *range(840, 850)}]
    require(len(selected) == len({r["floor"] for r in selected}) == 20, "quiz scope")
    result = {}
    for control in selected:
        f = control["floor"]
        script = control["argument"]
        row, = (r for r in char["create_rows"] if any(ref[0] == script for ref in r[15]))
        ref, = (t for t in row[15] if t[0] == script)
        raw = (npc / row[0]).read_bytes()
        require(sha256(raw).hexdigest() == digests[row[0]]
                and sha256(raw[row[2]:row[3]]).hexdigest() == row[4]
                and row[1] == control["create_ordinal0"] and row[5] == f
                and row[7] == control["source_xy"] * 2 and row[11] == "npcgen_" + control["kind"]
                and sha256((npc / script).read_bytes()).hexdigest() == digests[script]
                == ref[2] == control["argument_sha256"], "control provenance")
        landing = control["win"] if control["kind"] == "janken" else control["warp_in_source_order"][0][1]
        require(landing[0] == f and control["next_floor"] == f + 1, "held control scope")
        result[f] = (control, tuple(landing))
    return result


def inspect(stack, npc, component, steps):
    from tools.stoneage_map_world_gate_sources import char_index
    from tools.stoneage_map_world_missing_floor_audit import pinned
    from tools.stoneage_map_world_regional_transport_frontier import ROOT, WARP, pinned_json
    from tools.stoneage_singleplayer_domain import MapPosition

    receipt = json.loads(pinned(ROOT / QUIZ, QUIZ_BLOB))
    controls = quiz_controls(npc, receipt, char_index())
    source = pinned_json(WARP)
    gates = {}
    for f, destination in ((811, 800), (851, 840), (CAVE, CAVE)):
        scripts = {r["original_source_script_path"]: r["original_source_script_sha256"]
                   for r in source["source_create_references"] if r["floor_id"] == f}
        seg, = (s for s in source["source_control_segments"] if s["script_path"] in scripts
                and any(d[0] == destination for d in s["source_warp_coordinate_triples"]))
        key = seg["script_path"]
        require(sha256((npc / key).read_bytes()).hexdigest() == scripts[key] == seg["original_file_sha256"],
                "conditional script mismatch")
        target, = seg["source_warp_coordinate_triples"]
        gates[f] = tuple(target)
    require(gates[CAVE] == tuple(receipt["event_candidate"]["configured_landing"]), "event target mismatch")

    topology = stack.world_adapter.topology
    by_floor = defaultdict(dict)
    scope = set(range(CAVE, 20310)) | set(range(800, 811)) | set(range(840, 851))
    for edge in topology.legacy_warps:
        p, q = edge.source, edge.destination
        if edge.active and p.floor_id in scope:
            sites = by_floor[p.floor_id]
            require((p.x, p.y) not in sites, "duplicate active source")
            sites[p.x, p.y] = (q.floor_id, q.x, q.y) if edge.time_token is None else None

    def scan(anchor, *, ignore=None, forbidden=None):
        f, x, y = anchor
        m = topology.maps[f]
        require(m.width * m.height <= 65536, "analysis bounds")
        stops = set(by_floor[f]) - {ignore}
        def allowed(a, b):
            return b != forbidden and stack.collision_router.routed_step_verdict(
                origin=MapPosition(f, *a), destination=MapPosition(f, *b)).decision.allowed
        distances = component(m.width, m.height, (x, y), allowed, stops)
        hits = portal_steps((x, y), distances, stops, allowed, steps)
        arcs = [(p, by_floor[f][p], n) for p, n in sorted(hits.items()) if by_floor[f][p] is not None]
        return distances, arcs

    # Only the diagnostic stop set changes here. The world and collision router stay untouched.
    portals = by_floor[CAVE]
    require(portals.get(RESET) == (CAVE, 200, 37), "ordinary reset identity")
    goals = {p for p, q in portals.items() if q and q[0] == 20302}
    require(len(goals) == 4, "20302 approach scope")
    cuts = []
    for xy in ((18, 6), (200, 37), (281, 125)):
        anchor = (CAVE, *xy)
        strict, arcs = scan(anchor)
        released, _ = scan(anchor, ignore=RESET)
        cuts.append(dict(origin=list(anchor), reset_steps=strict.get(RESET),
                         active_target_count=len(goals.intersection(strict)),
                         ignoring_only_reset_target_count=len(goals.intersection(released)),
                         encountered_destinations=[list(q) for _, q, _ in arcs]))
    cave = downstream(gates[CAVE], lambda p: scan(p)[1], set(range(CAVE, 20310)))

    branches = []
    for first, gate in ((800, 811), (840, 851)):
        entries = {gates[gate]}
        rows = []
        for f in range(first, first + 10):
            row, landing = controls[f]
            site = tuple(row["source_xy"])
            approaches = []
            for p in sorted(entries):
                distances, arcs = scan(p, forbidden=site)
                adjacent = [(site[0]+dx, site[1]+dy) for dx, dy in steps]
                best = min((distances[a] for a in adjacent if a in distances and a not in by_floor[f]),
                           default=None)
                approaches.append(dict(origin=list(p), adjacent_steps=best,
                                       direct_next=any(q[0] == f + 1 for _, q, _ in arcs)))
            _, after = scan(landing, forbidden=site)
            onward = [(q, n) for _, q, n in after if q[0] == f + 1]
            rows.append(dict(floor=f, kind=row["kind"], approaches=approaches, held_anchor=list(landing),
                             next_landings=[list(q) for q, _ in onward], steps=[n for _, n in onward]))
            entries = {q for q, _ in onward}
        branches.append(dict(gate=gate, rows=rows, terminal_anchors=sorted(entries),
                             all_links_present=all(r["next_landings"] and r["approaches"]
                                 and all(a["adjacent_steps"] is not None for a in r["approaches"]) for r in rows)))
    return dict(schema="stoneage.map-world.held-components.r1", reset_screen=cuts, cave=cave,
                branches=branches, script_digests_verified=len(controls) + len(gates),
                prior_index_mismatches_preserved=sum(not c["prior_digest_matched"] for c, _ in controls.values()),
                static_only=True, dynamic_occupancy_checked=False, predicates_evaluated=False,
                actual_arrivals=[], new_active_edges=0)
