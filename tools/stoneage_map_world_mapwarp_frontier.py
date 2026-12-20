"""Read-only census of two distinct PC mapwarp tables against the 226-floor index.

Keep floor-level upper bounds separate from movement. The private table is
authoritative only for its own lines. No route, template or asset is installed.
"""
import argparse
from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_later_warp_crosscheck import LATER_BLOB, ORIGINAL_SHA, parse
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_ordered_runtime_world_topology import load_ordered_materializable_runtime_topology
from tools.stoneage_singleplayer_domain import MapPosition

PINS = {
    "LATER-SERVER-IDENTITY-CI-20261220": "d6906e2c2393ce86a4be4b5c570c31e2f0f3419d",
    "DIRECTED-COVERAGE-R7": "cbfa9bb0ab1ee34349dbcea2da0ec579b0a112b6",
    "BLOCKED-ORDINARY-FRONTIER-CI-20261220": "78f2562a8882ef5195fb4dfeb26b96445414032c",
    "1067-STACK-CI-20261219": "b3e2a2dec1ed8850aad0702137f00db72c954982",
    "RESIDUAL-226-CENTER-CI-20261220": "e064013b5815fd2e47878f11ca3cef440752da7c",
    "RESIDUAL-226-OBSERVATION-INDEX-20261220": "52228a3b37e0c17ab024f741c168315862c0801c",
    "LATER-WARP-CROSSCHECK-CI-20261220": "0365b5dc6bcae1e2998a3e302686866c8f4c2dfa",
    "EXACT-RECIPROCAL-BATCH-CI-20261220": "84a8523871a0f2e59aa4a647b174d05ddb01a4ad",
    "LATER-RECIPROCAL-RUNTIME-CI-20261220": "59297cc392afe8015ffefe8db7c2ef74a0e58556",
    "LOCAL-RECIPROCAL-RUNTIME-CI-20261220": "0c022dcfcd3a62df36f4424f9e80c5f0ea5755e6",
}
PLAIN = ("NONE", "NULL", "NULL")
REPORT = ROOT / "STONEAGE-MAP-WORLD-MAPWARP-FRONTIER-20261221.json"


def receipt(key):
    return json.loads(pinned(ROOT / f"STONEAGE-MAP-WORLD-{key}.json", PINS[key]))


def preserved(path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == ORIGINAL_SHA, "preserved table identity")
    entries = parse(raw)
    require(len(entries) == 2981, "preserved record count")
    return entries


def scope():
    topology = load_ordered_materializable_runtime_topology().topology
    graph = set(receipt("DIRECTED-COVERAGE-R7")["graph"]["reachable_floor_ids"])
    prior = receipt("BLOCKED-ORDINARY-FRONTIER-CI-20261220")
    visited = set(prior["verified_floor_ids"])
    other = set(prior["unverified_ordinary_floor_ids"])
    require(len(visited) == 193 and len(other) == 30 and visited.isdisjoint(other)
            and visited | other == graph <= topology.maps.keys(), "ordinary coverage partition")
    stack = receipt("1067-STACK-CI-20261219")["result"]
    expanded = unique((r["floor"], r) for r in stack["rows"] + stack["server_only_rows"])
    frames = unique((r["floor"], r) for r in receipt("RESIDUAL-226-CENTER-CI-20261220")["result"]["frames"])
    index = unique((r["floor"], r) for r in receipt("RESIDUAL-226-OBSERVATION-INDEX-20261220")["rows"])
    require(len(topology.maps) == 826 and len(expanded) == 241 and expanded.keys().isdisjoint(topology.maps)
            and frames.keys() == index.keys() <= expanded.keys() and len(index) == 226, "floor scope")
    require(all(frames[f]["collision_source"] == index[f]["source_kind"] == expanded[f]["source_kind"]
                for f in frames), "source class")
    return topology, topology.maps.keys() | expanded.keys(), visited, graph, frames


def reachable(starts, arcs, allowed):
    """Project first, then traverse. Reverse queries must reverse both ends explicitly."""
    adj = defaultdict(set)
    for a, b in arcs:
        if a in allowed and b in allowed:
            adj[a].add(b)
    found = set(starts) & allowed
    queue = deque(found)
    while queue:
        a = queue.popleft()
        for b in adj[a] - found:
            found.add(b)
            queue.append(b)
    return found


