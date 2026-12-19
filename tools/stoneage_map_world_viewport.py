"""Bounded viewport for the original-PC reference; not a native renderer.

The canonical runtime determines position, map bytes and collision. Rendering
admits exact mixed25 client DATs and source-qualified canonical LS2MAP
layouts using existing MAP09/TW1 image evidence. No invented tiles or raw public exports.
"""
from __future__ import annotations
from pathlib import Path
import json
from PIL import Image, ImageDraw
from tools.stoneage_recovered25_region_payload import (
    EngineNeutralMapRegion, CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE,
)
from tools.stoneage_map06_two_original_scenes import META, source_images
from tools.stoneage_map08_private_dat_batch import pinned
from tools.stoneage_map09_batch_scenes import ready_names
from tools.stoneage_scene21_town1000 import render
from tools.stoneage_map09_runtime_source import Map09RuntimeSource
from tools.stoneage_map_actor_preview import ActorPreview
from tools.stoneage_map_world_server_visual import ServerVillageViewportSource, canonical_server_pins


def placements(region):
    if not isinstance(region,EngineNeutralMapRegion):
        raise TypeError("expected engine-neutral map region")
    w=region.x2-region.x1+1
    order=sorted(((x,y) for y in range(region.y1,region.y2+1)
                  for x in range(region.x1,region.x2+1)),key=lambda p:(p[0]-p[1],-p[0]))
    rows=[]
    for layer,plane in (("tile",region.tile_ids),("parts",region.object_ids)):
        for x,y in order:
            key=plane[(y-region.y1)*w+x-region.x1]
            if key>99:
                rows.append(dict(layer=layer,xy=[x,y],image_key=key,
                                 anchor=[(x+y)*32,(y-x)*24]))
    return rows


