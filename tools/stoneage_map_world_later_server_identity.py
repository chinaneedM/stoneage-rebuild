"""Screen later community PC server map blobs against dated recovered DAT.

No later server file is executed, admitted to runtime, or published.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1,sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile
from tools.stoneage_map_world_inventory_audit import ROOT, require, unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_residual_identity import header_name, relation, name_binding
from tools.stoneage_stable_map_name_decode_probe import _decode_consensus
from tools.stoneage_server_static_map import parse_ls2map

MANIFEST=ROOT/"STONEAGE-MAP-WORLD-LATER-SERVER-CANDIDATES-20261220.json"
IDENTITY=ROOT/"STONEAGE-MAP-WORLD-RESIDUAL-IDENTITY-CI-20261220.json"

def qualify(raw,row):
    require(len(raw)==row["bytes"] and
            sha1(b"blob %d"%len(raw)+bytes(1)+raw).hexdigest()==row["git_blob"],"later Git blob identity")

def compare_candidate(row,raw,frame,planes):
    qualify(raw,row)
    base=dict(path=row["path"],git_blob=row["git_blob"],payload_sha256=sha256(raw).hexdigest())
    try:
        m=parse_ls2map(raw)
    except ValueError:
        return dict(base,relation="INVALID_LS2MAP",name=None,name_status="INVALID")
    if m.floor_id!=row["token"]:
        return dict(base,relation="HEADER_ID_DIFFERENCE",header_floor=m.floor_id,name=None,name_status="UNBOUND")
    name,status=_decode_consensus(header_name(raw))
    return dict(base,geometry=[m.width,m.height],relation=relation(frame,planes,m,base["payload_sha256"]),
                name=name,name_status=status,raw_name_sha256=sha256(header_name(raw)).hexdigest())

def audit(client,archive):
    manifest=json.loads(MANIFEST.read_bytes())
    source=manifest["primary"]
    require(source["commit"]=="1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56" and
            source["map_tree"]=="ea3958c00dc65b0dfac1478761a7e5db1a910c78","later source identity")
    prior=json.loads(pinned(IDENTITY,"13e19548057033bb6bc9be0f107f276c4983a5a1"))["result"]
    targets=unique((r["floor"],r) for r in prior["rows"] if r["name_status"]=="NO_EXACT_LAYOUT_NAME")
    require(len(targets)==170 and len(manifest["rows"])==146,"candidate scope")
    candidates=defaultdict(list)
    for row in manifest["rows"]:
        require(row["token"] in targets and row["path"].split("/")[-1]==str(row["token"]),"candidate token")
        candidates[row["token"]].append(row)
    require(len(candidates)==137 and set(manifest["unmatched_tokens"])==set(targets)-set(candidates),"candidate coverage")
    unique((r["path"],r) for r in manifest["rows"])
    paths=unique((p.name.casefold(),p) for p in client.iterdir() if p.is_file())
    rows=[]
    with ZipFile(archive) as z:
        prefix="StoneAge-"+source["commit"]+"/"+source["prefix"]
        for f,original in sorted(targets.items()):
            raw=paths[str(f)+".dat"].read_bytes()
            require(sha256(raw).hexdigest()==original["payload_sha256"],"historical DAT identity")
            w,h=struct.unpack_from("<II",raw);n=w*h
            require(w>0 and h>0 and len(raw)==8+6*n,"DAT extent")
            p=struct.unpack_from(f"<{2*n}H",raw,8);planes=(p[:n],p[n:])
            frame=dict(visual_source="DAT",payload_sha256=original["payload_sha256"],geometry=[w,h])
            records=[]
            for row in candidates[f]:
                info=z.getinfo(prefix+row["path"])
                require(info.file_size==row["bytes"],"later archive member extent")
                records.append(compare_candidate(row,z.read(info),frame,planes))
            name,status=name_binding(records)
            rows.append(dict(floor=f,dat_sha256=original["payload_sha256"],geometry=[w,h],
                later_reference_name=name,later_name_status=status,server_candidates=records))
    return dict(schema="stoneage.map-world.later-server-identity.r1",source_commit=source["commit"],
        rows=rows,candidate_files=sum(len(r["server_candidates"]) for r in rows),
        relation_counts=dict(Counter(c["relation"] for r in rows for c in r["server_candidates"])),
        name_counts=dict(Counter(r["later_name_status"] for r in rows)),
        official_deployment_verified=False,original_2003_name_proven=False,new_active_edges=0,
        actual_arrivals=[],raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--client",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.client,a.archive),sort_keys=True))
