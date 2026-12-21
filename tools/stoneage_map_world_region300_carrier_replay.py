"""Replay the accepted R3 regional journey from the separately pinned raw carrier.

Do not assert R3 package identity: use the original archive hash plus the
existing stack's exact per-source, collision and topology checks. Compare
the complete normalized journey report excluding only the R3 runtime digest.
No production mutation, private release, new routes or Windows launch.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_region300_birth_walk import (
    REPORT, INPUT_DIGEST, run_with_arguments, require,
)
from tools.stoneage_map_world_missing_floor_audit import pinned

CARRIER_SHA="d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"
REPORT_BLOB="424630c3f7529eb846c843cb16c6bd5ca689e808"


def hash_file(path):
    h=sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
    return h.hexdigest()


def compare(result, prior):
    current=json.loads(json.dumps(result))
    require(current.pop("runtime_sha256") is None,"raw replay must not claim R3 digest")
    expected=dict(prior)
    require(expected.pop("runtime_sha256")==INPUT_DIGEST,"accepted R3 receipt identity")
    differences=sorted(k for k in current.keys()|expected.keys()
                       if k not in current or k not in expected or current[k]!=expected[k])
    require(not differences,"regional replay differs: "+str(differences))
    return sha256(json.dumps(current,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def run(a):
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,
            "original carrier identity")
    prior=json.loads(pinned(REPORT,REPORT_BLOB))
    with TemporaryDirectory(prefix="region300-original-carrier-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,
            npc_dir=a.npc,server_map_root=a.server,setup=a.setup,
            mapset=a.mapset,client_adrn=a.adrn)
        result=run_with_arguments(args,runtime_sha256=None)
    digest=compare(result,prior)
    return dict(schema="stoneage.map-world.region300-original-carrier-replay.r1",
                carrier_sha256=CARRIER_SHA,prior_blob=REPORT_BLOB,
                normalized_report_sha256=digest,complete_journey_equal=True,
                birth_runs=len(result["loops"]),walked_regional_floors=result["walked_regional_floors"],
                held_floors=result["held_floors"],new_active_edges=0,
                production_topology_changed=False,private_r3_bytes_verified=False,
                raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(run(p.parse_args()),sort_keys=True))
