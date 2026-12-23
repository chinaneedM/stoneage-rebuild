"""Original source audit for the remaining placement/presentation frontier.
Preserve raw direction and all same-cell sources; never select a winner.
"""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_nonfixed_frontier import run as frontier
from tools.stoneage_character_npc_template_graphics import presentation
from tools.stoneage_character_npc_graphic_qualification import decode_pairs
from tools.stoneage_character_npc_visual_layer import exact,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA,GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA
from tools.stoneage_character_npc_template_native_screen import REPORT_BYTES,REPORT_SHA
from tools.stoneage_character_npc_template_placement_preflight import source_shape
from tools.stoneage_character_npc_text_reference import owner_path
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_character_npc_spawn_qualification import source_direction,strict_int

def digest(raw):return sha256(raw).hexdigest()

def fixed_cell(r):
    rect=r["birth_rect"]
    return (r["floor"],*rect[:2]) if rect is not None and rect[:2]==rect[2:] else None

def run(npc,spawn,graphics,generation,template,adrn,real,palette,spr_index,spr):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-NONFIXED-FRONTIER-CI-20261223.json","8e404c54d69cf7d0991a5c79df423858fad08c24")
    fr=frontier(spawn);raw=json.dumps(fr,sort_keys=True,separators=(",",":")).encode()
    require((len(raw),digest(raw))==(proof["result"]["report_bytes"],proof["result"]["report_sha256"]),"exact accepted nonfixed frontier")
    wanted=[r for r in fr["rows"] if r["lane"] in ("PLACEMENT_EVIDENCE","PRESENTATION_SOURCE_EVIDENCE")]
    require(len(wanted)==28 and Counter(r["lane"] for r in wanted)=={"PLACEMENT_EVIDENCE":21,"PRESENTATION_SOURCE_EVIDENCE":7},"exact residual scope")
    sr=exact(Path(spawn).read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    old=exact(Path(graphics).read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA)
    gen=exact(Path(generation).read_bytes(),GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA)
    temp=exact(Path(template).read_bytes(),REPORT_BYTES,REPORT_SHA)
    previous={};images={}
    for report,field in ((old,"rows"),(gen,"pairs"),(temp,"pairs")):
        for r in report[field]:
            k=(r["graphic"],r["direction"]);v=(r["status"],r["material"])
            if k in previous:require(previous[k]==v,"same prior pair material")
            previous[k]=v
        for k,v in report["images"].items():
            if k in images:require(images[k]==v,"same prior image record")
            images[k]=v
    exact_rows=[r for r in wanted if presentation(r)=="EXACT_PAIR"]
    materials,statuses,decoded,groups,_=decode_pairs(exact_rows,adrn,real,palette,spr_index,spr)
    for k in statuses.keys()&previous.keys():require((statuses[k],materials.get(k))==previous[k],"prior graphic pair unchanged")
    for k,v in decoded.items():
        if str(k) in images:require(images[str(k)]==v,"prior bitmap identity")
    cells=defaultdict(list)
    for row in sr["candidates"]+sr["held"]:
        cell=fixed_cell(row)
        if cell is not None:cells[cell].append([row["source_ref"],row["ordinal"]])
    ix=read(next(iter(PINS)));src=indexed(ix["create_rows"]);files={r[0]:r for r in ix["source_files"]}
    npc=Path(npc).resolve();out=[]
    for r in wanted:
        key=tuple(r["key"]);ref,ordinal=key;s=src[key]
        p=owner_path(npc,ref);raw=p.read_bytes();pin=files[ref]
        require((len(raw),digest(raw))==(pin[1],pin[2]) and digest(raw[s[2]:s[3]])==s[4]==r["block_sha256"],"exact original create")
        entries=list(iter_blocks(p))[ordinal];fields=dict(entries)
        require(source_direction(fields)==r["direction"] and strict_int(fields,b"graphicname")==r["graphic"],"raw direction and graphic identity")
        shape=source_shape(entries);cell=fixed_cell(r)
        other=[k for k in cells[cell] if k!=r["key"]] if cell is not None else []
        pair=(r["graphic"],r["direction"]);pstat=presentation(r)
        status=statuses[pair] if pstat=="EXACT_PAIR" else pstat
        out.append(dict(r,**shape,other_source_keys=other,graphic_status=status,
                        strict_original_material=pair in materials,
                        previously_screened_pair=pair in previous,runtime_admitted=False))
    return dict(schema="stoneage.character-npc.residual-placement-graphics.r1",source_rows=28,
                lane_counts=dict(Counter(r["lane"] for r in out)),role_counts=dict(Counter(r["source_role"] for r in out)),
                graphic_status_counts=dict(Counter(r["graphic_status"] for r in out)),
                strict_graphic_rows=sum(r["strict_original_material"] for r in out),
                exact_pairs=len(statuses),new_image_records=sum(str(k) not in images for k in decoded),
                overlap_rows=sum(bool(r["other_source_keys"]) for r in out),
                raw_direction_counts=dict(Counter(str(r["direction"]) for r in out)),
                rows=out,images=decoded,source_sprite_groups=groups,
                pairs=[dict(graphic=g,direction=d,status=s,material=materials.get((g,d))) for (g,d),s in sorted(statuses.items())],
                new_runtime_admissions=0,quest_unlocked=False,combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","spawn","graphics","generation","template","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.spawn,a.graphics,a.generation,a.template,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("rows","images","source_sprite_groups","pairs")},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
