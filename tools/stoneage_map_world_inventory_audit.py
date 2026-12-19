"""Reconcile the recovered PC archive, default world and isolated stack by ID.

The inputs are immutable derived records. No archive download, image extraction,
player state, topology change or assertion of deployed server membership.
Run from the repository root with python -m tools.stoneage_map_world_inventory_audit.
"""
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_recovered25_collision_router import (
    CLIENT_PROVIDER_KIND, SERVER_PROVIDER_KIND, CLIENT_EVIDENCE_CLASS, SERVER_EVIDENCE_CLASS,
)
from tools.stoneage_map_world_missing_floor_audit import (
    load_ordered_materializable_runtime_topology, pinned, prior_groups, require,
)

ROOT = Path(__file__).resolve().parents[1] / "research/recovered"
PINS = {
    "MAP-WORLD-GRAPHIC-GAP-SCOPE-CI-20261219.json": "92b4dc9fa5ed0751fff344c0e5871657592b2233",
    "MAP-WORLD-SOURCE-CENSUS-CI-20261219.json": "e21926c45e2d88c6a7f654698346bdcbb23563ef",
    "MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json": "03675ee98d391f9ef0246315b2426f2a8b721fd3",
    "MAP08-955-DAT-SOURCE-ACQUISITION-R1.json": "0dc27e9528a48847f9d9b8cbfff09c9921ab7daf",
    "STAGE-A-INDEPENDENT-RAR-MAP-PIXEL-RECOVERY-R1.json": "391eb7aa12d4772194178dacfc0b49afd042b170",
    "25-PRESERVED-BUNDLE-STATIC-INVENTORY-R1.txt": "78e8260e89928df76513799511d45c14a9e24dfc",
    "25-DAT-PROBE-R1.txt": "4d4ccbd652687d6055a7afeda3d949559a433e93",
    "25-DAT-SERVER-CROSSCHECK-R1.txt": "a119d72adf091a79ab4630852d3a1f276680cdc3",
    "MAP-WORLD-PINNED-DAT-RESIDUAL-PARTITION-20261219.json": "27f9084ec49c55c3b1d40aa5528d49ca4ca4d9bc",
    "MAP-WORLD-TWENTY-STACK-CI-20261219.json": "f3dd4f2f3ae19f2e7e1e848e1598387fa8d6cb61",
    "MAP-WORLD-TWENTY-VISUAL-CI-20261219.json": "987ebf4d38ab2ed6384d8250efad2ab758956ea2",
    "MAP-WORLD-MIXED-101-VISUAL-CI-20261219.json": "0bf5a28ed69628de1ffc99280fdf241136906e17",
    "MAP-WORLD-DUAL-COLLISION-CI-20261219.json": "025b3622a920fe36ba18bb9ca60076b588f457f6",
    "MAP-WORLD-FOUR-COLLISION-CI-20261219.json": "2e27b140524011678cbec479bebb454cee195930",
    "MAP-WORLD-TW85-155-PIXELS-CI-20261219.json": "51e1ad176c5206875479e707af9dcd31b2705a10",
    "MAP-WORLD-CN50-155-ORIGINAL-CI-20261219.json": "368bb00c73a78aae91f04b10994a6d1794333284",
    "MAP-WORLD-947-STACK-CI-20261219.json": "24235d91398f3ce3e3b83b6b28f63511640a93dc",
}


def read(name):
    return pinned(ROOT / ("STONEAGE-" + name), PINS[name])


def ci_result(name):
    receipt = json.loads(read(f"MAP-WORLD-{name}-CI-20261219.json"))
    data = receipt["result"]
    if "result_sha256" in receipt:
        raw = json.dumps(data, sort_keys=True).encode()
        require(len(raw) == receipt["result_bytes"] and sha256(raw).hexdigest() == receipt["result_sha256"],
                "Actions JSON byte identity")
    return data


def unique(pairs):
    index = {}
    for k, v in pairs:
        require(k not in index, f"duplicate identity {k}")
        index[k] = v
    return index


