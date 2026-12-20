"""Bind residual observed layouts to original recovered25 server header names.

A same-ID reference is not a same-layout identity. No runtime admission.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools.stoneage_map_world_inventory_audit import ROOT, require, server_hashes, unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_observation import load_index
from tools.stoneage_stable_map_name_decode_probe import _decode_consensus, RESOLVED
from tools.stoneage_server_static_map import parse_ls2map

CENTER_BLOB = "e064013b5815fd2e47878f11ca3cef440752da7c"

def digest(raw):
    return sha256(raw).hexdigest()

def header_name(raw):
    return raw[8:40].split(bytes(1),1)[0]

def name_binding(records):
    exact = [r for r in records if r["relation"] in ("EXACT_SERVER_PAYLOAD", "EXACT_TWO_PLANES")]
    if not exact:
        return None, "NO_EXACT_LAYOUT_NAME"
    texts = {r["name"] for r in exact}
    if len(texts) != 1 or any(r["name_status"] != RESOLVED for r in exact):
        return None, "NAME_CONFLICT_OR_UNDECODABLE"
    return next(iter(texts)), "EXACT_LAYOUT_NAME"

def relation(frame, visual, server, server_sha):
    if frame["visual_source"] == "LS2MAP" and frame["payload_sha256"] == server_sha:
        return "EXACT_SERVER_PAYLOAD"
    if tuple(frame["geometry"]) != (server.width, server.height):
        return "DIMENSION_DIFFERENCE"
    if visual == (server.tile_ids, server.object_ids):
        return "EXACT_TWO_PLANES"
    return "SAME_DIMENSION_DIFFERENT_PLANES"

def audit(client, server):
    rows = load_index()
    prior = json.loads(pinned(ROOT / "STONEAGE-MAP-WORLD-RESIDUAL-226-CENTER-CI-20261220.json", CENTER_BLOB))["result"]
    frames = unique((r["floor"], r) for r in prior["frames"])
    require(set(frames) == set(rows) and len(rows) == 226, "scope drift")
    client_paths = unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    server_paths = unique((p.relative_to(server).as_posix().casefold(),p) for p in server.rglob("*") if p.is_file())
    expected = server_hashes()
    require(set(server_paths) == set(expected), "server archive inventory mismatch")
    indexed = defaultdict(list)
    for name,path in sorted(server_paths.items()):
        raw = path.read_bytes()
        sha = digest(raw)
        require(sha == expected[name], "server member identity: " + name)
        if not raw.startswith(b"LS2MAP"):
            continue
        try:
            parsed = parse_ls2map(raw)
        except ValueError:
            # Keep invalid source members distinct from valid layout candidates.
            if len(raw) >= 8:
                floor = struct.unpack_from(">H",raw,6)[0]
                if floor in rows:
                    indexed[floor].append((name,sha,None,None))
            continue
        if parsed.floor_id in rows:
            indexed[parsed.floor_id].append((name,sha,parsed,header_name(raw)))
    result = []
    for floor,frame in sorted(frames.items()):
        kind,token = frame["layout"].split("/",1)
        path = client_paths[token+".dat"] if kind == "DAT" else server_paths[token.casefold()]
        raw = path.read_bytes()
        require(digest(raw) == frame["payload_sha256"], "observed map identity")
        if kind == "DAT":
            w,h = struct.unpack_from("<II",raw)
            n = w*h
            require(len(raw)==8+6*n and [w,h]==frame["geometry"], "DAT extent")
            p = struct.unpack_from(f"<{2*n}H",raw,8)
            visual = (p[:n],p[n:])
        else:
            require(kind=="LS2MAP","visual source")
            m = parse_ls2map(raw)
            require(m.floor_id==floor and [m.width,m.height]==frame["geometry"],"LS2MAP identity")
            visual = (m.tile_ids,m.object_ids)
        candidates = []
        for name,sha,m,raw_name in indexed[floor]:
            if m is None:
                candidates.append(dict(path=name,payload_sha256=sha,relation="INVALID_LS2MAP",name=None,name_status="INVALID"))
                continue
            text,status = _decode_consensus(raw_name)
            candidates.append(dict(path=name,payload_sha256=sha,geometry=[m.width,m.height],
                relation=relation(frame,visual,m,sha),name=text,name_status=status,raw_name_sha256=digest(raw_name)))
        if kind=="LS2MAP":
            require(sum(c["relation"]=="EXACT_SERVER_PAYLOAD" and c["path"]==token.casefold() for c in candidates)==1,
                    "observed server payload not bound")
        name,status=name_binding(candidates)
        result.append(dict(floor=floor,layout=frame["layout"],payload_sha256=frame["payload_sha256"],
            name=name,name_status=status,server_candidates=candidates))
    return dict(schema="stoneage.map-world.residual-identity.r1",source_scope="LATER_RECOVERED25",
        source_members_verified=len(server_paths),rows=result,counts=dict(Counter(r["name_status"] for r in result)),
        relation_counts=dict(Counter(c["relation"] for r in result for c in r["server_candidates"])),
        official_deployment_verified=False,new_active_edges=0,actual_arrivals=[],raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--server",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.server),sort_keys=True))
