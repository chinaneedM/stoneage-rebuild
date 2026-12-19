"""Source-side counterpart to the offline inventory audit.

Read a verified local preservation tree. Emit only identities and diagnostic
metadata. No rendering, server variant selection, route changes or save writes.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_client_hitmap_core import build_client_hit_map
from tools.stoneage_dat_probe import EVENT_MASK, analyze, parse_dat
from tools.stoneage_map_world_gate_sources import char_index
from tools.stoneage_map_world_inventory_audit import (
    by_floor, ci_result, dat_inventory, load_ordered_materializable_runtime_topology, read, require, server_hashes, unique,
)
from tools.stoneage_map_world_floor40_qualification import collision_signatures
from tools.stoneage_recovered25_client_collision_provider import _profile_from_recovered25_adrn
from tools.stoneage_server_static_map import parse_ls2map, parse_mapset_collision_profile


def server_inventory(root, expected):
    files = unique((p.relative_to(root).as_posix().casefold(), p) for p in root.rglob("*") if p.is_file())
    require(files.keys() == expected.keys(), "server file membership")
    raw_mapset = files["mapset.txt"].read_bytes()
    require(sha256(raw_mapset).hexdigest() == expected["mapset.txt"], "mapset hash")
    mapset = parse_mapset_collision_profile(raw_mapset)
    valid = defaultdict(list)
    rejected = []
    for key, path in sorted(files.items()):
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == expected[key], "server source hash")
        if not raw.startswith(b"LS2MAP"):
            continue
        try:
            m = parse_ls2map(raw)
        except ValueError:
            rejected.append(expected[key])
            continue
        valid[m.floor_id].append(dict(sha256=m.payload_sha256, geometry=[m.width, m.height],
                                     missing_mapset_entries=len(m.used_image_ids - mapset.images.keys())))
    return dict(valid), rejected


def client_inventory(root, dat, inspect_ids):
    files = unique((p.name.casefold(), p) for p in root.iterdir()
                   if p.is_file() and p.suffix.casefold() == ".dat")
    expected = unique((int(Path(name).stem), path) for name, path in files.items()
                      if Path(name).stem.isdecimal() and path.stat().st_size > 0)
    require(expected.keys() == dat.keys() and inspect_ids <= dat.keys(), "client DAT membership")
    planes = {}
    for f, path in sorted(expected.items()):
        size, digest, _, geometry = dat[f]
        require(path.stat().st_size == size and sha256(path.read_bytes()).hexdigest() == digest,
                "client DAT hash")
        w, h, t, p, e = parse_dat(path)
        require([w, h] == geometry and len(t) == len(p) == len(e) == w*h, "DAT planes")
        if f in inspect_ids:
            planes[f] = (w, h, t, p, e)
    return planes


def screen_client(planes, adrn):
    profile = _profile_from_recovered25_adrn(adrn)
    aliases = {f: {v for v in set(t) | set(p) if v > 99 or 60 <= v <= 79}
               for f, (_, _, t, p, _) in planes.items()}
    signatures, _ = collision_signatures(adrn.read_bytes(), set().union(*aliases.values()))
    rows, absent, landing = [], set(), []
    for f, (w, h, t, p, e) in sorted(planes.items()):
        missing = aliases[f] - signatures.keys()
        conflicts = {a for a in aliases[f] if len(signatures.get(a, ())) > 1}
        hit = None
        if not missing and not conflicts:
            hit = build_client_hit_map(width=w, height=h, tile=t, parts=p, event=e, profile=profile)
        if f == 40:
            require(hit is not None and sha256(bytes(hit.cells)).hexdigest() ==
                    by_floor(ci_result("TWENTY-VISUAL"))[40]["hit_sha256"], "floor 40 grid")
            for x, y in ((1, 9), (11, 18), (12, 1), (6, 3)):
                landing.append(dict(xy=[x, y], event_low=e[y*w+x] & EVENT_MASK,
                                    client_hit=hit.value_at(x, y), blocked=hit.blocked_at(x, y)))
            continue
        absent.update(missing)
        rows.append(dict(floor=f, missing_count=len(missing), conflict_count=len(conflicts),
                         client_hit_sha256=sha256(bytes(hit.cells)).hexdigest() if hit else None))
    return rows, sorted(absent), landing


def full_graphic_scope(report, base, candidate, old_sample):
    """Use the full probe result before its text formatter truncates the ranked list."""
    rows = report["graphic_unresolved_files"]
    ordered = [int(Path(r["name"]).stem) for r in rows]
    require(len(set(ordered)) == len(ordered), "duplicate graphic gap ID")
    facts = set(read("25-DAT-PROBE-R1.txt").decode().splitlines())
    require(f"GRAPHIC_UNRESOLVED_FILE_COUNT|{len(rows)}" in facts
            and set(ordered[:len(old_sample)]) == set(old_sample), "graphic gap source total or sample")
    for layer in ("tile", "parts"):
        total = sum(r[layer + "_refs"] for r in rows)
        require(f"{layer.upper()}_GRAPHICS_UNRESOLVED_REFS|{total}" in facts, "graphic reference count")
    ids = set(ordered)
    return dict(original_client_ids_with_missing_graphics=sorted(ids),
                default_dat_with_missing_graphics=sorted(ids & base),
                isolated_additions_with_missing_graphics=sorted(ids & (candidate - base)),
                remaining_with_missing_graphics=sorted(ids - candidate),
                previous_named_sample_size=len(old_sample), full_probe=True)


def census(client, server, adrn):
    dat, recovered, gaps, _ = dat_inventory()
    runtime = load_ordered_materializable_runtime_topology()
    base = set(runtime.topology.maps)
    candidate = base | by_floor(ci_result("947-STACK")).keys()
    expected = server_hashes()
    servers, rejected = server_inventory(server, expected)
    require(len(expected) == 723 and len(servers) == 710 and sum(map(len, servers.values())) == 714,
            "server inventory differs from full archive crosscheck")
    require(len(dat.keys() & servers.keys()) == 637 and candidate <= dat.keys() | servers.keys(),
            "client/server overlap or candidate scope")
    outside = dat.keys() - candidate
    server_only = servers.keys() - dat.keys()
    remainder = server_only - candidate
    require(len(outside) == 55 and len(remainder) == 66 and not outside & remainder, "residual scope")
    planes = client_inventory(client, dat, outside | {40})
    clients, missing, landing = screen_client(planes, adrn)
    counts = Counter(r[5] for r in char_index()["create_rows"] if not r[0].startswith("my/"))
    summary = dict(schema="stoneage.map-world.source-census.r1", checked_client_dat=len(dat),
                checked_server_files=len(expected), valid_server_ids=len(servers),
                valid_server_files=sum(map(len, servers.values())), invalid_header_matches=rejected,
                duplicate_server_ids=sorted(f for f in servers if len(servers[f]) > 1),
                union_ids=len(dat.keys() | servers.keys()), server_only_ids=sorted(server_only),
                outside_server_only=[dict(floor=f, copies=servers[f], local_create_count=counts[f])
                                     for f in sorted(remainder)],
                outside_client_with_server=sorted(outside & servers.keys()),
                outside_client=clients, absent_aliases=missing, floor40_landing_diagnostics=landing,
                independently_recovered_without_old_graphic_gap=sorted((outside & recovered) - gaps),
                selected_server_variants=[], native_collision_verified=False,
                new_arrivals=[], topology_changed=False, raw_assets_published=False)
    require(summary == ci_result("SOURCE-CENSUS"), "prior inventory replay changed")
    graphic = full_graphic_scope(analyze(client, adrn), base, candidate, gaps)
    require(set(graphic["original_client_ids_with_missing_graphics"]) <= dat.keys(),
            "graphic gap outside DAT scope")
    return dict(summary, graphic_scope=graphic)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("client", "server", "adrn"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(census(args.client, args.server, args.adrn), sort_keys=True))