def incident(rows, floors):
    return [r for r in rows if r["origin"][0] in floors or r["destination"][0] in floors]


def partition(rows, floors):
    starts = {r["origin"][0] for r in rows} & floors
    ends = {r["destination"][0] for r in rows} & floors
    return dict(both=sorted(starts & ends), source_only=sorted(starts - ends),
                target_only=sorted(ends - starts), absent=sorted(floors - starts - ends))


def bounds(rows, allowed, starts, floors, tested):
    # Optimistic on purpose. Includes timed, duplicate, conflicting and late records.
    # Never merge versions, assume reverse edges, or infer intra-floor walkability.
    arcs = [(r["origin"][0], r["destination"][0]) for r in rows]
    outward = reachable(starts, arcs, allowed)
    inward = reachable(starts, ((b, a) for a, b in arcs), allowed)
    return dict(forward_count=len(outward), reverse_count=len(inward),
                forward_residual=sorted(outward & floors), reverse_residual=sorted(inward & floors),
                forward_tested=sorted(outward & tested), reverse_tested=sorted(inward & tested))


def verify_witnesses(records, points, by_line, origins):
    positions = unique((tuple(p["point"]), p["steps"]) for p in points)
    expected = unique((tuple(r["origin"]), r) for r in records)
    require(positions.keys() == expected.keys(), "collision point set")
    for p, row in expected.items():
        q = tuple(row["destination"])
        ref = by_line[row["line"]]
        require(ref["origin"] == p and ref["destination"] == q and ref["flags"] == PLAIN
                and p[0] != q[0] and origins[p] == [row["line"]]
                and q in expected and tuple(expected[q]["destination"]) == p, "reciprocal witness")
        require(row["status"] == "ISOLATED_ROUNDTRIP" and row["temporary_save_reopened"] is True
                and row["independent_return_replay"] is True, "unverified roundtrip")
        for endpoint, key, directions in ((p, "seed", ("inward",)), (q, "step_off", ("outward", "inward"))):
            adj = tuple(row[key])
            require(adj[0] == endpoint[0] and adj not in origins and
                    max(abs(adj[i] - endpoint[i]) for i in (1, 2)) == 1, "non-portal neighbor")
            hits = [s for s in positions[endpoint] if tuple(s["neighbor"]) == adj[1:]]
            require(len(hits) == 1 and all(hits[0][d] is True for d in directions), "direction mismatch")
    return set(expected)


def prior_scope(later):
    """Recheck all runtime witnesses against the entire file, beyond the old 505-line slice."""
    by_line = unique((r["line"], r) for r in later)
    origins = defaultdict(list)
    for r in later:
        origins[r["origin"]].append(r["line"])
    prior = receipt("LATER-WARP-CROSSCHECK-CI-20261220")
    subset = unique((r[0], dict(zip(prior["row_columns"], r, strict=True))) for r in prior["rows"])
    require(len(subset) == 505 and all(
        by_line[n]["line_sha256"] == r["line_sha256"] and by_line[n]["origin"] == tuple(r["origin"])
        and by_line[n]["destination"] == tuple(r["destination"]) for n, r in subset.items()), "505 line join")
    exact = receipt("LATER-RECIPROCAL-RUNTIME-CI-20261220")["result"]
    local = receipt("LOCAL-RECIPROCAL-RUNTIME-CI-20261220")["result"]
    static = receipt("EXACT-RECIPROCAL-BATCH-CI-20261220")["result"]["points"]
    all_points = set()
    for run, points, total in ((exact, static, 46), (local, local["static_points"], 100)):
        require(run["synthetic_test_origins"] is True and run["temporary_saves_only"] is True
                and run["legitimate_external_ingress_verified"] is False
                and run["new_active_edges"] == 0 and run["actual_arrivals"] == []
                and len(run["rows"]) == run["roundtrips"] == total, "prior scope")
        require({r["line"] for r in run["rows"]} <= subset.keys(), "unmatched line")
        all_points.update(verify_witnesses(run["rows"], points, by_line, origins))
    tested = {p[0] for p in all_points}
    require(len(all_points) == 146 and len(tested) == 39, "witness union")
    return tested, set(subset)


