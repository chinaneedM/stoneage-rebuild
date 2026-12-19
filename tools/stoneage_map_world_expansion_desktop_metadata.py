"""Exact public derived metadata closure from successful owner-direct CI.
No source archive, map, image or save bytes in the build manifest.
"""
from pathlib import Path
from hashlib import sha256, sha1
import json

ROOT=Path(__file__).resolve().parents[1]
MANIFEST="game/STONEAGE-MAP-WORLD-EXPANSION-DESKTOP-METADATA-R1.json"

def expansion_metadata(root=ROOT):
    root=Path(root)
    m=json.loads((root/MANIFEST).read_bytes())
    if (m["schema"],m["source_head"],m["run_id"],m["job_id"])!=(
        "stoneage.map-world.expansion-desktop-metadata.r1",
        "e4b633432dae162fa1d54cf15ad30c13f206cff6",50510395791,155853176472):
        raise ValueError("expansion metadata receipt identity")
    rows=m["files"]
    if len(rows)!=32 or sum(r["bytes"] for r in rows.values())!=33014001:
        raise ValueError("expansion metadata extent")
    for name,r in rows.items():
        p=Path(name)
        if p.is_absolute() or ".." in p.parts or not (p.parts[:1]==("game",) or p.parts[:2]==("research","recovered")):
            raise ValueError("invalid derived metadata path")
        raw=(root/p).read_bytes()
        if (len(raw),sha256(raw).hexdigest())!=(r["bytes"],r["sha256"]):
            raise ValueError("expansion metadata identity: "+name)
    return rows

# These are independently accepted derived source receipts, not raw assets.
CONNECTED_PINS={
    "research/recovered/STONEAGE-MAP-WORLD-1067-WARP-CENSUS-CI-20261220.json":"9a2485eb8907297a3b7cb40d4fa094b638024dff",
    "research/recovered/STONEAGE-MAP-WORLD-FLOOR40-INGRESS-WARPMAN-CI-20261220.json":"0c92655e7c553ba485cfd0807406cf023b7b7cfe",
    "research/recovered/STONEAGE-INTEGRATION80-DUNGEON03-NPC-WARP-DAT-SOURCE-R1.json":"af8bfb07a1446cde2cdd727a57e032c6b77cc13b",
}

def connected_metadata(root=ROOT):
    rows={}
    for name,pin in CONNECTED_PINS.items():
        raw=(Path(root)/name).read_bytes()
        if sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=pin:
            raise ValueError("connected source receipt identity: "+name)
        rows[name]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return rows