def dat_inventory():
    """Join the initial read and the independently decoded failures, including non-maps."""
    manifest = json.loads(read("MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json"))
    first = json.loads(read("MAP08-955-DAT-SOURCE-ACQUISITION-R1.json"))
    repair = json.loads(read("STAGE-A-INDEPENDENT-RAR-MAP-PIXEL-RECOVERY-R1.json"))
    static = read("25-PRESERVED-BUNDLE-STATIC-INVENTORY-R1.txt").decode()
    probe = read("25-DAT-PROBE-R1.txt").decode().splitlines()
    source = manifest["original_rar_sha256"]
    require(source == first["bundle"]["sha256"] == repair["archive"]["sha256"]
            and "SOURCE_BUNDLE_SHA256|" + source in probe and source in static, "mixed carriers")
    original = unique((r[1].lower(), (r[2], r[3], r[4], r[6:8]))
                      for r in manifest["original_decoded_source_rows"]
                      if r[0] == 0 and r[1].lower().endswith(".dat"))
    failed = unique((r[1].lower(), r[2:5]) for r in manifest["source_extraction_errors_not_reclassified_as_corruption"]
                    if r[0] == 0 and r[1].lower().endswith(".dat"))
    recovered = {}
    for r in repair["recovered_MAP01_failures"]:
        name = r["name"].lower()
        if r["group"] != 0 or not name.endswith(".dat"):
            continue
        require(name not in original and name not in recovered and
                failed.get(name) == [r["bytes"], r["prior_libarchive_emitted_bytes"], r["prior_libarchive_error"]],
                "unmatched DAT recovery")
        recovered[name] = (r["bytes"], r["sha256"], r["crc32"], r["dimensions"])
    require(set(recovered) == set(failed), "unaccounted extraction failures")
    merged = original | recovered
    hashes = unique((name.lower(), digest) for digest, name in re.findall(
        r"^([a-f0-9]{64})  .*/stoneage2\.5/map/([^/\n]+\.dat)$", static, re.I | re.M))
    require(hashes == {name: r[1] for name, r in merged.items()}, "static archive hash inventory")
    invalid = unique((r[1].lower(), int(r[2])) for line in probe if line.startswith("DAT_INVALID|")
                     for r in [line.split("|")])
    require(all(k in merged and merged[k][0] == n for k, n in invalid.items()), "invalid DAT identity")
    members = {k: dict(bytes=size, sha256=digest, crc32=crc)
               for k, (size, digest, crc, _) in original.items() if k not in invalid}
    require(members == first["members"], "initial DAT membership")
    valid = unique((int(Path(k).stem), v) for k, v in merged.items() if k not in invalid)
    require(all(w > 0 and h > 0 and size == 8 + 6*w*h for size, _, _, (w, h) in valid.values()),
            "three-plane dimensions")
    cells = sum(w*h for _, _, _, (w, h) in valid.values())
    for field, count in (("FILE_COUNT", len(merged)), ("INVALID_COUNT", len(invalid)),
                         ("VALID_COUNT", len(valid)), ("TOTAL_CELLS", cells)):
        require(f"DAT_{field}|{count}" in probe, "probe mismatch: " + field)
    gaps = {int(Path(line.split("|")[1]).stem) for line in probe if line.startswith("GRAPHIC_UNRESOLVED_FILE|")}
    return valid, {int(Path(k).stem) for k in recovered}, gaps, cells


def by_floor(result):
    return unique((row["floor"], row) for row in result["rows"])


def physical_aliases():
    scan = ci_result("CN50-155-ORIGINAL")
    later = unique((r["alias"], r["candidates"]) for r in ci_result("TW85-155-PIXELS")["rows"])
    rows = unique((r["alias"], r) for r in scan["rows"])
    require(rows.keys() == later.keys() and scan["source_413_files_rehashed"] and not scan["duplicates"],
            "physical inventory scope")
    absent = set()
    for key, row in rows.items():
        matches = row["candidates"]
        require(len(matches) == row["full_ADRN_match_count"] <= 1 and len(later[key]) == 1, "physical count")
        if not matches:
            absent.add(key)
            continue
        c = matches[0]
        require(c["saved_effective_reference_match"] and all(c["effective_reference_field_checks"].values())
                and c["status"] == "STRICT_INDEXED_PIXELS" and all(c[field] == later[key][0][field]
                for field in ("attr_sha256", "record_sha256", "rd_sha256", "indices_sha256",
                              "width", "height", "xoff", "yoff", "index")), "physical alias mismatch")
    require(absent == set(scan["absent_from_full_cn50"]) and
            rows.keys() - absent == set(scan["qualified_dual_source_aliases"]), "physical partition")
    return set(rows), absent


