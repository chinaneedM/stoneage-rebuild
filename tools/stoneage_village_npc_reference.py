"""Bounded, owner-local recovered25 village NPC dialogue reference.

This is a read-only projection of exact private source files, not a spawn or
collision registry. No original names/dialogue or images are stored in Git.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import re
from tools.stoneage_singleplayer_domain import MapPosition

CREATE_REF="genout/1000npc_m.create"
CREATE_SHA="c9b000a836b0aae3d88358097039f1beea020d92ba84f6ccc338bb54bc478240"
TEXT_SHA="8b9370f1f866af9350ff2b32c009b7fa90c30d353d877713efb99b9db992cf68"
CELLS=((97,43),(97,46))

@dataclass(frozen=True)
class VillageNpcReference:
    position: MapPosition
    graphic_id: int
    name: str
    dialogue: str
    source_ref: str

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
