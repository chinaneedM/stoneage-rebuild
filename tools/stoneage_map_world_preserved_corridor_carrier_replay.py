"""Repeat 51 preserved corridor witnesses using verified raw archive inputs.
No native or production claims; exclude only the private runtime identity field.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file, compare
from tools.stoneage_map_world_preserved_corridors import REPORT, run_with_arguments, require
from tools.stoneage_map_world_missing_floor_audit import pinned

REPORT_BLOB="c37381be84c679114287b3420347f22a5db36e37"


def run(a):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"original carrier identity")
    prior=json.loads(pinned(REPORT,REPORT_BLOB))
    with TemporaryDirectory(prefix="corridor-original-carrier-") as folder:
        tmp=Path(folder)
        args=argparse.Namespace(saves=tmp/"trial",client_dat_dir=a.client,
            npc_dir=a.npc,server_map_root=a.server,setup=a.setup,
            mapset=a.mapset,client_adrn=a.adrn)
        result=run_with_arguments(args,tmp,runtime_sha256=None)
    digest=compare(result,prior)
    return dict(schema="stoneage.map-world.preserved-corridor-carrier-replay.r1",
                carrier_sha256=CARRIER_SHA,prior_blob=REPORT_BLOB,
                normalized_report_sha256=digest,complete_report_equal=True,
                tested=result["tested"],continuation_replays=result["continuation_replays"],
                reentries=result["reentries"],distinct_landings=result["distinct_landings"],
                new_active_edges=0,production_topology_changed=False,
                private_r3_bytes_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
