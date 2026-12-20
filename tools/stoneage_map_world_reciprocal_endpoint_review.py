"""Recheck both ends of the 64 remaining pairs. Static only, no test warps."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_client_hitmap_core import ClientCollisionProfile, build_client_hit_map
from tools.stoneage_dat_probe import parse_dat
from tools.stoneage_map_world_1067_stack_candidate import load_client_candidates
from tools.stoneage_map_world_947_stack_candidate import load_candidate_data
from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_mapwarp_frontier import (
    LATER_BLOB, bounds, parse, pinned, preserved, receipt, scope,
)
from tools.stoneage_map_world_preserved_817 import arguments
from tools.stoneage_map_world_real_start_smoke import STEPS
from tools.stoneage_map_world_reciprocal_missing_layouts import FILES, select
from tools.stoneage_map_world_start import make_facade
from tools.stoneage_singleplayer_domain import MapPosition

MISSING = ROOT / "STONEAGE-MAP-WORLD-RECIPROCAL-MISSING-LAYOUTS-CI-20261221.json"
MISSING_BLOB = "c058e865da8b13c91909465e3138ad4e0a3689f3"
REPORT = ROOT / "STONEAGE-MAP-WORLD-RECIPROCAL-ENDPOINT-REVIEW-20261221.json"


def screen(later):
    warp, records, targets = select()
    previous = json.loads(pinned(MISSING, MISSING_BLOB))["result"]
    rows = unique((r["floor"], r) for r in previous["rows"])
    require(rows.keys() == targets and previous["source_records"] == [r["line"] for r in records],
            "missing source scope")
    # One endpoint per pair was in the original exact-layout set. Rejoin by
    # floor, full DAT digest and geometry instead of trusting the old flag.
    identity = unique((r["floor"], r) for r in receipt("LATER-SERVER-IDENTITY-CI-20261220")["result"]["rows"])
    points = unique((tuple(r["origin"]), r) for r in records)
    exact = set()
    for f, path, blob, size in FILES:
        r = rows[f]
        require((r["path"], r["git_blob"], r["source_bytes"]) == (path, blob, size), "copy mismatch")
        if r["status"] == "INVALID_LS2MAP":
            require(not r["endpoints"], "invalid copy promoted")
            continue
        require(r["status"] == "EXACT_TWO_PLANES" and r["global_diff"]["exact"], "later layout")
        accepted = {tuple(p["point"]) for p in r["endpoints"] if p["windows"]["8"]["exact"]}
        require(accepted == {p for p in points if p[0] == f}, "endpoint window scope")
        exact.add(f)
    counts = Counter(r["origin"] for r in later)
    by_line = unique((r["line"], r) for r in later)
    qualified, held = [], []
    for p, r in sorted(points.items(), key=lambda pair: pair[1]["line"]):
        q = tuple(r["destination"])
        entry = by_line[r["line"]]
        require(entry["origin"] == p and entry["destination"] == q and entry["line_sha256"] == r["line_sha256"]
                and counts[p] == 1 and tuple(points[q]["destination"]) == p
                and ((p[0] in targets) != (q[0] in targets)), "full-file reciprocal identity")
        cell = warp["dat_points"][",".join(map(str, p))]
        ref = rows[p[0]] if p[0] in targets else identity[p[0]]
        require(cell["status"] == "IN_DAT" and cell["dat_sha256"] == ref["dat_sha256"]
                and cell["geometry"] == ref["geometry"], "endpoint DAT identity")
        if p[0] not in targets:
            candidates = ref["server_candidates"]
            require(len(candidates) == 1 and candidates[0]["relation"] == "EXACT_TWO_PLANES",
                    "counterpart lacks a unique exact layout")
        (qualified if {p[0], q[0]} & exact else held).append(r)
    require(len(qualified) == 96 and len(held) == 32, "paired scope")
    return warp["dat_points"], qualified, held


def inspect(args, later):
    cells, qualified, held = screen(later)
    topology, allowed, visited, _, frames = scope()
    floors = {r["origin"][0] for r in qualified}
    require(len(floors) == 24 and floors <= allowed and len(floors & frames.keys()) == 10,
            "static endpoint floors")
    old_sources = {r["origin"] for r in preserved(args.server_map_root / "mapwarp.txt")}
    require(old_sources.isdisjoint(tuple(r["origin"]) for r in qualified), "preserved source conflict")
    exclude = old_sources | {r["origin"] for r in later}
    stack = make_facade(args).coordinator.stack
    profile = stack.client_collision_provider.collision_profile
    early, extra, hits = load_candidate_data()
    late, more, other = load_client_candidates()
    expected = early | hits | other
    require(early.keys().isdisjoint(late), "duplicate attribute sources")
    extra.update(more)
    dat = unique((p.name.lower(), p) for p in args.client_dat_dir.iterdir() if p.suffix.lower() == ".dat")
    points = {tuple(r["origin"]): r["line"] for r in qualified}
    probes, modes = {}, Counter()
    for f in sorted(floors):
        path = dat[f"{f}.dat"]
        w, h, tiles, objects, events = parse_dat(path)
        digest = sha256(path.read_bytes()).hexdigest()
        if f in topology.maps:
            require(topology.maps[f].provenance.payload_sha256 == digest, "base payload")
            modes[stack.collision_router.route_for_floor(f).provider_kind] += 1
        else:
            # Same floor-local aliases as the 1067 client provider. Recompute
            # the complete hit grid and compare its hash before point queries.
            require(expected[f]["source_sha256"] == digest == frames[f]["payload_sha256"], "extra DAT")
            keys = {k for k in set(tiles) | set(objects) if k > 99 or 60 <= k <= 79}
            require(keys - profile.by_map_number.keys() == extra.get(f, {}).keys(), "attribute coverage")
            local = ClientCollisionProfile({**profile.by_map_number, **extra.get(f, {})})
            hit = build_client_hit_map(width=w, height=h, tile=tiles, parts=objects, event=events, profile=local)
            require(sha256(bytes(hit.cells)).hexdigest() == expected[f]["hit_sha256"], "hit grid drift")
            modes["extra_cross_version" if f in extra else "extra_same_source"] += 1
        for p, n in points.items():
            if p[0] != f:
                continue
            _, x, y = p
            idx = y*w+x
            cell = cells[",".join(map(str, p))]
            require([w, h] == cell["geometry"] and digest == cell["dat_sha256"] and
                    (tiles[idx], objects[idx], events[idx]) == (cell["tile"], cell["object"], cell["event"])
                    and topology.active_warp_at(MapPosition(*p)) is None, "raw point or active source")
            inward, outward, both = 0, 0, 0
            for dx, dy in STEPS:
                q = (f, x+dx, y+dy)
                if not (0 <= q[1] < w and 0 <= q[2] < h):
                    continue
                if q in exclude or topology.active_warp_at(MapPosition(*q)) is not None:
                    continue
                if f in topology.maps:
                    step = stack.collision_router.routed_step_verdict
                    into = step(origin=MapPosition(*q), destination=MapPosition(*p)).decision.allowed
                    away = step(origin=MapPosition(*p), destination=MapPosition(*q)).decision.allowed
                else:
                    into = not hit.blocked_at(x, y)
                    away = not hit.blocked_at(q[1], q[2])
                inward += into
                outward += away
                both += into and away
            probes[n] = [inward, outward, both]
    pairs = []
    for r in qualified:
        reverse = points[tuple(r["destination"])]
        if r["line"] < reverse:
            pairs.append([r["line"], reverse])
    pairs.sort()
    require(len(pairs) == 48 and len(probes) == 96, "point cardinality")
    return dict(schema="stoneage.map-world.reciprocal-endpoint-review.r1",
                matched_pairs=pairs, held_layout_lines=[r["line"] for r in held],
                usable_pairs=[pair for pair in pairs if all(probes[n][2] > 0 for n in pair)],
                columns=["line", "inward", "outward", "same_neighbor_both"],
                rows=[[n, *v] for n, v in sorted(probes.items())], floor_modes=dict(modes),
                optimistic=bounds(later, allowed, visited, set(frames), floors),
                player_created=False, runtime_transfers=0, new_active_edges=0,
                legitimate_ingress_verified=False, historical_deployment_verified=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runtime", type=Path, required=True)
    cli.add_argument("--later", type=Path, required=True)
    cli.add_argument("--check", action="store_true")
    opts = cli.parse_args()
    with TemporaryDirectory() as tmp:
        result = inspect(arguments(opts.runtime, Path(tmp)), parse(pinned(opts.later, LATER_BLOB)))
    if opts.check:
        require(result == json.loads(REPORT.read_bytes()), "endpoint review drift")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
