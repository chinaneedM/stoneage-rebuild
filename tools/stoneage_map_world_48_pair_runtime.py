"""Replay 48 previously screened later PC reciprocal pairs in an isolated world.

No production edge, legitimate birth ingress, native engine, or deployment claim.
Every run starts at an explicitly synthetic adjacent cell and uses temporary saves.
"""
import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_later_warp_crosscheck import LATER_BLOB, parse
from tools.stoneage_map_world_mapwarp_frontier import PLAIN, preserved
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_reciprocal_endpoint_review import screen
from tools.stoneage_map_world_r3_probe_stack import extended, overlay
from tools.stoneage_map_world_preserved_corridors import adjacent, replay, save, walk
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_local_runtime_core import WorldRegionRequest
from tools.stoneage_singleplayer_domain import MapPosition

REVIEW = ROOT / "STONEAGE-MAP-WORLD-RECIPROCAL-ENDPOINT-REVIEW-20261221.json"
REVIEW_BLOB = "017a77d335d1bcc0371765c43b9cb52528a03890"


def verify_selection(records, prior, old_sources):
    points = unique((tuple(r["origin"]), r) for r in records)
    pairs = []
    for p, row in points.items():
        q = tuple(row["destination"])
        require(p[0] != q[0] and q in points and tuple(points[q]["destination"]) == p
                and row["flags"] == PLAIN and p not in old_sources, "not an isolated plain reciprocal pair")
        if row["line"] < points[q]["line"]:
            pairs.append([row["line"], points[q]["line"]])
    require(sorted(pairs) == prior["matched_pairs"] == prior["usable_pairs"], "prior pair scope")
    return points


def check_neighbors(graph, router, p, exclusions):
    result = []
    for q in adjacent(graph, p):
        if (q.floor_id,q.x,q.y) in exclusions or graph.active_warp_at(q) is not None:
            continue
        inward = router.routed_step_verdict(origin=q, destination=p).decision.allowed
        outward = router.routed_step_verdict(origin=p, destination=q).decision.allowed
        result.append((q, bool(inward), bool(outward)))
    return result


def run(a):
    prior = json.loads(pinned(REVIEW, REVIEW_BLOB))
    later = parse(pinned(a.later, LATER_BLOB))
    require(len(later) == 5457, "later table extent")
    cells, records, held = screen(later)
    old = preserved(a.server / "mapwarp.txt")
    exclusions = {r["origin"] for r in old + later}
    points = verify_selection(records, prior, {r["origin"] for r in old})
    require(len(points) == 96 and len({p[0] for p in points}) == 24
            and [r["line"] for r in held] == prior["held_layout_lines"], "selected scope")
    prior_counts = unique((r[0], r[1:]) for r in prior["rows"])
    require(prior_counts.keys() == {r["line"] for r in records}, "prior endpoint scope")
    with TemporaryDirectory(prefix="map-48-pair-isolated-") as folder:
        tmp = Path(folder)
        args = argparse.Namespace(saves=tmp/"trial", client_dat_dir=a.client, npc_dir=a.npc,
                                  server_map_root=a.server, setup=a.setup, mapset=a.mapset, client_adrn=a.adrn)
        stack = extended(args)
        base = facade_from_stack(stack, type(args)(**(vars(args) | {"saves": tmp/"base"})))
        graph = stack.world_adapter.topology
        checks, witnesses = [], {}
        for p, row in sorted(points.items(), key=lambda kv: kv[1]["line"]):
            pos = MapPosition(*p)
            cell = cells[",".join(map(str,p))]
            m = graph.maps[p[0]]
            require(graph.active_warp_at(pos) is None and graph.is_valid_position(pos)
                    and [m.width,m.height] == cell["geometry"], "endpoint geometry")
            payload = stack.region_provider.materialize_region(WorldRegionRequest(
                floor_id=p[0],x1=p[1],y1=p[2],x2=p[1],y2=p[2],world_profile="recovered25")).payload
            require(payload.payload_sha256 == cell["dat_sha256"] and payload.event_ids is not None
                    and payload.event_ids[0] == cell["event"], "original endpoint payload")
            steps = check_neighbors(graph, stack.collision_router, pos, exclusions)
            counts = [sum(i for _,i,o in steps),sum(o for _,i,o in steps),sum(i and o for _,i,o in steps)]
            require(counts == prior_counts[row["line"]], "static/actual router drift")
            candidates = [q for q,i,o in steps if i and o]
            require(candidates, "no bidirectional nonportal neighbor")
            witnesses[p] = candidates[0]
            checks.append(dict(line=row["line"],point=list(p),counts=counts,
                               neighbor=[candidates[0].floor_id,candidates[0].x,candidates[0].y]))
        trial = facade_from_stack(overlay(stack, records), args)
        other = facade_from_stack(overlay(extended(args), records), args)
        require(trial.coordinator.stack.collision_router is not other.coordinator.stack.collision_router,
                "independent collision stack")
        seed = trial.new_game(1)
        rows = []
        for r in records:
            line = r["line"]
            p,q = tuple(r["origin"]),tuple(r["destination"])
            source,target = MapPosition(*p),MapPosition(*q)
            start,off = witnesses[p],witnesses[q]
            initial = replace(seed,player_position=start)
            require(walk(base,initial,(source,)).player_position == source, "base unexpectedly transfers")
            landing = replay(trial,other,initial,(source,))
            require(landing.player_position == target, "landing drift")
            landing = save(trial,other,f"later-{line}-landing",landing)
            away = replay(trial,other,landing,(off,))
            require(away.player_position == off, "departure drift")
            back = replay(trial,other,away,(target,))
            require(back.player_position == source and back.player_state == initial.player_state
                    and back.world_flags == initial.world_flags, "return state drift")
            save(trial,other,f"later-{line}-return",back)
            rows.append(dict(line=line,origin=list(p),destination=list(q),status="ISOLATED_ROUNDTRIP",
                             seed=[start.floor_id,start.x,start.y],step_off=[off.floor_id,off.x,off.y],
                             temporary_save_reopened=True,independent_return_replay=True))
        require(len(graph.legacy_warps)==2724 and len(trial.coordinator.topology.legacy_warps)==2820
                and all(graph.active_warp_at(MapPosition(*p)) is None for p in points), "base mutated")
    return dict(schema="stoneage.map-world.48-pair-runtime.r1",review_blob=REVIEW_BLOB,
                pairs=len(records)//2,floors=sorted({p[0] for p in points}),
                roundtrips=len(rows),commands_per_replay=3*len(rows),temporary_save_reopens=2*len(rows),
                endpoints=checks,rows=rows,held_layout_lines=[r["line"] for r in held],
                synthetic_test_origins=True,temporary_saves_only=True,new_active_edges=0,
                production_topology_changed=False,legitimate_external_ingress_verified=False,
                original_deployment_verified=False,actual_arrivals=[],raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("client","npc","server","setup","mapset","adrn","later"):
        p.add_argument("--"+name,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
