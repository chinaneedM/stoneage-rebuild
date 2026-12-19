"""Complete 20-map candidate stack with explicit original DAT source policy.

Three known mismatched LS2MAPs are retained as independent evidence, never
silently used for client geometry. 7451 is fully enumerated from same carrier.
"""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import struct
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_exact_pair_extension import ROOT
from tools.stoneage_map_world_sixteen_stack_extension import run, HELD, require

PRIOR="research/recovered/STONEAGE-MAP-WORLD-OUTSIDE-826-FULL-CI-20261219.json"
PRIOR_BLOB="9de120d47c4a124698b64f185aad52eb18223fc5"


def compare(raw, parsed):
    w,h=struct.unpack_from("<II",raw)
    n=w*h
    require(len(raw)==8+6*n,"client extent")
    values=struct.unpack_from("<"+str(3*n)+"H",raw,8)
    if (w,h)!=(parsed.width,parsed.height):
        return None,None
    return (sum(a!=b for a,b in zip(values[:n],parsed.tile_ids)),
            sum(a!=b for a,b in zip(values[n:2*n],parsed.object_ids)))


def inspect_held(server,original):
    prior=json.loads(pinned(ROOT/PRIOR,PRIOR_BLOB))
    old={r["floor"]:r["copies"] for r in prior["server_copies"]["rows"] if r["floor"] in HELD}
    matches={f:[] for f in HELD}
    for path in sorted(server.rglob("*")):
        if not path.is_file():continue
        with path.open("rb") as stream:
            header=stream.read(8)
        if len(header)!=8 or header[:6]!=b"LS2MAP":continue
        f=int.from_bytes(header[6:8],"big")
        if f not in HELD:continue
        raw=path.read_bytes()
        row=dict(path=path.relative_to(server).as_posix(),sha256=sha256(raw).hexdigest())
        try:
            m=parse_ls2map(raw)
        except ValueError as exc:
            row.update(valid=False,error=str(exc)[:200])
        else:
            td,od=compare(original[str(f)+".dat"],m)
            row.update(valid=True,geometry=[m.width,m.height],tile_diff_cells=td,object_diff_cells=od)
        matches[f].append(row)
    report=[];policy={};extra_server=set()
    for f,copies in sorted(matches.items()):
        if f in old:
            require({(r["path"],r["sha256"]) for r in copies}==
                    {(r["path"],r["sha256"]) for r in old[f]},"known server identity drift")
        valid=[c for c in copies if c["valid"]]
        exact=[c for c in valid if c["tile_diff_cells"]==c["object_diff_cells"]==0]
        if valid and len(exact)==len(valid) and len({c["sha256"] for c in valid})==1:
            extra_server.add(f);decision="EXACT_SERVER_STATIC_PAIR"
        elif valid:
            policy[f]=tuple(sorted(c["sha256"] for c in valid))
            decision="CLIENT_DAT_EXPLICIT_SERVER_VARIANT_PRESERVED"
        else:
            decision="CLIENT_DAT_NO_VALID_SERVER"
        report.append(dict(floor=f,copies=copies,decision=decision))
    require(set(old)=={5576,5582,30689} and set(old)<=set(policy),"divergent copies must stay separate")
    return report,policy,extra_server


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.bundle,a.client,a.npc,a.server,a.setup,a.mapset,a.adrn,include_held=True),sort_keys=True))
