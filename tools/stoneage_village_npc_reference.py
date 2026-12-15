"""Bounded, owner-local recovered25 village NPC dialogue reference.

This is a read-only projection of exact private source files, not a spawn or
collision registry. No original names/dialogue or images are stored in Git.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from io import BytesIO
from PIL import Image
import re
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_runtime_occupancy_registry import LiveRuntimeObject
from tools.stoneage_map_collision_model import CHARACTER

CREATE_REF="genout/1000npc_m.create"
CREATE_SHA="c9b000a836b0aae3d88358097039f1beea020d92ba84f6ccc338bb54bc478240"
TEXT_SHA="8b9370f1f866af9350ff2b32c009b7fa90c30d353d877713efb99b9db992cf68"
CELLS=((97,43),(97,46))
TEMPLATE_REF="genout/npcgen.template"
TEMPLATE_SHA="0c5a58d5e31cafd3b58ccc1fa88fee7d1f95d12c0b87b04db9f06fea3b2a4df3"

@dataclass(frozen=True)
class VillageNpcReference:
    position: MapPosition
    graphic_id: int
    name: str
    dialogue: str
    source_ref: str

    @property
    def object_id(self):
        p=self.position
        return f"npc-village-reference:{p.floor_id}:{p.x}:{p.y}"

    def visible(self,position,rectangle):
        x1,y1,x2,y2=rectangle
        return (position.floor_id==self.position.floor_id and
                x1<=self.position.x<=x2 and y1<=self.position.y<=y2)

    def near(self,position):
        return (position.floor_id==self.position.floor_id and
                max(abs(position.x-self.position.x),
                    abs(position.y-self.position.y))==1)

def _read(root,ref,digest):
    target=(root/ref).resolve()
    if not target.is_relative_to(root):
        raise ValueError("NPC source path outside owner-local root")
    raw=target.read_bytes()
    if sha256(raw).hexdigest()!=digest:
        raise ValueError("NPC source digest mismatch: "+ref)
    return raw.decode("cp950",errors="strict")

def load_village_npc_references(npc_dir):
    root=Path(npc_dir).resolve()
    create=_read(root,CREATE_REF,CREATE_SHA)
    rows=[]
    for block in re.findall(r"(?ms)^\{\n(.*?)^\}$",create):
        pairs=[line.split("=",1) for line in block.splitlines() if "=" in line]
        fields=dict(pairs)
        if len(fields)!=len(pairs):
            raise ValueError("duplicate NPC source fields")
        rows.append(fields)
    out=[]
    for x,y in CELLS:
        ref=f"genout/msg_1000_{x}_{y}"
        expected={"floorid":"1000","borncorner":f"{x},{y},{x},{y}",
                  "graphicname":"16207","enemy":"npcgen_man|file:"+ref,
                  "createnum":"1","time":"0"}
        matches=[row for row in rows if all(row.get(k)==v for k,v in expected.items())]
        if len(matches)!=1 or not matches[0].get("name"):
            raise ValueError("NPC source placement mismatch: "+ref)
        text=_read(root,ref,TEXT_SHA).rstrip("\r\n")
        if not text or "," in text or "\\n" in text or "\n" in text:
            raise ValueError("unsupported NPC dialogue structure")
        out.append(VillageNpcReference(MapPosition(1000,x,y),16207,
                                       matches[0]["name"],text,ref))
    return tuple(out)

def load_village_npc_occupancy(npc_dir, references, overability_profile):
    """Bind exact same-carrier template to the existing descendant rule.

    This is a bounded static supplement, not a native binary proof.
    No new collision algorithm or initial-baseline profile is created.
    """
    root=Path(npc_dir).resolve()
    template=_read(root,TEMPLATE_REF,TEMPLATE_SHA)
    matches=[]
    for block in re.findall(r"(?ms)^\{\n(.*?)^\}$",template):
        pairs=[line.split("=",1) for line in block.splitlines() if "=" in line]
        fields=dict(pairs)
        if fields.get("templatename")=="npcgen_man":
            if len(pairs)!=len(fields):
                raise ValueError("duplicate NPC template fields")
            matches.append(fields)
    if len(matches)!=1 or matches[0].get("functionset")!="TownPeople":
        raise ValueError("NPC template functionset mismatch")
    rule=overability_profile.rule_for_functionset("TownPeople")
    if (overability_profile.source_version!="recovered25" or
            rule.classification!="INHERITED_DEFAULT_OVERABLE" or
            rule.initial_overable is not True):
        raise ValueError("NPC inherited overability source rule mismatch")
    refs=tuple(references)
    if (len(refs)!=2 or
            {r.position for r in refs}!={MapPosition(1000,x,y) for x,y in CELLS} or
            any(r.graphic_id!=16207 or
                r.source_ref!=f"genout/msg_1000_{r.position.x}_{r.position.y}" for r in refs)):
        raise ValueError("NPC reference occupancy scope mismatch")
    return tuple(LiveRuntimeObject(
        object_id=r.object_id,kind=CHARACTER,position=r.position,overable=True,
        provenance="recovered25:genout/1000npc_m.create:TownPeople:"
                   "PINNED_STABLE_DESCENDANT_INHERITED_DEFAULT_OVERABLE")
        for r in refs)

# Same original TW1 ADRN map_number=16207 -> bitmapno=5927.
# This is a cross-version image reference, not proof of early NPC membership.
NPC_PREVIEW_BYTES=3810
NPC_PREVIEW_SHA="1ed1360f859b50c8ea9efd9a03269e5e2684ff59e9d8b232e60f1cc6b382889c"
NPC_PREVIEW_RGBA_SHA="aab73423e956a1f6cb1bb217e00657f2bc95d5ee6a5e6e062e4968fbcf3f24ef"
NPC_PREVIEW_GRAPHIC=16207
NPC_PREVIEW_OFFSET=(-23,-84)

def load_npc_preview(path):
    with Path(path).open("rb") as f:
        raw=f.read(NPC_PREVIEW_BYTES+1)
    if (len(raw),sha256(raw).hexdigest())!=(NPC_PREVIEW_BYTES,NPC_PREVIEW_SHA):
        raise ValueError("NPC preview archive identity")
    with Image.open(BytesIO(raw)) as im:
        if im.format!="PNG" or im.mode!="RGBA" or im.size!=(44,94):
            raise ValueError("NPC preview format or dimensions")
        image=im.copy()
    if sha256(image.tobytes()).hexdigest()!=NPC_PREVIEW_RGBA_SHA:
        raise ValueError("NPC preview pixel identity")
    return image
