"""Read-only direction and landing audit for the 121 candidate IDs.

Compare archived CREATE, geometry, DAT and WarpMan evidence. The optimistic
floor graph ignores all eligibility, movement, team and event conditions.
It is never passed to the application, path planner or save system.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path

from tools.stoneage_dat_probe import EVENT_MASK, EVENT_NAMES
from tools.stoneage_map_world_inventory_audit import ROOT, by_floor, ci_result, unique
from tools.stoneage_map_world_missing_floor_audit import (
    CREATE_ORDER_REPORT_REF, GEOMETRY, WARP, char_index, closure, links,
    load_ordered_materializable_runtime_topology, pinned, pinned_json, prior_groups,
    read_pinned, require,
)


def static_routes(char, dungeon, king):
    """Ordinal and position must agree at the same file revision.

    The dungeon survey ends each byte interval one byte before CHAR01.
    Do not claim identical block hashes or infer the extra byte's value.
    """
    sources = {r[0]: r[1:3] for r in char["source_files"]}
    blocks = unique(((r[0], r[1]), r) for r in char["create_rows"])
    d = dungeon["original_create_source"]
    path = "genout/dungeon03.create"
    require(d["source_path"].endswith("/npc/" + path) and sources[path] == [d["bytes"], d["sha256"]] and
            dungeon["original_parent_archive"]["sha256"] == char["original_rar_sha256"],
            "dungeon source identity")
    rows = dungeon["static_warp_creates"]
    require(len(rows) == d["static_active_blocks"] == 13, "dungeon block count")
    for i, row in enumerate(rows):
        c = blocks[path, i]
        start, end = row["original_create_block_byte_interval_halfopen"]
        require(row["create_order"] == i + 1 and c[2:4] == [start, end + 1]
                and c[5] == row["source_floorid"] and c[7] == row["source_xy"]*2 and c[8] is None
                and c[11] == row["original_enemy_kind"] == "npcgen_warp", "dungeon placement")
        yield (c[5], *row["source_xy"]), (row["target_floorid"], *row["target_xy"])
    path = "genout/kingwarp.create"
    require(king["source_file"] == "npc/" + path and
            sources[path] == [king["source_file_bytes"], king["source_file_sha256"]], "king source identity")
    require(len(king["original_create_rows"]) == 309, "king block count")
    for i, row in enumerate(king["original_create_rows"]):
        c = blocks[path, i]
        require(row[0] == i+1 and row[1:4] == c[2:5] and c[5] == row[4] and c[7] == row[5:7]*2
                and c[8] is None and c[11] == "npcgen_warp", "king block or placement")
        yield tuple(row[4:7]), tuple(row[7:10])


def conditional_routes(char, warp, added):
    sources = {r[0]: r[2] for r in char["source_files"]}
    blocks = unique(((r[0], r[1]), r) for r in char["create_rows"])
    segments = defaultdict(list)
    for r in warp["source_control_segments"]:
        segments[r["script_path"]].append(r)
    for ref in warp["source_create_references"]:
        path, script = ref["source_create_path"], ref["original_source_script_path"]
        if path.startswith("my/") or script.startswith("my/"):
            continue
        for seg in segments[script]:
            for target in seg["source_warp_coordinate_triples"]:
                if ref["floor_id"] not in added and target[0] not in added:
                    continue
                c = blocks[path, ref["source_create_brace_ordinal"]]
                require(c[5] == ref["floor_id"] and sources[path] == ref["source_create_sha256"]
                        and sources[script] == ref["original_source_script_sha256"] == seg["original_file_sha256"]
                        and [script, "EXACT_SAME_NPC_SUBTREE_PATH", sources[script]] in c[15],
                        "conditional placement or script identity")
                require(c[7] and c[7][:2] == c[7][2:] and c[8] is None, "ambiguous gate origin")
                yield (c[5], *c[7][:2]), tuple(target)


def landing_audit(runtime, dungeon, prior, base_route_sources):
    evidence = json.loads(pinned(ROOT / "STONEAGE-MAP-WORLD-OUTSIDE-826-FULL-CI-20261219.json",
                                 "9de120d47c4a124698b64f185aad52eb18223fc5"))["floor40"]
    require(dungeon["original_DATs"]["40"]["original_DAT_sha256"] == evidence["dat_sha256"]
            == by_floor(ci_result("TWENTY-VISUAL"))[40]["source_sha256"], "floor 40 DAT identity")
    inbound = unique(((r["source_floorid"], *r["source_xy"], *r["target_xy"]), r["target_anchor"])
                     for r in dungeon["static_warp_creates"] if r["target_floorid"] == 40)
    quarantine = [(r.source_floor, *r.source_rect[:2], r.destination.x, r.destination.y)
                  for r in runtime.base.quarantined_warps if r.destination.floor_id == 40
                  and r.source_rect[:2] == r.source_rect[2:] and not r.conditional_time]
    require(sorted(inbound) == sorted(quarantine) == sorted(map(tuple, evidence["raw_inbound"])),
            "quarantined ingress disagreement")
    screens = unique((tuple(r["start"]), r) for r in evidence["landing_geometry"])
    back = {(r["source_floorid"], *r["source_xy"]): (r["target_floorid"], *r["target_xy"])
            for r in dungeon["static_warp_creates"] if r["source_floorid"] == 40}
    origin_events = {}
    for r in dungeon["static_warp_creates"]:
        if r["target_floorid"] == 40:
            values = r["source_anchor"]["original_DAT_three_plane_values_at_xy"]
            origin_events[r["source_floorid"]] = None if values is None else EVENT_NAMES[values[2] & EVENT_MASK]
    results = []
    for (f, x, y, u, v), anchor in sorted(inbound.items()):
        require(anchor["in_bounds"] and (f, x, y) not in base_route_sources, "landing or existing source conflict")
        low = anchor["original_DAT_three_plane_values_at_xy"][2] & EVENT_MASK
        screen = screens[u, v]
        if low:
            require(not screen["start_plain_walkable"] and not screen["reaches_gate_neighbor"],
                    "event cell counted as a plain approach")
        results.append(dict(origin=f, observed_floor=f in prior, source_event=origin_events[f],
                            landing=[u, v], event=EVENT_NAMES[low],
                            exact_reverse_record=back.get((40, u, v)) == (f, x, y),
                            plain_screen_to_gate_neighbor=screen["reaches_gate_neighbor"]))
    return results


def audit():
    prior, previous = prior_groups()
    read_pinned(GEOMETRY)
    pinned(Path(CREATE_ORDER_REPORT_REF), previous["topology_inputs"]["create_order_git_blob"])
    runtime = load_ordered_materializable_runtime_topology()
    base = runtime.topology
    added = set(by_floor(ci_result("947-STACK")))
    sizes = {f: (d.width, d.height) for f, d in base.maps.items()}
    for name in ("TWENTY-VISUAL", "MIXED-101-VISUAL"):
        sizes.update({f: row["geometry"] for f, row in by_floor(ci_result(name)).items()})
    require(set(sizes) - base.maps.keys() == added and len(added) == 121, "candidate geometry")
    dungeon = json.loads(pinned(ROOT / "STONEAGE-INTEGRATION80-DUNGEON03-NPC-WARP-DAT-SOURCE-R1.json",
                                "af8bfb07a1446cde2cdd727a57e032c6b77cc13b"))
    king = json.loads(pinned(ROOT / "STONEAGE-INTEGRATION109-KINGWARP-ORIGINAL-STATIC-ROUTES-R1.json",
                             "4003d12469b7862a04f10479b3382272077049f2"))
    char, warp = char_index(), pinned_json(WARP)
    counts = Counter(r[5] for r in char["create_rows"] if r[5] in added and not r[0].startswith("my/"))
    ordinary = defaultdict(set)
    sources = set()
    for edge in base.legacy_warps:
        if edge.active and edge.time_token is None:
            ordinary[edge.source.floor_id].add(edge.destination.floor_id)
            sources.add((edge.source.floor_id, edge.source.x, edge.source.y))
    gates, _ = links(base, warp)
    graph = {f: ordinary[f] | gates.get(f, set()) for f in base.maps}
    indexed = closure(graph, prior)
    # Count individual records separately from distinct directed pairs.
    stats = Counter()
    for kind, routes in (("classic", static_routes(char, dungeon, king)),
                         ("conditional", conditional_routes(char, warp, added))):
        for start, end in routes:
            a, b = start[0], end[0]
            if a not in added and b not in added:
                continue
            for f, x, y in (start, end):
                require(f in sizes and 0 <= x < sizes[f][0] and 0 <= y < sizes[f][1], "out of bounds")
            stats[kind, a, b] += 1
            graph.setdefault(a, set()).add(b)
    landings = landing_audit(runtime, dungeon, prior, sources)
    reachable = closure(graph, prior)
    incoming = {b for _, a, b in stats if b in added and a != b}
    return dict(schema="stoneage.map-world.candidate-links.r1", local_create_counts=dict(counts),
                no_local_create_count=len(added - counts.keys()),
                directed_records=[[k, a, b, n] for (k, a, b), n in sorted(stats.items())],
                external_incoming_ids=sorted(incoming), no_incoming_record_count=len(added - incoming),
                floor40_landings=landings, previous_distinct_including_fixtures=len(prior),
                indexed_prior_closure=len(indexed), candidate_ids_on_optimistic_paths=sorted(reachable & added),
                additional_base_floor_ids_on_optimistic_paths=sorted((reachable - indexed) & base.maps.keys()),
                dungeon_interval_end_delta=1, dungeon_block_hash_equality_claimed=False,
                gate_conditions_evaluated=False, native_arrival_behavior_verified=False,
                new_active_edges=0, new_verified_arrivals=[])


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
