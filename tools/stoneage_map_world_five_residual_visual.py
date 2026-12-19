"""Qualify the five remaining complete-collision DATs without selecting a server variant."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_map_world_inventory_audit import ci_result, dat_inventory, server_hashes, unique
from tools.stoneage_map_world_twenty_visual_candidate import render_candidates, require
from tools.stoneage_map_world_twenty_stack_extension import compare
from tools.stoneage_server_static_map import parse_ls2map, parse_mapset_collision_profile

FLOORS = frozenset((130, 703, 707, 999, 7450))
EXPECTED_SERVER_COUNTS = {130: 2, 703: 0, 707: 0, 999: 1, 7450: 0}


def candidate_rows(census):
    rows = {r["floor"]: r for r in census["outside_client"]
            if r["client_hit_sha256"] is not None}
    require(set(rows) == FLOORS and all(r["missing_count"] == r["conflict_count"] == 0
                                     for r in rows.values()), "five collision source partition")
    require(set(census["outside_client_with_server"]) == {130, 999}, "server overlap changed")
    return rows


def server_comparisons(server, originals, expected):
    paths = unique((p.relative_to(server).as_posix().casefold(), p)
                   for p in server.rglob("*") if p.is_file())
    require(paths.keys() == expected.keys(), "server membership")
    mapset_raw = paths["mapset.txt"].read_bytes()
    require(sha256(mapset_raw).hexdigest() == expected["mapset.txt"], "mapset identity")
    mapset = parse_mapset_collision_profile(mapset_raw)
    grouped = {f: [] for f in FLOORS}
    for name, path in sorted(paths.items()):
        with path.open("rb") as stream:
            header = stream.read(8)
        if len(header) != 8 or header[:6] != b"LS2MAP":
            continue
        floor = int.from_bytes(header[6:8], "big")
        if floor not in FLOORS:
            continue
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        require(digest == expected[name], "server variant identity")
        row = dict(path=name, sha256=digest)
        try:
            parsed = parse_ls2map(raw)
        except ValueError:
            row.update(valid=False)
        else:
            require(parsed.floor_id == floor, "server floor ID")
            td, od = compare(originals[str(floor)+".dat"], parsed)
            row.update(valid=True, geometry=[parsed.width, parsed.height],
                       tile_diff_cells=td, object_diff_cells=od,
                       missing_mapset_entries=len(parsed.used_image_ids-mapset.images.keys()))
        grouped[floor].append(row)
    require({f: sum(r["valid"] for r in rows) for f, rows in grouped.items()}
            == EXPECTED_SERVER_COUNTS, "valid server variant counts")
    require(len({r["sha256"] for r in grouped[130] if r["valid"]}) == 2, "130 variants collapsed")
    return [dict(floor=f, copies=grouped[f], selected_server_variant=None)
            for f in sorted(grouped)]


def run(client, server, adrn, real, palette):
    prior = candidate_rows(ci_result("SOURCE-CENSUS"))
    dat, _, _, _ = dat_inventory()
    paths = unique((p.name.casefold(), p) for p in client.iterdir()
                   if p.is_file() and p.suffix.casefold() == ".dat")
    pins = {str(f)+".dat": dat[f][:2] for f in FLOORS}
    originals = {name: paths[name].read_bytes() for name in pins}
    visual = render_candidates(originals, pins, adrn, real, palette)
    rows = {r["floor"]: r for r in visual["rows"]}
    require(rows.keys() == prior.keys() and all(
        r["hit_sha256"] == prior[f]["client_hit_sha256"] and r["client_collision_candidate"]
        and r["geometry"] == dat[f][3] for f, r in rows.items()), "prior hit grid or DAT drift")
    return dict(schema="stoneage.map-world.five-residual-visual.r1",
                visual=visual, server_comparisons=server_comparisons(server, originals, server_hashes()),
                native_collision_verified=False, selected_server_variants=[], new_arrivals=[],
                production_topology_changed=False, raw_assets_published=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("client", "server", "adrn", "real", "palette"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.client,args.server,args.adrn,args.real,args.palette),sort_keys=True))
