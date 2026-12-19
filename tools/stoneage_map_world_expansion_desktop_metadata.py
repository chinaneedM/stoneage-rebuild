"""Exact public derived metadata closure from successful owner-direct CI.
No source archive, map, image or save bytes in the build manifest.
"""
from pathlib import Path
from hashlib import sha256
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
