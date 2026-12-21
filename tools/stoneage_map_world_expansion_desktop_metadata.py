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

# Evidence opened by the desktop after the initial floor 40 connections.
# Pin complete receipts, including the incident list read indirectly by the
# preserved corridor validator. Never package the owner's mapwarp.txt.
ADMISSION_PINS = {
    "research/recovered/STONEAGE-MAP-WORLD-PRESERVED-CORRIDORS-20261221.json": "c37381be84c679114287b3420347f22a5db36e37",
    "research/recovered/STONEAGE-MAP-WORLD-PRESERVED-CORRIDOR-CARRIER-CI-20261221.json": "c02abe11c9ea492805566f3b62a35888527f9f75",
    "research/recovered/STONEAGE-MAP-WORLD-MAPWARP-FRONTIER-20261221.json": "78f71a4084b535ad223202beb6095dad4cd6627e",
    "research/recovered/STONEAGE-MAP-WORLD-103-CORRIDOR-REPLAY-CI-20261221.json": "8d91d439463d88f126485b60d275e1612ab7cb77",
    "research/recovered/STONEAGE-MAP-WORLD-5107-30607-REPLAY-CI-20261221.json": "520f6f96a42875393cda97951dd362228b2b2589",
    "research/recovered/STONEAGE-MAP-WORLD-30607-RETURN-CI-20261221.json": "7178bd3d5b9a40cd2dd9121e0672ca2fbf4d5491",
    "research/recovered/STONEAGE-MAP-WORLD-TABLE-ONLY-REPLAY-CI-20261221.json": "0d2013b66f309b14ae0c04f79f1b11e942268a78",
    "research/recovered/STONEAGE-MAP-WORLD-TABLE-ONLY-CONTINUATION-CI-20261221.json": "4eac984143b4651fc791e4d0e9b5b4254adc98ad",
}


def _verified_rows(root, pins):
    rows={}
    for name,pin in pins.items():
        raw=(Path(root)/name).read_bytes()
        if sha1(b"blob %d\0"%len(raw)+raw).hexdigest()!=pin:
            raise ValueError("connected source receipt identity: "+name)
        rows[name]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return rows


def connected_metadata(root=ROOT):
    return _verified_rows(root, CONNECTED_PINS)


def admission_metadata(root=ROOT):
    return _verified_rows(root, ADMISSION_PINS)


def desktop_runtime_metadata(root=ROOT):
    """The exact public inputs shared by the portable build and its runtime trace."""
    return {**expansion_metadata(root), **connected_metadata(root), **admission_metadata(root)}