def check_stack(dat, stack):
    require(stack["actual_stack_constructed"] and stack["old_maps_and_warps_unchanged"]
            and stack["original_metadata_unchanged"] and stack["birth_seeds_verified"] == 4
            and not stack["production_bootstrap_changed"] and not stack["actual_arrivals"]
            and not stack["cross_version_native25_proof"] and not stack["raw_assets_published"],
            "candidate boundary")
    routes = by_floor(stack)
    twenty, mixed = by_floor(ci_result("TWENTY-VISUAL")), by_floor(ci_result("MIXED-101-VISUAL"))
    dual, four = by_floor(ci_result("DUAL-COLLISION")), by_floor(ci_result("FOUR-COLLISION"))
    require(not twenty.keys() & mixed.keys() and routes.keys() == twenty.keys() | mixed.keys()
            and not dual.keys() & four.keys() and mixed.keys() == dual.keys() | four.keys(), "stack partition")
    aliases, absent = physical_aliases()
    require(set().union(*(r["original_collision_missing"] for r in mixed.values())) == aliases and
            {f for f, r in mixed.items() if absent.intersection(r["original_collision_missing"])} == four.keys(),
            "cross-version scope")
    require(len(mixed) == stack["exact_prior_hit_grids_replayed"], "hit grid count")
    hits = dual | four
    for f, row in (twenty | mixed).items():
        route = routes[f]
        require((row["source_sha256"], row["geometry"]) == (dat[f][1], dat[f][3]) and
                route["full_DAT_planes"] and route["allowed"] + route["blocked"] == 64, "DAT or query drift")
        kind, role = CLIENT_PROVIDER_KIND, CLIENT_EVIDENCE_CLASS
        if f in {5580, 30607}:
            kind, role = SERVER_PROVIDER_KIND, SERVER_EVIDENCE_CLASS
        elif f in mixed:
            role = "CROSS_VERSION_ATTR_RECONSTRUCTION_CANDIDATE_NOT_NATIVE25"
        require((route["source_kind"], route["evidence_class"]) == (kind, role), "source class drift")
        expected_hit = hits[f]["hit_sha256"] if f in hits else None
        require(route["hit_sha256"] == expected_hit, "hit grid mismatch")
        if f in hits:
            require(hits[f]["source_sha256"] == dat[f][1] and hits[f]["geometry"] == dat[f][3] and
                    set(row["original_collision_missing"]) == set(row["late_visual_aliases"]),
                    "mixed DAT binding")
    return set(routes)


def server_hashes():
    inventory = read("25-PRESERVED-BUNDLE-STATIC-INVENTORY-R1.txt").decode()
    return unique((path.casefold(), digest) for digest, path in re.findall(
        r"^([a-f0-9]{64})  .*/gmsv/data/map/([^\n]+)$", inventory, re.I | re.M))


def source_partition(dat, combined):
    """The prior text names only the 40 largest gaps. Use all rows from the source census."""
    c = ci_result("SOURCE-CENSUS")
    require(not c["raw_assets_published"] and not c["new_arrivals"] and not c["topology_changed"]
            and not c["selected_server_variants"] and not c["native_collision_verified"], "source boundary")
    servers = unique((r["floor"], r) for r in c["outside_server_only"])
    clients = unique((r["floor"], r) for r in c["outside_client"])
    server_only = set(c["server_only_ids"])
    require(servers.keys() == server_only - combined and not (server_only & dat.keys())
            and server_only & combined == combined - dat.keys() and clients.keys() == dat.keys() - combined
            and c["union_ids"] == len(dat) + len(server_only), "disjoint census partitions")
    known = set(server_hashes().values())
    copies = [x["sha256"] for row in servers.values() for x in row["copies"]]
    require(len(set(copies)) == len(copies) and set(copies) <= known and
            all(row["copies"] for row in servers.values()), "server copy identity")
    require(all(bool(row["client_hit_sha256"]) == (row["missing_count"] == row["conflict_count"] == 0)
                for row in clients.values()), "incomplete collision metadata")
    return dict(server_only_outside=sorted(servers),
                multiple_server_copies=sorted(f for f, r in servers.items() if len(r["copies"]) > 1),
                server_only_with_local_create=sorted(f for f, r in servers.items() if r["local_create_count"]),
                client_collision_candidates=sorted(f for f, r in clients.items() if r["client_hit_sha256"]),
                client_missing_attributes=sorted(f for f, r in clients.items() if r["missing_count"]),
                client_conflicting_attributes=sorted(f for f, r in clients.items() if r["conflict_count"]),
                client_also_has_server_copy=c["outside_client_with_server"],
                distinct_absent_aliases=len(c["absent_aliases"]))


