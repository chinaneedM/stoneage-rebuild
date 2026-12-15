"""Qualified owner-local TW1 actor preview. No native action/selector claim."""
from __future__ import annotations
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import zipfile
from PIL import Image

ARCHIVE=(80308,"6a13803254ce5df14aafe10ce14f9aa76e2b968807872e17cbbd3f8333e3b4f1")
RECEIPT_SHA="c6cd4cb98f7504500c6033aa4370a6428e6792d7aa51d7b2d158a873ee20da84"
DIRECTION={"Down":0,"Left":2,"Right":6,"Up":4,"c":7,"e":5,"q":3,"z":1}

def require(ok,reason):
    if not ok:raise ValueError(reason)

class ActorPreview:
    """Load all 24 admitted PNGs and 32 source frame positions once."""
    def __init__(self,path:Path):
        with Path(path).open("rb") as f:raw=f.read(ARCHIVE[0]+1)
        require((len(raw),sha256(raw).hexdigest())==ARCHIVE,"actor preview archive identity")
        with zipfile.ZipFile(BytesIO(raw)) as z:
            receipt=z.read("receipt.json")
            require(sha256(receipt).hexdigest()==RECEIPT_SHA,"actor receipt identity")
            r=json.loads(receipt)
            require(r["schema"]=="stoneage.map-world.actor-preview.r1" and r["graphic"]==100000
                    and r["action"]==3 and r["preview_direction_mapping"]==DIRECTION,
                    "actor selector identity")
            require(all(r[k] is False for k in ("native_action_name_verified","native_direction_mapping_verified",
                    "native_occlusion_verified","native_timing_verified")),"actor evidence scope")
            self.sequences={a["direction"]:a["frames"] for a in r["sequences"]}
            require(len(r["sequences"])==8 and set(self.sequences)==set(range(8))
                    and all(len(a)==4 for a in self.sequences.values()),"actor frame sequence count")
            wanted={f[0] for frames in self.sequences.values() for f in frames}
            require(len(wanted)==24 and set(r["bitmaps"])=={str(n) for n in wanted},
                    "actor bitmap inventory")
            require(len(z.namelist())==25 and set(z.namelist())=={"receipt.json",*(f"frames/{n}.png" for n in wanted)},
                    "actor archive inventory")
            self.images={}
            self.records={}
            for n in sorted(wanted):
                row=r["bitmaps"][str(n)]
                png=z.read(f"frames/{n}.png")
                require(sha256(png).hexdigest()==row["png_sha256"],"actor PNG identity")
                with Image.open(BytesIO(png)) as im:
                    rgba=im.convert("RGBA")
                require(rgba.size==(row["width"],row["height"]) and
                        sha256(rgba.tobytes()).hexdigest()==row["rgba_sha256"],"actor pixel identity")
                self.images[n]=rgba
                self.records[n]=row
        self.key="Down"
        self.index=0

    def pose(self,key,index):
        require(key in DIRECTION and type(index) is int and 0<=index<4,"actor preview pose")
        self.key=key
        self.index=index

    def draw(self,canvas,anchor):
        direction=DIRECTION[self.key]
        n,dx,dy,_=self.sequences[direction][self.index]
        row=self.records[n]
        canvas.alpha_composite(self.images[n],(anchor[0]+row["xoff"]+dx,anchor[1]+row["yoff"]+dy))
        return dict(actor_graphic=100000,actor_action=3,actor_direction=direction,
                    actor_frame_index=self.index,actor_bitmap=n,
                    actor_source_preview_verified=True,native_action_name_verified=False,
                    native_direction_mapping_verified=False,native_timing_verified=False,
                    native_occlusion_verified=False)