class SourceMapViewport:
    """Reuse the pinned private pixel reader; cache admitted images in memory."""
    def __init__(self, tiles: Path | None = None, *, map09: Path | None = None, actor_preview: Path | None = None, village_exit: Path | None = None, village1000: Path | None = None, village3000: Path | None = None, village_all: Path | None = None, server_map_root: Path | None = None, world_gap: Path | None = None, client_dat_dir: Path | None = None, expansion=None):
        self.expansion=expansion
        if (tiles is None) == (map09 is None):
            raise ValueError("select exactly one qualified pixel source")
        if village_exit is not None and map09 is None:
            raise ValueError("village exit supplement requires MAP09")
        self.tiles=Path(tiles) if tiles is not None else None
        self.pins=pinned()
        self.ready=ready_names(json.loads(META.read_bytes()))
        self.images={}
        self.records={}
        self.actor=ActorPreview(actor_preview) if actor_preview is not None else None
        if (village1000 is not None or village3000 is not None or village_all is not None or server_map_root is not None or world_gap is not None or client_dat_dir is not None) and map09 is None:
            raise ValueError("server visual bridge requires MAP09")
        self.server_visual=ServerVillageViewportSource(server_map_root,pins=canonical_server_pins()) if server_map_root is not None else None
        self.map09=Map09RuntimeSource(map09,village_exit=village_exit,village1000=village1000,village3000=village3000,village_all=village_all,world_gap=world_gap,client_dat_dir=client_dat_dir) if map09 is not None else None

    def set_actor_pose(self,key,index):
        if self.actor is not None:self.actor.pose(key,index)

    def close(self):
        if getattr(self,"map09",None) is not None:
            self.map09.close()
        self.images.clear()
        self.records.clear()

    def frame(self, region, position, *, size=(960,640)):
        p=region.payload
        if not isinstance(p,EngineNeutralMapRegion):
            raise ValueError("no admitted engine-neutral visual source")
        expansion=getattr(self,"expansion",None)
        if expansion is not None and expansion.has_floor(p.floor_id):
            frame,receipt=expansion.render_runtime_frame(region,position,size=size)
            cx,cy=size[0]//2,size[1]//2
            actor=getattr(self,"actor",None)
            if actor is None:
                ImageDraw.Draw(frame).polygon([(cx,cy-7),(cx+7,cy),(cx,cy+7),(cx-7,cy)],fill="white",outline="black")
                actor_receipt={}
            else:
                actor_receipt=actor.draw(frame,(cx,cy))
            return frame,{**receipt,"player_marker_only":actor is None,**actor_receipt}
        name=f"{p.floor_id}.dat"
        source=getattr(self,"map09",None)
        server=p.source_kind==SERVER_LS2MAP_TWO_PLANE
        server_visual=getattr(self,"server_visual",None)
        partial=server or (source is not None and source.supports_partial_floor(p.floor_id))
        pin=self.pins.get(name)
        if pin is None and source is not None:
            pin=source.supplemental_dat_pin(p.floor_id)
        if server:
            if server_visual is None or source is None:
                raise ValueError("server layout visual source unavailable")
        elif p.source_kind!=CLIENT_DAT_THREE_PLANE or (
                (name not in self.ready and not partial) or pin is None or
                p.payload_sha256!=pin[1]):
            raise ValueError("floor lacks exact admitted DAT and TW1 image crosswalk")
        if region.provenance.get("payload_sha256")!=p.payload_sha256:
            raise ValueError("region provenance mismatch")
        request=region.request
        if (request.floor_id,request.x1,request.y1,request.x2,request.y2)!=(p.floor_id,p.x1,p.y1,p.x2,p.y2):
            raise ValueError("region rectangle mismatch")
        if position.floor_id!=p.floor_id or not(p.x1<=position.x<=p.x2 and p.y1<=position.y<=p.y2):
            raise ValueError("position outside viewport")
        if len(size)!=2 or any(type(v) is not int or not 1<=v<=2048 for v in size):
            raise ValueError("bounded viewport canvas required")
        if server:
            server_visual.verify_region(p)
        elif source is not None:
            source.verify_region(p)
        rows=placements(p)
        wanted={r["image_key"] for r in rows}
        if server and not wanted<=source.qualified_image_keys():
            raise ValueError("server layout viewport has an unqualified image")
        missing=wanted-self.images.keys()
        if missing:
            images,records,_=(source.load(missing) if source is not None else source_images(self.tiles,missing))
            if set(images)!=missing or set(records)!=missing:
                raise ValueError("incomplete admitted image set")
            self.images.update(images)
            self.records.update(records)
        cx,cy=size[0]//2,size[1]//2
        origin=[cx-(position.x+position.y)*32,cy-(position.y-position.x)*24]
        frame=render(self.images,self.records,rows,False,True,False,origin,size)
        actor=getattr(self,"actor",None)
        actor_receipt={}
        if actor is None:
            # Explicit UI marker when no admitted private actor pack was selected.
            d=ImageDraw.Draw(frame)
            d.polygon([(cx,cy-7),(cx+7,cy),(cx,cy+7),(cx-7,cy)],fill="white",outline="black")
        else:
            actor_receipt=actor.draw(frame,(cx,cy))
        late=getattr(source,"later_visual_fallback_keys",lambda keys:[])(wanted)
        return frame,dict(floor=p.floor_id,rectangle=(p.x1,p.y1,p.x2,p.y2),
                          later_PC_visual_fallback_aliases=late,
                          payload_sha256=p.payload_sha256,drawn_positions=len(rows),
                          low_nonzero_not_drawn=sum(0<v<=99 for v in p.tile_ids+p.object_ids),
                          exact_runtime_DAT_planes_verified=source is not None and not server,
                          exact_runtime_LS2MAP_planes_verified=server,
                          server_layout_reference=server,
                          full_server_floor_image_inventory_qualified=bool(server and source.has_full_server_image_inventory(p.floor_id,p.payload_sha256)),
                          historical_client_DAT_equivalence_verified=False,
                          partial_floor_viewport_only=partial,
                          player_marker_only=actor is None,original_renderer_verified=False,
                          official_same_deployment_verified=False,**actor_receipt)