def complete_gap_scope(runtime, added, census):
    """Rebuild the source job's full result with the small extension to the accepted census."""
    delta = json.loads(read("MAP-WORLD-GRAPHIC-GAP-SCOPE-CI-20261219.json"))
    require(delta["prior_blob"] == PINS["MAP-WORLD-SOURCE-CENSUS-CI-20261219.json"],
            "graphic census predecessor")
    prior = ci_result("SOURCE-CENSUS")
    scope = delta["graphic_scope"]
    raw = json.dumps(dict(prior, graphic_scope=scope), sort_keys=True).encode()
    require(len(raw) == delta["result_bytes"] and sha256(raw).hexdigest() == delta["result_sha256"],
            "full graphic census result drift")
    original = set(scope["original_client_ids_with_missing_graphics"])
    base = set(runtime.topology.maps)
    require(scope["full_probe"] and len(original) == 156 and
            sorted(original & base) == scope["default_dat_with_missing_graphics"] and
            sorted(original & added) == scope["isolated_additions_with_missing_graphics"] and
            original & added == by_floor(ci_result("MIXED-101-VISUAL")).keys() and
            sorted(original - base - added) == scope["remaining_with_missing_graphics"] and
            sorted(original - base - added) == census["client_missing_attributes"],
            "whole graphic census partition")
    stable = set(runtime.base.extension.stable_world.by_floor)
    return dict(dat_ids_with_original_graphic_gaps=len(original),
                default_uses_client_dat=sorted(original & stable),
                default_uses_server_layers=sorted((original & base) - stable),
                candidate_addition_count=len(original & added),
                outside_candidate_count=len(original - base - added))


def audit():
    dat, recovered, gaps, cells = dat_inventory()
    stack = ci_result("947-STACK")
    added = check_stack(dat, stack)
    runtime = load_ordered_materializable_runtime_topology()
    base = set(runtime.topology.maps)
    stable = runtime.base.extension.stable_world.by_floor
    require(all((r.map_sha256, [r.width, r.height]) == (dat[k][1], dat[k][3]) for k, r in stable.items()),
            "default DAT drift")
    combined = base | added
    seen, _ = prior_groups()
    require(len(base) == stack["base_count"] and not base & added and len(combined) == stack["candidate_count"]
            and seen <= base, "base, candidate and observation scope")
    residual = json.loads(read("MAP-WORLD-PINNED-DAT-RESIDUAL-PARTITION-20261219.json"))
    held = {r["floor"] for r in residual["remaining"] if r["kind"] == "LATE_VISUAL_ONLY"}
    outside = dat.keys() - combined
    groups = dict(divergent_server=[130], original_adrn_gap=sorted(gaps), late_visual_only=sorted(held),
                  recovered_needing_screen=sorted((outside & recovered) - gaps))
    require(set(unique((f, None) for group in groups.values() for f in group)) == outside, "gap partition")
    counts = {r[1]: int(r[2]) for line in read("25-DAT-SERVER-CROSSCHECK-R1.txt").decode().splitlines()
              if line.startswith("COUNT|") for r in [line.split("|")]}
    require(counts["dat_valid_numeric"] == len(dat) == counts["matched_id"] + counts["no_server_id"],
            "server/DAT denominator")
    # The crosscheck publishes totals, not the full server-only ID list.
    server_only = counts["server_unique_ids"] - counts["matched_id"]
    union_size = len(dat) + server_only
    census = source_partition(dat, combined)
    require(len(census["server_only_outside"]) == server_only - len(combined - dat.keys()),
            "server-only aggregate drift")
    return dict(schema="stoneage.map-world.inventory-audit.r1", valid_client_dat=len(dat), cells=cells,
                distinct_dat_hashes=len({r[1] for r in dat.values()}), recovered_count=len(recovered),
                recovered_default=sorted(recovered & base), recovered_outside=sorted(recovered - base),
                default=len(base), default_with_dat=len(base & dat.keys()), isolated_additions=len(added),
                candidate=len(combined), candidate_with_dat=len(combined & dat.keys()),
                server_backed_without_dat=sorted(combined - dat.keys()), prior_index_groups=groups,
                prior_sample_is_complete=False, source_census=census,
                graphic_scope=complete_gap_scope(runtime, added, census),
                previous_distinct_including_fixtures=len(seen), client_server_union_count_only=union_size,
                server_only_outside_candidate_count=server_only - len(combined - dat.keys()),
                new_arrivals=[], active_edges_added=0, static_only=True, original_runtime_verified=False)


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True, indent=2))
