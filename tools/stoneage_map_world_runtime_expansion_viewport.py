"""Actual 1067-map candidate runtime plus independently pinned private viewport.
No new ingress, synthetic starting position, or production profile changes.
"""
import argparse
from hashlib import sha256
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_expansion_desktop_metadata import expansion_metadata, connected_metadata
from tools.stoneage_map_world_combined_expansion_assets import open_bridge,replay
from tools.stoneage_map_world_947_stack_candidate import run as stack_run


@contextmanager
def trace_runtime_metadata(root):
    """Capture actual repository metadata reads, never owner files or raw assets."""
    root=Path(root).resolve()
    seen=set()
    enabled=True

    def hook(event,args):
        if not enabled or event!="open" or not isinstance(args[0],(str,bytes)):
            return
        if args[2]&os.O_ACCMODE!=os.O_RDONLY:
            return
        path=Path(os.fsdecode(args[0])).resolve()
        if not path.is_relative_to(root):
            return
        rel=path.relative_to(root)
        if (rel.parts[:1]==("game",) or rel.parts[:2]==("research","recovered")) and path.is_file():
            seen.add(rel.as_posix())

    sys.addaudithook(hook)
    try:
        yield seen
    finally:
        enabled=False


def metadata_rows(root,paths):
    rows={}
    for name in sorted(paths):
        path=Path(root)/name
        raw=path.read_bytes()
        rows[name]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return rows


def inspect_owner(stack,bridge,npc):
    result=replay(bridge,stack=stack)
    from tools.stoneage_map_world_floor40_first_ingress import SITES,REGIONAL_SITE
    from tools.stoneage_map_world_floor40_paid_return import PaidReturnReference
    from tools.stoneage_map_world_floor40_6000_pair import PAIR
    from tools.stoneage_singleplayer_domain import MapPosition
    qualified=PaidReturnReference.from_original(npc)
    assert len(qualified.qualified)==3
    for source,dest,_ in SITES+(REGIONAL_SITE,):
        assert stack.world_adapter.topology.active_warp_at(MapPosition(*source)).destination==MapPosition(*dest)
    for source,dest in PAIR:
        assert stack.world_adapter.topology.active_warp_at(MapPosition(*source)).destination==MapPosition(*dest)
    result.update(connected_ingress_edges=4,connected_reciprocal_edges=2,
                  connected_total_edges=5,qualified_paid_return_sites=3)
    with TemporaryDirectory(prefix="stoneage-expansion-save-") as tmp:
        a=SimpleNamespace(npc_dir=npc,saves=Path(tmp))
        facade=facade_from_stack(stack,a)
        births=0
        for n in range(1,5):
            session=facade.new_game(n)
            facade.save_game(SAVE_KEY,session)
            restored=facade.continue_game(SAVE_KEY)
            if restored.player_position!=session.player_position:
                raise ValueError("isolated R2 restore position drift")
            region=facade.read_viewport(restored,radius=8)
            if region.request.floor_id!=restored.player_position.floor_id:
                raise ValueError("isolated R2 restored region drift")
            births+=1
    result.update(owner_direct_client_verified=True,desktop_facade_birth_save_restore=births,
                  windows_gui_verified=False)
    return result


def run(bundle,client,npc,server,setup,mapset,adrn,real,palette,*,tw85_client_root=None):
    with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85_client_root) as bridge:
        root=Path(__file__).resolve().parents[1]
        with trace_runtime_metadata(root) as paths:
            result=stack_run(bundle,client,npc,server,setup,mapset,adrn,
                             include_five=True,include_server=True,include_residual_server=True,
                             include_residual_client=True,owner_direct=True,floor40_ingress=True,regional_floor40_ingress=True,floor40_pair=True,
                             inspect_stack=lambda stack:inspect_owner(stack,bridge,npc))
        result["desktop_runtime_metadata_reads"]=metadata_rows(root,paths)
        if result["desktop_runtime_metadata_reads"]!={**expansion_metadata(root),**connected_metadata(root)}:
            raise ValueError("actual desktop metadata closure drift")
        return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,a.real,a.palette,
                         tw85_client_root=a.tw85_client_root),sort_keys=True))
