"""Restricted original-source viewport acceptance, never a general map provider.

The only supported positions are the 61 already admitted quiz stands/landings.
Decode the 50 actual required images from the whole pinned original PC files.
Compare the 45 retained MAP09 records and 5 strict gap rows to the previously
qualified private evidence. Reuse the unchanged production renderer, but not
a substitute or synthetic image. Keep all pixels in process memory.
"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import struct

from PIL import Image, ImageDraw
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_quiz_world_transaction import accepted_live
from tools.stoneage_item06_mixed25_item_pixels import ASSETS, source_pin, render_bitmap
from tools.stoneage_map_world_real_start_smoke import decode_missing_rows
from tools.stoneage_tw10_palette import initial_rgb
from tools.stoneage_map_world_viewport import SourceMapViewport
from tools.stoneage_map_world_server_visual import ServerVillageViewportSource, canonical_server_pins
from tools.stoneage_recovered25_region_payload import CLIENT_DAT_THREE_PLANE, SERVER_LS2MAP_TWO_PLANE

BASE_INDEX=dict([
    (5002,1617),(5051,1666),(5052,1667),(5053,1668),(5054,1669),
    (5106,1721),(5108,1723),(5109,1724),(5110,1725),(5111,1726),
    (5112,1727),(5113,1728),(5114,1729),(5115,1730),(5116,1731),
    (5117,1732),(5118,1733),(5119,1734),(5121,1736),(5122,1737),
    (5124,1739),(5128,1743),(5135,1750),(5136,1751),(5137,1752),
    (10214,4604),(11088,4988),(12041,5085),(12042,5038),(12044,5040),
    (12045,5068),(12046,5069),(12047,5070),(12403,5188),(12617,5094),
    (12618,5095),(12619,5096),(12623,5006),(12656,5012),(12666,5099),
    (12668,5101),(12845,5148),(14709,5642),(14710,5643),(14711,5644)])
GAP_IDS=frozenset((9420,9421,9422,9423,10940))
BASE_SHA="d4ed52660cbc43d03f1369d651fd90dfcddadefb20d161f26d0426b5a24009f5"
PLAN_SHA="8f768d9f021de3d3b7d68041a7ae3659ef92214a7ba27ce8133e1eefbe732cba"
DAT_SHA="500841e03f43f3e171266b47e09658eee32917fd363790370033b82b8320056a"
GAP_BLOB="c330b1fd9353f9186190cb18f85b2b6604ac1ace"
FOUR={
    (812,27,14):"b9fbc259de1dd6677bed74acaab5c0e486a199e07749d6610c71f516f6b85cef",
    (812,28,13):"5f7204259079a1cecf3b1cf52b189fc334daf469470c4df0191b6d70929c3645",
    (812,28,15):"3d0dd4b6b5eb3fe363d2053daafc157ddb3301cdb9f629cd2e2e5994151f7a1d",
    (812,29,14):"e35d4ef7a25884ba0ad0d31e1e685fef7ac4731d3e2cc0e39356e6ae1e0d1cb1",
}
SIZE=(960,640)


def digest(raw):return sha256(raw).hexdigest()


def numeric_hash(value):return digest(json.dumps(value,separators=(",",":")).encode())


def plan():
    o=accepted_live()
    rows=[("stand",c["floor"],tuple(p)) for c in o["contacts"] for p in c["qualified_stands"]]
    rows.extend(("landing",r["floor"],tuple(r["position"])) for r in o["landings"])
    require(len(rows)==len({r[2] for r in rows})==61
            and len({r[2][0] for r in rows})==28
            and sum(r[0]=="stand" for r in rows)==25
            and {r[2] for r in rows if r[2][0]==812}==set(FOUR),
            "different accepted visual scope")
    return rows


def binary_image(png,w,h):
    with Image.open(BytesIO(png)) as im:
        rgba=im.convert("RGBA")
    require(rgba.size==(w,h) and set(rgba.getchannel("A").getdata())<={0,255},
            "different exact source RGBA")
    return rgba


def pixels(adrn,real,palette):
    for path,name in ((adrn,"adrn_15.bin"),(real,"real_15.bin"),(palette,"Palet_1.sap")):
        source_pin(Path(path),ASSETS[name])
    raw=Path(adrn).read_bytes()
    pal=initial_rgb(Path(palette).read_bytes())
    images,records,observed={},{},[]
    def put(alias,img,w,h,xoff,yoff):
        images[alias]=img
        records[alias]=dict(width=w,height=h,xoff=xoff,yoff=yoff)
    with Path(real).open("rb") as stream:
        for alias,index in sorted(BASE_INDEX.items()):
            record=raw[index*80:(index+1)*80]
            bitmap,start,length,xoff,yoff,w,h=struct.unpack_from("<IIIiiii",record)
            require(struct.unpack_from("<I",record,76)[0]==alias and
                    16<=length<=1000000 and start+length<=ASSETS["real_15.bin"][0]
                    and 0<w<=1024 and 0<h<=1024,"different pinned MAP09 ADRN")
            stream.seek(start);block=stream.read(length)
            require(len(block)==length,"short exact MAP09 RD")
            status,error,indices,png=render_bitmap(block,w,h,pal)
            require(status=="strict" and error is None and indices is not None and png is not None,
                    "different retained MAP09 decode")
            img=binary_image(png,w,h)
            observed.append([alias,index,digest(record),digest(block),digest(indices),
                             digest(img.tobytes()),w,h,xoff,yoff])
            put(alias,img,w,h,xoff,yoff)
        require(len(observed)==45 and numeric_hash(observed)==BASE_SHA,
                "different actual MAP09 image/record/index/RGBA witness")
        pngs={}
        got=decode_missing_rows(GAP_IDS,raw,stream,ASSETS["real_15.bin"][0],pal,
                                emit_png=lambda k,b:pngs.__setitem__(k,b))
        old=_load("STONEAGE-MAP-WORLD-GAP-IMAGE-SOURCE-R8.json",GAP_BLOB)
        expected=[r for r in old["decode"]["records"] if r["alias"] in GAP_IDS]
        require(got==expected and len(got)==5 and set(pngs)==GAP_IDS,
                "different five strict original gap images")
        for row in got:
            k,w,h,x,y=(row[s] for s in ("alias","width","height","xoff","yoff"))
            put(k,binary_image(pngs[k],w,h),w,h,x,y)
    require(set(images)==set(records)==set(BASE_INDEX)|GAP_IDS and len(images)==50,
            "different restricted pixel inventory")
    return images,records


class RestrictedSource:
    """Exact 812 DAT and fifty decoded images, not a complete MAP09 archive."""
    def __init__(self,client,images,records):
        paths=[p for p in Path(client).iterdir() if p.is_file() and p.name.casefold()=="812.dat"]
        require(len(paths)==1,"different original 812 DAT member")
        raw=paths[0].read_bytes()
        require(len(raw)==15008 and digest(raw)==DAT_SHA and struct.unpack_from("<II",raw)==(50,50),
                "different original 812 DAT")
        self.planes=[struct.unpack_from("<2500H",raw,8+5000*i) for i in range(3)]
        self.images,self.records=images,records
    def supports_partial_floor(self,floor):return False
    def supplemental_dat_pin(self,floor):return None
    def qualified_image_keys(self):return set(self.images)
    def has_full_server_image_inventory(self,floor,sha):return False
    def later_visual_fallback_keys(self,wanted):return []
    def verify_region(self,p):
        require(p.floor_id==812 and p.source_kind==CLIENT_DAT_THREE_PLANE
                and p.payload_sha256==DAT_SHA and (p.map_width,p.map_height)==(50,50),
                "different exact DAT region")
        for full,actual in zip(self.planes,(p.tile_ids,p.object_ids,p.event_ids),strict=True):
            want=tuple(full[y*50+x] for y in range(p.y1,p.y2+1) for x in range(p.x1,p.x2+1))
            require(want==actual,"different exact DAT plane")
    def load(self,wanted):
        require(set(wanted)<=self.images.keys(),"unqualified image outside restricted scope")
        return ({k:self.images[k] for k in wanted},{k:self.records[k] for k in wanted},{})
    def close(self):pass


def plane_hash(plane):return digest(struct.pack("<"+"H"*len(plane),*plane))


def independent(region,pos,images,records):
    """Separate pixel-mask paste, no production placements/render helpers."""
    x1,y1,x2,y2=region.x1,region.y1,region.x2,region.y2
    w=x2-x1+1
    out=Image.new("RGBA",SIZE,(17,35,42,255))
    ox,oy=480-(pos.x+pos.y)*32,320-(pos.y-pos.x)*24
    count=0
    for plane in (region.tile_ids,region.object_ids):
        for diagonal in range(x1-y2,x2-y1+1):
            for x in range(x2,x1-1,-1):
                y=x-diagonal
                if not y1<=y<=y2:continue
                k=plane[(y-y1)*w+x-x1]
                if k<=99:continue
                im=images[k];r=records[k]
                out.paste(im,(ox+(x+y)*32+r["xoff"],oy+(y-x)*24+r["yoff"]),im.getchannel("A"))
                count+=1
    return out,count


class QuizViewport(SourceMapViewport):
    """Restricted acceptance-only SourceMapViewport; never owner startup."""
    def __init__(self,client,server,adrn,real,palette):
        images,records=pixels(adrn,real,palette)
        self.expected={point:(role,owner) for role,owner,point in plan()}
        self.observed={}
        self.wanted=set()
        self.expansion=None;self.actor=None;self.tiles=None
        self.pins={"812.dat":(15008,DAT_SHA)};self.ready={"812.dat":True}
        self.images={};self.records={}
        self.map09=RestrictedSource(client,images,records)
        pins=canonical_server_pins()
        floors={p[0] for p in self.expected}-{812}
        require(len(floors)==27 and floors<=pins.keys(),"different supplemental server floor set")
        self.server_visual=ServerVillageViewportSource(server,pins={f:pins[f] for f in floors})
    def frame(self,region,position,*,size=SIZE):
        key=(position.floor_id,position.x,position.y)
        require(key in self.expected and tuple(size)==SIZE,"outside restricted quiz view")
        p=region.payload
        rect=[max(0,key[1]-8),max(0,key[2]-8),min(49,key[1]+8),min(49,key[2]+8)]
        require((p.map_width,p.map_height)==(50,50) and [p.x1,p.y1,p.x2,p.y2]==rect
                and p.source_kind==(CLIENT_DAT_THREE_PLANE if key[0]==812 else SERVER_LS2MAP_TWO_PLANE),
                "different admitted view geometry/provider")
        got,receipt=super().frame(region,position,size=size)
        expected,count=independent(p,position,self.map09.images,self.map09.records)
        rgba=digest(expected.tobytes())
        if key in FOUR:require(rgba==FOUR[key],"different independent local 812 witness")
        ImageDraw.Draw(expected).polygon([(480,313),(487,320),(480,327),(473,320)],fill="white",outline="black")
        require(got.tobytes()==expected.tobytes() and receipt["drawn_positions"]==count
                and receipt["player_marker_only"] and not receipt["later_PC_visual_fallback_aliases"],
                "actual production frame differs from independent exact source composition")
        aliases={k for k in (*p.tile_ids,*p.object_ids) if k>99}
        self.wanted.update(aliases)
        role,owner=self.expected[key]
        row=dict(role=role,owner=owner,position=list(key),rectangle=rect,
                 source_kind=p.source_kind,source_sha256=p.payload_sha256,
                 plane_sha256=[plane_hash(p.tile_ids),plane_hash(p.object_ids)],
                 prior_missing=sorted(aliases&GAP_IDS),aliases=len(aliases),
                 draw_positions=count,frame_sha256=rgba,marker_frame_sha256=digest(got.tobytes()))
        require(key not in self.observed or self.observed[key]==row,"nondeterministic actual frame")
        self.observed[key]=row
        return got,receipt
    def proof(self):
        require(set(self.observed)==set(self.expected)
                and self.wanted==set(BASE_INDEX)|GAP_IDS,"incomplete actual view scope")
        rows=[self.observed[p] for _,_,p in plan()]
        check=[[r["role"],r["owner"],r["position"],r["rectangle"],r["plane_sha256"],r["prior_missing"]] for r in rows]
        require(numeric_hash(check)==PLAN_SHA,"different original viewport plane and missing-image witness")
        return dict(verified=True,rows=rows,positions=61,map_floors=28,source_images=50,
                    prior_map09_images=45,strict_gap_images=5,local_812_frames_matched=4,
                    independent_composition_matched=61,production_renderer=True,
                    restricted_test_source=True,player_marker_only=True,original_renderer=False,
                    full_owner_pack_verified=False,raw_published=False)


