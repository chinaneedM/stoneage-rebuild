"""Reconcile a fixed 826-floor evidence snapshot. Static floor relations only.

A gate joins *records*, never sessions. The number of gate references is a
lower bound in this index, not a claim about play, eligibility or travel cost.
"""
from collections import Counter, defaultdict
from hashlib import sha1
import json
from pathlib import Path

from tools.stoneage_map_world_chatroom_approach import require
from tools.stoneage_map_world_region_frontier import GEOMETRY, ROOT, read_pinned
from tools.stoneage_map_world_gate_sources import CHAR_BLOB, char_index
from tools.stoneage_map_world_regional_transport_frontier import WARP, pinned_json, PINS
from tools.stoneage_ordered_runtime_world_topology import (
    CREATE_ORDER_REPORT_REF, load_ordered_materializable_runtime_topology,
)
from tools.stoneage_singleplayer_domain import MapPosition


RECEIPTS = {
    "REGIONAL-REPLAY-20261218": "12f83ce09e60ab4efcdae544638f969462661edc",
    "REGIONAL-OUTER-RETURN-20261218": "13783d68efaf5b0f53c5832f581405271cc60065",
    "REGIONAL-ENTRY-AUDIT-20261219": "114757e13d8229c8bb33b0ac79bd6bc29bd161a3",
}


def pinned(path, expected):
    data = path.read_bytes()
    require(sha1(b"blob %d\0" % len(data) + data).hexdigest() == expected, "snapshot changed")
    return data


def prior_groups():
    first, second, third = [json.loads(pinned(ROOT / f"STONEAGE-MAP-WORLD-{name}.json", blob))
                            for name, blob in RECEIPTS.items()]
    groups = [*first["disjoint_floor_groups"].values(), second["new_floor_ids"], third["observed_delta_ids"]]
    seen = set()
    for ids in groups:
        require(len(set(ids) - seen) == len(ids), "duplicate observation in disjoint groups")
        seen.update(ids)
    require(len(seen) == third["combined_distinct_including_fixtures"] == 321, "receipt total drift")
    return seen, third


def links(topology, warp):
    """Bind each branch to matching hashes, ignoring zero and noncanonical destinations."""
    refs = defaultdict(list)
    for r in warp["source_create_references"]:
        refs[r["original_source_script_path"]].append(r)
    edges = defaultdict(set)
    counts = Counter()
    for row in warp["source_control_segments"]:
        script = row["script_path"]
        for ref in refs[script]:
            src = ref["floor_id"]
            require(ref["original_source_script_sha256"] == row["original_file_sha256"], "mixed script revisions")
            for target in row["source_warp_coordinate_triples"]:
                if script.startswith("my/") or ref["source_create_path"].startswith("my/"):
                    counts["custom"] += 1
                elif src not in topology.maps or target[0] not in topology.maps:
                    counts["noncanonical"] += 1
                elif not topology.is_valid_position(MapPosition(*target)):
                    counts["out_of_bounds"] += 1
                elif src == target[0]:
                    counts["same_floor"] += 1
                else:
                    edges[src].add(target[0])
                    counts["indexed_cross_floor"] += 1
    return edges, dict(counts)


def closure(graph, starts):
    reached = set(starts)
    stack = list(reached)
    while stack:
        for dst in graph.get(stack.pop(), ()):
            if dst not in reached:
                reached.add(dst)
                stack.append(dst)
    return reached


def source_components(missing, graph):
    """Components with no incoming edge from another missing component."""
    forward = {k: set(graph.get(k, ())) & missing for k in missing}
    reverse = defaultdict(set)
    for a, neighbors in forward.items():
        for b in neighbors:
            reverse[b].add(a)
    left, roots = set(missing), []
    while left:
        f = min(left)
        ancestors = closure(reverse, {f})
        component = closure(forward, {f}) & ancestors
        if not ancestors - component:
            roots.append(sorted(component))
        left -= component
    return sorted(roots, key=lambda ids: (-len(ids), ids[0]))


def partition(universe, seen, ordinary, gates):
    require(seen <= universe, "observation outside inventory")
    base = closure(ordinary, seen)
    require(base <= universe, "ordinary relation outside inventory")
    direct = {b for a in seen for b in gates.get(a, ())} - base
    local = {b: sorted(closure(ordinary, {b}) - base) for b in sorted(direct)}
    cumulative, layers = base, []
    while True:
        candidates = {b for a in cumulative for b in gates.get(a, ())} - cumulative
        if not candidates:
            break
        added = closure(ordinary, candidates) - cumulative
        require(added <= universe, "gate relation outside inventory")
        layers.append(dict(minimum_indexed_gates=len(layers)+1, destinations=sorted(candidates),
                           floor_ids=sorted(added)))
        cumulative = cumulative | added
    missing = universe - cumulative
    graph = {k: set(ordinary.get(k, ())) | set(gates.get(k, ())) for k in universe}
    roots = source_components(missing, graph)
    require(closure(graph, seen) == cumulative, "layer coverage differs from union graph")
    require(closure(graph, {r[0] for r in roots}) >= missing, "missing source component")
    return dict(inventory=len(universe), previous_distinct_including_fixtures=len(seen),
                missing_before=len(universe-seen), ordinary_only=sorted(base-seen),
                ordinary_boundary_pairs=sorted([a,b] for a in seen for b in ordinary.get(a, ()) if b not in seen),
                direct_gate_ordinary_groups=local,
                direct_gate_unique_count=len(set().union(*local.values())),
                gate_layers=layers, outside_both_indexes_from_prior=sorted(missing),
                upstream_components_outside_both_indexes=roots)


def audit():
    seen, report = prior_groups()
    read_pinned(GEOMETRY)
    pinned(Path(CREATE_ORDER_REPORT_REF), report["topology_inputs"]["create_order_git_blob"])
    topology = load_ordered_materializable_runtime_topology().topology
    ordinary = defaultdict(set)
    for edge in topology.legacy_warps:
        if edge.active and edge.time_token is None:
            ordinary[edge.source.floor_id].add(edge.destination.floor_id)
    gates, counts = links(topology, pinned_json(WARP))
    result = partition(set(topology.maps), seen, ordinary, gates)
    # A missing local CREATE block does not imply absence of an outside entrance.
    remaining = set(result["outside_both_indexes_from_prior"])
    records = {r[5] for r in char_index()["create_rows"] if not r[0].startswith("my/")}
    result["remaining_local_create_record"] = dict(
        with_noncustom_path=sorted(remaining & records), without_noncustom_path=sorted(remaining - records))
    return dict(schema="stoneage.map-world.missing-floor-audit.r1", receipts=RECEIPTS,
                inputs=dict(**report["topology_inputs"], warp_index_git_blob=PINS[WARP], char_blob=CHAR_BLOB),
                reference_target_counts=counts, static_only=True, new_active_edges=0,
                newly_verified_floor_ids=[], origin_verified=False, predicates_evaluated=False,
                ordinary_includes_timed=False, **result)


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
