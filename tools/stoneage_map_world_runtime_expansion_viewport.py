"""Actual 1067-map candidate runtime plus independently pinned private viewport.
No new ingress, synthetic starting position, or production profile changes.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from tools.stoneage_map_world_start import facade_from_stack
from tools.stoneage_map_world_desktop import SAVE_KEY
from tools.stoneage_map_world_combined_expansion_assets import open_bridge,replay
from tools.stoneage_map_world_947_stack_candidate import run as stack_run


def inspect_owner(stack,bridge,npc):
    result=replay(bridge,stack=stack)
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
        return stack_run(bundle,client,npc,server,setup,mapset,adrn,
                         include_five=True,include_server=True,include_residual_server=True,
                         include_residual_client=True,owner_direct=True,
                         inspect_stack=lambda stack:inspect_owner(stack,bridge,npc))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,a.real,a.palette,
                         tw85_client_root=a.tw85_client_root),sort_keys=True))
