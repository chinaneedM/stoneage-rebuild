"""Actual owner-local expansion installation and post-install runtime replay.

CI uses an ephemeral private directory, not an upload or a distributable
resource bundle. Reopen the installed copies after the generator has closed.
No synthetic relocation, new warp, production save, or GUI acceptance.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from tools.stoneage_map_world_expansion_owner_layout import install_packs, resolve_expansion_bundle
from tools.stoneage_map_world_combined_expansion_assets import open_bridge, ExpansionAssetBridge, replay
from tools.stoneage_map_world_947_stack_candidate import run as stack_run
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_map_world_inventory_audit import require
from tools.stoneage_private_scene_source_r2 import qualify_carrier


def file_identity(path):
    h=sha256()
    size=0
    with Path(path).open("rb") as stream:
        while block:=stream.read(1024*1024):
            h.update(block)
            size+=len(block)
    return dict(bytes=size,sha256=h.hexdigest())


def walk_and_reopen(stack,npc,saves):
    """Use actual session commands from the original four hometown births."""
    a=SimpleNamespace(npc_dir=npc,saves=saves)
    facade=facade_from_stack(stack,a)
    topology=facade.coordinator.topology
    rows=[]
    for ordinal in range(1,5):
        session=facade.new_game(ordinal)
        start=session.player_position
        steps=0
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(-1,1),(-1,-1),(1,-1)):
            dest=MapPosition(start.floor_id,start.x+dx,start.y+dy)
            if not topology.is_valid_position(dest) or topology.active_warp_at(dest) is not None:
                continue
            result=facade.move_one_cell(session,destination=dest)
            if not result.resolution.moved:
                require(result.session.player_position==start,"blocked movement position drift")
                continue
            session=result.session
            require(session.player_position==dest,"unexpected transfer on local step")
            steps+=1
            break
        require(steps==1,"no original hometown local step")
        region=facade.read_viewport(session,radius=8)
        require(region.request.floor_id==session.player_position.floor_id,"moved region identity")
        key=f"{SAVE_KEY}-installed-{ordinal}"
        facade.save_game(key,session)
        # Independent facade, same actual stack and opaque R2 disk store.
        reopened=facade_from_stack(stack,a).continue_game(key)
        require(reopened==session,"post-install movement/save roundtrip")
        rows.append(dict(hometown=ordinal,floor=start.floor_id,steps=steps,
                         local_movement_verified=True,independent_facade_disk_reopen=True))
    return rows


def run(bundle,client,npc,server,setup,mapset,adrn,real,palette,*,tw85_client_root=None):
    with TemporaryDirectory(prefix="stoneage-installed-expansion-") as tmp:
        owner=Path(tmp)
        with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85_client_root) as generated:
            first=Path(generated.first.archive.filename)
            residual=Path(generated.residual.archive.filename)
            input_rows={"expansion_carrier":file_identity(bundle),
                        "expansion_first":file_identity(first),
                        "expansion_residual":file_identity(residual)}
            installed=install_packs(owner,bundle,first,residual,client,server)
            require(installed["viewport"]["sample_frames_replayed"]==660,"installation replay")
        # Generator and source ZIP paths have now been removed.
        require(not first.exists() and not residual.exists(),"temporary generation lifetime")
        paths=resolve_expansion_bundle(owner)
        output_rows={k:file_identity(p) for k,p in paths.items()}
        require(output_rows==input_rows,"installed byte copy identity")
        qualify_carrier(paths["expansion_carrier"])
        require(not (owner/".expansion-install-lock").exists() and
                not list(owner.glob(".expansion-stage-*")),"staging residue")
        with ExpansionAssetBridge(paths["expansion_first"],paths["expansion_residual"],client,server) as bridge:
            def inspect(stack):
                result=replay(bridge,stack=stack)
                result["birth_local_walk_save_reopen"]=walk_and_reopen(stack,npc,owner/"test-saves")
                from tools.stoneage_map_world_residual_observation import batch
                result["residual_observation"]=batch(bridge,gui_smoke=True)
                return result
            actual=stack_run(paths["expansion_carrier"],client,npc,server,setup,mapset,adrn,
                include_five=True,include_server=True,include_residual_server=True,
                include_residual_client=True,owner_direct=True,inspect_stack=inspect)
        return dict(schema="stoneage.map-world.actual-owner-install-replay.r1",
            original_file_copies_verified=True,installed_files=output_rows,
            generation_removed_before_reopen=True,staging_removed=True,
            installation=installed["viewport"],runtime=actual["runtime_viewport"],
            candidate_count=actual["candidate_count"],base_count=actual["base_count"],
            old_maps_and_warps_unchanged=actual["old_maps_and_warps_unchanged"],
            production_bootstrap_changed=False,windows_gui_verified=False,
            actual_arrivals=[],raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,a.real,a.palette,
                         tw85_client_root=a.tw85_client_root),sort_keys=True))
