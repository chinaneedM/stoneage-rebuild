"""Independently verify canonical LS2MAP planes before drawing.

This is a modern server-layout reference using source-qualified image aliases,
not an assertion that the historical client DAT or native renderer is identical.
No event plane or original bytes are invented or exported.
"""
from pathlib import Path
from hashlib import sha256
from tools.stoneage_server_static_map import parse_ls2map
from tools.stoneage_recovered25_region_payload import (
    SERVER_LS2MAP_TWO_PLANE, EVENT_PLANE_SEPARATE,
)

# Exact recovered25 supplemental world audit: UNIQUE server source per floor.
PINS={
    1000: ("sainasu/samugiru/samugiru",(160,160),"ae6f98ca63de56431d63f5ce6471a0504171434dfe4e7c77e4f9ae98a305a789"),
    2000: ("sainasu/marinasu/marinasu",(150,150),"2dc49464ae468b0ef337024855314726bb6de46245d73cb78cdba7b32f72f4a4"),
    3000: ("jyaruga/jaja/jaja",(150,150),"552334627965251e54e6fafa9802dbe4fc8da3d0f311a298c204f63da6f50c5f"),
    4000: ("jyaruga/karutana/karutana",(150,150),"2982d3a725a535e83070f43fe6faeb2523a514652e5d10d87d839a1419e70929"),
}

def require(ok, reason):
    if not ok:raise ValueError(reason)

def canonical_server_pins():
    """Reuse the accepted whole-world source identity, not a new map graph."""
    from tools.stoneage_materializable_world_topology import load_materializable_runtime_topology
    rows=load_materializable_runtime_topology().extension.resolved_by_floor
    pins={}
    for floor,row in rows.items():
        paths=sorted(row.server_paths,key=str.lower)
        require(bool(paths),"canonical server floor lacks path")
        pins[floor]=(paths[0].replace("\\","/").lstrip("./"),
                     (row.width,row.height),row.map_sha256)
    for floor,old in PINS.items():
        require(floor in pins and pins[floor][1:]==old[1:],
                "historical village source identity drift")
    return pins

class ServerVillageViewportSource:
    def __init__(self, root, *, pins=None):
        root=Path(root)
        require(root.is_dir(),"server map root missing")
        self.pins=dict(PINS if pins is None else pins)
        wanted={v[0].casefold() for v in self.pins.values()}
        self.paths={}
        for path in root.rglob("*"):
            if path.is_file():
                rel=path.relative_to(root).as_posix().casefold()
                if rel in wanted:
                    require(rel not in self.paths,"duplicate village server source")
                    self.paths[rel]=path
        self._last=None

    def verify_region(self,p):
        require(p.source_kind==SERVER_LS2MAP_TWO_PLANE and p.event_ids is None and
                p.event_plane_status==EVENT_PLANE_SEPARATE,"server event-plane boundary")
        require(p.floor_id in self.pins,"server visual floor not qualified")
        rel,geometry,digest=self.pins[p.floor_id]
        require((p.map_width,p.map_height)==geometry and p.payload_sha256==digest,
                "server layout geometry or identity mismatch")
        require(0<=p.x1<=p.x2<p.map_width and 0<=p.y1<=p.y2<p.map_height,
                "server layout viewport rectangle outside source")
        if self._last is None or self._last.floor_id!=p.floor_id:
            require(rel.casefold() in self.paths,"pinned server map absent")
            raw=self.paths[rel.casefold()].read_bytes()
            require(sha256(raw).hexdigest()==digest,"server map source bytes drift")
            parsed=parse_ls2map(raw)
            require(parsed.floor_id==p.floor_id and (parsed.width,parsed.height)==geometry,
                    "server map header drift")
            self._last=parsed
        for full,actual in ((self._last.tile_ids,p.tile_ids),(self._last.object_ids,p.object_ids)):
            expected=tuple(full[y*p.map_width+x] for y in range(p.y1,p.y2+1) for x in range(p.x1,p.x2+1))
            require(expected==actual,"server layout viewport plane drift")
        return True
