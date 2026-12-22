"""Compare the later 1209 reciprocal pair with the preserved PC runtime inputs.

Only source identity, layout and local collision are evaluated. The later
loader, player ingress and actual deployment are not inferred from these checks.
"""
import argparse
from hashlib import sha1, sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_later_warp_crosscheck import LATER_BLOB, parse
from tools.stoneage_map_world_mapwarp_frontier import PLAIN, preserved
from tools.stoneage_map_world_r3_probe_stack import extended, parse_ls2map, require
from tools.stoneage_map_world_real_start_smoke import STEPS
from tools.stoneage_singleplayer_domain import MapPosition

SOURCE = (1200, 91, 67)
TARGET = (1209, 30, 35)
MAP_PATH = Path("sainasu/kuruku/1209")
LATER_MAP_BLOB = "399ca4dd389941999c47e650c9af4bf94e16b8f9"
ORIGINAL_MAP_SHA = "a3336c20b26fec72915705e5495553b0e27090b5fb3958b49e163698e338731e"
LINES = (5011, 5012)
HASHES = ("e04ced4b6bc961ab0c78d02ec07ea4714644a0f89d3a6fe4350dd57096bb93fc",
          "f4f2b9191f4895133034b41f5f49e3c6a64ab149ee98180ed394d9d2640aa52a")


def git_blob(data):
    return sha1(b"blob %d" % len(data) + bytes(1) + data).hexdigest()


def pair(old, later):
    selected = [row for row in later if row["line"] in LINES]
    require(len(selected) == 2, "later reciprocal source missing")
    for i, (a, b) in enumerate(((SOURCE, TARGET), (TARGET, SOURCE))):
        row = selected[i]
        require((row["line"], row["origin"], row["destination"], row["flags"], row["line_sha256"])
                == (LINES[i], a, b, PLAIN, HASHES[i]), "later reciprocal row identity")
        require(sum(r["origin"] == a for r in later) == 1, "later conflicting source")
        require(not any(r["origin"] == a for r in old), "preserved source conflict")
    return selected


def layout(old, later):
    require(sha256(old).hexdigest() == ORIGINAL_MAP_SHA and git_blob(later) == LATER_MAP_BLOB,
            "1209 payload identity")
    a, b = parse_ls2map(old), parse_ls2map(later)
    require((a.floor_id, a.width, a.height) == (1209, 40, 60), "preserved geometry")
    same_geometry = (a.floor_id, a.width, a.height) == (b.floor_id, b.width, b.height)
    return dict(preserved_sha256=sha256(old).hexdigest(), later_sha256=sha256(later).hexdigest(),
                later_git_blob=LATER_MAP_BLOB, byte_equal=old == later,
                preserved_geometry=[a.floor_id, a.width, a.height],
                later_geometry=[b.floor_id, b.width, b.height], same_geometry=same_geometry,
                tile_differences=sum(x != y for x, y in zip(a.tile_ids, b.tile_ids, strict=True)) if same_geometry else None,
                object_differences=sum(x != y for x, y in zip(a.object_ids, b.object_ids, strict=True)) if same_geometry else None)


def neighbor_screen(graph, router, point, exclusions):
    p = MapPosition(*point)
    require(graph.is_valid_position(p) and graph.active_warp_at(p) is None, "endpoint bounds or active warp")
    tested = []
    for dx, dy in STEPS:
        q_tuple = (point[0], point[1]+dx, point[2]+dy)
        q = MapPosition(*q_tuple)
        if not graph.is_valid_position(q) or q_tuple in exclusions or graph.active_warp_at(q) is not None:
            continue
        into = router.routed_step_verdict(origin=q, destination=p).decision.allowed
        away = router.routed_step_verdict(origin=p, destination=q).decision.allowed
        tested.append(dict(point=list(q_tuple), inward=into, outward=away))
    return dict(point=list(point), neighbors=tested, bidirectional=sum(x["inward"] and x["outward"] for x in tested))


def inspect(a):
    raw = a.later_mapwarp.read_bytes()
    require(git_blob(raw) == LATER_BLOB, "later mapwarp identity")
    old = preserved(a.server / "mapwarp.txt")
    later = parse(raw)
    require(len(later) == 5457, "later record count")
    selected = pair(old, later)
    layouts = layout((a.server / MAP_PATH).read_bytes(), a.later_layout.read_bytes())
    with TemporaryDirectory(prefix="map1209-source-") as folder:
        args = argparse.Namespace(saves=Path(folder)/"trial", client_dat_dir=a.client,
                                  npc_dir=a.npc, server_map_root=a.server, setup=a.setup,
                                  mapset=a.mapset, client_adrn=a.adrn)
        stack = extended(args)
        graph = stack.world_adapter.topology
        require(graph.maps[1209].provenance.payload_sha256 == ORIGINAL_MAP_SHA, "stack payload identity")
        exclude = {r["origin"] for r in old + later}
        checks = [neighbor_screen(graph, stack.collision_router, p, exclude) for p in (SOURCE, TARGET)]
    return dict(schema="stoneage.map-world.1209-source.r1", preserved_records=len(old),
                later_records=len(later), later_physical_lines=list(LINES),
                later_valid_row_ordinals=[later.index(r)+1 for r in selected],
                layout=layouts, endpoints=checks, loader_capacity_admission_verified=False,
                same_deployment_verified=False, native_execution_verified=False,
                player_created=False, actual_arrivals=[], new_active_edges=0, raw_assets_published=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("client", "npc", "server", "setup", "mapset", "adrn", "later-mapwarp", "later-layout"):
        p.add_argument("--"+name, type=Path, required=True)
    print(json.dumps(inspect(p.parse_args()), sort_keys=True))
