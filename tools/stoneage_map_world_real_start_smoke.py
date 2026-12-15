"""Real recovered25 map-stage session smoke; no raw payloads are published.

Public CI verifies canonical movement/collision/save and joins the exact DAT
identity to the public MAP09 receipt, not private pixels. Optional owner-local
--map09 verifies actual viewport pixels as well. No original executable run.
"""
from __future__ import annotations
import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import monotonic
from tools.stoneage_map_world_start import make_facade,ROOT
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE
from tools.stoneage_singleplayer_domain import MapPosition

REPORT=ROOT/"research/recovered/STONEAGE-MAP09-691-SOURCE-READY-SCENES-R1.json"
REPORT_SHA="bff796baed613c0308162602038b4f3a23db55f689ac97b9d8f62547550ea193"
STEPS=((1,0),(0,1),(-1,0),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1))

def require(ok,reason):
    if not ok:raise ValueError(reason)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for option in ("client-dat-dir","npc-dir","setup","server-map-root","mapset","client-adrn"):
        parser.add_argument("--"+option,type=Path,required=True)
    parser.add_argument("--map09",type=Path)
    a=parser.parse_args()
    raw=REPORT.read_bytes()
    require(sha256(raw).hexdigest()==REPORT_SHA,"public MAP09 receipt identity")
    maps=json.loads(raw)["maps"]
    viewport=SourceMapViewport(map09=a.map09) if a.map09 else None
    counts=dict(birth_views=0,ordinary_moves=0,blocked_moves=0,disk_reopens=0,
                admitted_warps=0,private_pixel_views=0)
    def check_view(facade,session):
        region=facade.read_viewport(session)
        p=region.payload
        row=maps.get(str(p.floor_id))
        require(p.source_kind==CLIENT_DAT_THREE_PLANE and row is not None and
                row["source_sha256"]==p.payload_sha256 and
                row["geometry"]==[p.map_width,p.map_height],
                "actual runtime viewport lacks exact MAP09 crosswalk")
        if viewport is not None:
            image,receipt=viewport.frame(region,session.player_position)
            require(receipt["exact_runtime_DAT_planes_verified"] and image.size==(960,640),
                    "private viewport verification")
            counts["private_pixel_views"]+=1
    def attempts(facade,session):
        p=session.player_position
        for dx,dy in STEPS:
            q=MapPosition(p.floor_id,p.x+dx,p.y+dy)
            if not facade.coordinator.topology.is_valid_position(q):
                continue
            yield facade.move_one_cell(session,destination=q)
    started=monotonic()
    def stage(name,ordinal=None):
        print(json.dumps(dict(stage=name,ordinal=ordinal,elapsed_s=round(monotonic()-started,2)),sort_keys=True),flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix="stoneage-world-smoke-") as d:
            a.saves=Path(d)
            stage("build_verified_stack")
            facade=make_facade(a)
            stage("verified_stack_ready")
            saved={}
            for ordinal in range(1,5):
                stage("birth_start",ordinal)
                start=facade.new_game(ordinal)
                check_view(facade,start);counts["birth_views"]+=1
                moved=None
                for result in attempts(facade,start):
                    if not result.resolution.moved:
                        require(result.session.player_position==start.player_position,
                                "blocked position drift")
                        counts["blocked_moves"]+=1
                    elif not result.resolution.warp_triggered and moved is None:
                        moved=result.session
                require(moved is not None,"no adjacent ordinary movement witness")
                check_view(facade,moved);counts["ordinary_moves"]+=1
                key=f"map-world-smoke-{ordinal}"
                facade.save_game(key,moved)
                saved[ordinal]=(key,moved)
                stage("birth_move_save_complete",ordinal)
            # Rebuild the verified runtime once, independently of the first.
            # Four saved sessions each reload from disk through a fresh coordinator.
            stage("independent_verified_stack_rebuild")
            reopened=make_facade(a)
            stage("independent_verified_stack_ready")
            for ordinal,(key,moved) in saved.items():
                restored=reopened.continue_game(key)
                require(restored==moved,"actual disk restart state drift")
                check_view(reopened,restored);counts["disk_reopens"]+=1
                stage("disk_reopen_complete",ordinal)
            # Keep optional bounded warp discovery separate from required checks.
            require(counts["birth_views"]==counts["ordinary_moves"]==counts["disk_reopens"]==4,
                    "four-origin canonical smoke incomplete")
            require(counts["blocked_moves"]>0,"no actual collision refusal witness")
            stage("required_checks_passed")
            for ordinal,(key,_moved) in saved.items():
                restored=reopened.continue_game(key)
                stage("bounded_warp_search",ordinal)
                # Search actual canonical reachable positions, never teleport.
                # Bound per-origin exploration; missing warp remains explicit.
                if not counts["admitted_warps"]:
                    queue=deque([restored]);seen={restored.player_position}
                    for _ in range(96):
                        if not queue or counts["admitted_warps"]:break
                        current=queue.popleft()
                        for result in attempts(reopened,current):
                            if not result.resolution.moved:
                                require(result.session.player_position==current.player_position,
                                        "blocked position drift")
                                counts["blocked_moves"]+=1
                                continue
                            target=result.session.player_position
                            if result.resolution.warp_triggered:
                                if str(target.floor_id) in maps:
                                    try:
                                        check_view(reopened,result.session)
                                    except (ValueError,KeyError):
                                        continue
                                    counts["admitted_warps"]+=1
                                    break
                                continue
                            if target not in seen:
                                seen.add(target);queue.append(result.session)
                stage("bounded_warp_search_complete",ordinal)
                if counts["admitted_warps"]:break
        print(json.dumps(dict(schema="stoneage.map-world-real-start.r1",**counts,
              actual_recovered25_input=True,private_pixels_loaded=viewport is not None,
              actual_tk_window_verified=False,original_renderer_verified=False,
              original_executable_executed=False),sort_keys=True))
    finally:
        if viewport is not None:viewport.close()

if __name__=="__main__":main()
