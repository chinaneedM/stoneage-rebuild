"""Actual 1067-map candidate runtime plus independently pinned private viewport.
No new ingress, synthetic starting position, or production profile changes.
"""
import argparse
import json
from pathlib import Path
from tools.stoneage_map_world_combined_expansion_assets import open_bridge,replay
from tools.stoneage_map_world_947_stack_candidate import run as stack_run


def run(bundle,client,npc,server,setup,mapset,adrn,real,palette,*,tw85_client_root=None):
    with open_bridge(client,server,adrn,real,palette,tw85_client_root=tw85_client_root) as bridge:
        return stack_run(bundle,client,npc,server,setup,mapset,adrn,
                         include_five=True,include_server=True,include_residual_server=True,
                         include_residual_client=True,inspect_stack=lambda stack:replay(bridge,stack=stack))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn","real","palette"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--tw85-client-root",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,a.real,a.palette,
                         tw85_client_root=a.tw85_client_root),sort_keys=True))