def mapping(old_rows, later):
    """Require a unique later line for every preserved incident line including flags."""
    matches = defaultdict(list)
    for r in later:
        matches[r["line_sha256"]].append(r)
    result = []
    for r in old_rows:
        group = matches[r["line_sha256"]]
        require(len(group) == 1 and all(r[k] == group[0][k] for k in ("origin", "destination", "flags")),
                "ambiguous line correspondence")
        result.append([r["line"], group[0]["line"], r["origin"][0], r["destination"][0], r["line_sha256"]])
    return result


def frontier(rows, topology, allowed, visited, graph, frames, tested):
    floors = set(frames)
    related = incident(rows, floors)
    counts = Counter(r["origin"] for r in rows)
    by_point = defaultdict(list)
    for i, r in enumerate(rows, 1):
        by_point[r["origin"]].append((i, r))
    optimistic = bounds(rows, allowed, visited, floors, tested)
    require(optimistic == bounds(rows, allowed, graph, floors, tested), "different 193/223 upper bounds")
    forward = set(optimistic["forward_residual"])
    direct = []
    boundary = visited | forward
    for p, group in by_point.items():
        for ordinal, r in group:
            q = r["destination"]
            if (p[0] == q[0] or p[0] not in boundary or q[0] not in boundary
                    or not {p[0], q[0]} & forward):
                continue
            reverse = [z["line"] for _, z in by_point.get(q, ()) if z["destination"] == p]
            direct.append(dict(line=r["line"], ordinal=ordinal, source=p[0], target=q[0],
                               source_lines=[z["line"] for _, z in group], reverse_lines=reverse,
                               active_base_source=topology.active_warp_at(MapPosition(*p)) is not None,
                               record_hash=r["line_sha256"]))
    # Sensitivity analysis only. Discard a whole ambiguous source, even if a
    # competing record would be filtered out on time, scope or target.
    plain = [r for r in rows if r["flags"] == PLAIN and counts[r["origin"]] == 1]
    split = partition(related, floors)
    return dict(records=len(rows), incident_records=len(related), roles=split,
                touched=len(floors)-len(split["absent"]),
                optimistic=optimistic, unique_plain=bounds(plain, allowed, visited, floors, tested),
                forward_crossings=sorted(direct, key=lambda r: r["line"]))


def audit(old_path, later_path):
    old = preserved(old_path)
    later = parse(pinned(later_path, LATER_BLOB))
    require(len(later) == 5457, "later record count")
    topology, allowed, visited, graph, frames = scope()
    tested, subset = prior_scope(later)
    floors = set(frames)
    require(tested <= floors and len(topology.legacy_warps) == 2724, "ordinary scope drift")
    original = incident(old, floors)
    require(len(original) == 56 and all(r["flags"] == PLAIN for r in original), "preserved residual records")
    def inside(p):
        f, x, y = p
        if f in frames:
            w, h = frames[f]["geometry"]
            return 0 <= x < w and 0 <= y < h
        return topology.is_valid_position(MapPosition(*p))
    require(all(inside(r[k]) for r in original for k in ("origin", "destination")), "preserved bounds")
    require(all(topology.active_warp_at(MapPosition(*r["origin"])) is None for r in original),
            "preserved source already active")
    pairs = mapping(original, later)
    require(not any(line in subset for _, line, *_ in pairs), "previously screened record")
    left = frontier(old, topology, allowed, visited, graph, frames, tested)
    right = frontier(later, topology, allowed, visited, graph, frames, tested)
    return dict(schema="stoneage.map-world.mapwarp-frontier.r1",
                preserved_sha256=ORIGINAL_SHA, later_git_blob=LATER_BLOB, floor_scope=len(allowed),
                prior_test_only_directions=146, prior_test_only_floors=sorted(tested),
                preserved=left, later=right,
                line_columns=["preserved_line", "later_line", "from_floor", "to_floor", "line_sha256"],
                preserved_incident_pairs=pairs,
                production_topology_changed=False, actual_arrivals=[], official_deployment_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preserved", required=True, type=Path)
    parser.add_argument("--later", required=True, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit(args.preserved, args.later)
    if args.check:
        require(result == json.loads(REPORT.read_bytes()), "frontier receipt drift")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
