"""Source graphic and residual structure partition for all 116 template holds.

Do not replace a missing name, infer a functionset, resolve duplicate loader
precedence, normalize raw direction, or admit a runtime entity.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_template_frontier import run as template_run
from tools.stoneage_character_npc_graphic_qualification import decode_pairs
from tools.stoneage_character_npc_visual_layer import exact,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA,GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA

def digest(raw):return sha256(raw).hexdigest()

def presentation(row):
    if type(row["graphic"]) is not int or row["graphic"]<=0:return "RAW_GRAPHIC_HELD"
    if type(row["direction"]) is not int or row["direction"] not in range(8):return "RAW_DIRECTION_HELD"
    return "EXACT_PAIR"

def residual(row):
    return sorted(set(row["issues"])-{"ROLE_UNRESOLVED","TEMPLATE_VARIANT_UNRESOLVED"})

def run(npc,spawn,graphics,generation,adrn,real,palette,spr_index,spr):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-TEMPLATE-FRONTIER-CI-20261223.json","caf1b8744c803b6f92081ddaee3753595f51fd94")
    require(proof["run_id"]==51294803266 and proof["job_id"]==158454748810,"accepted template frontier")
    report=template_run(npc,spawn)
    raw=json.dumps(report,sort_keys=True,separators=(",",":")).encode()
    require(len(raw)==proof["result"]["report_bytes"] and digest(raw)==proof["result"]["report_sha256"],"exact template report replay")
    require(len(report["rows"])==116 and report["classification_counts"]=={"DUPLICATE_IDENTICAL_PARSED_FIELDS":30,"EMPTY_ROLE_WITHOUT_DIRECT_CALLBACK":86},"template scope")
    sr=exact(Path(spawn).read_bytes(),SPAWN_BYTES,SPAWN_SHA)
    old=exact(Path(graphics).read_bytes(),GRAPHICS_BYTES,GRAPHICS_SHA)
    gen=exact(Path(generation).read_bytes(),GENERATION_GRAPHICS_BYTES,GENERATION_GRAPHICS_SHA)
    source={(r["source_ref"],r["ordinal"]):r for r in sr["held"]}
    prior={(r["graphic"],r["direction"]):r for r in old["rows"]}
    new_pairs={(r["graphic"],r["direction"]):r for r in gen["pairs"]}
    require(not prior.keys()&new_pairs.keys(),"previous pair scopes disjoint")
    previous={**prior,**new_pairs}
    old_images=old["images"]
    require(all(old_images[k]==v for k,v in gen["images"].items() if k in old_images),"old image identity")
    images={**old_images,**gen["images"]}
    wanted=[r for r in report["rows"] if presentation(r)=="EXACT_PAIR"]
    require(bool(wanted),"exact candidate graphic pairs")
    materials,statuses,decoded,groups,aliases=decode_pairs(wanted,adrn,real,palette,spr_index,spr)
    require(set(statuses)=={(r["graphic"],r["direction"]) for r in wanted},"complete exact pair coverage")
    for key in statuses.keys()&previous.keys():
        prev=previous[key]
        require(statuses[key]==prev["status"] and materials.get(key)==prev["material"],"previous graphic material must remain identical")
    for i,v in decoded.items():
        if str(i) in images:require(images[str(i)]==v,"previous image record remains identical")
    occupied=defaultdict(list)
    for r in sr["candidates"]:
        occupied[(r["floor"],*r["birth_rect"][:2])].append([r["source_ref"],r["ordinal"]])
    rows=[];by_class=defaultdict(Counter)
    for r in report["rows"]:
        s=source[tuple(r["key"])]
        require(s["block_sha256"]==r["block_sha256"] and (s["floor"],s["graphic"],s["direction"])==(r["floor"],r["graphic"],r["direction"]),"exact source placement")
        rect=s["birth_rect"];p=presentation(r);key=(r["graphic"],r["direction"])
        status=statuses[key] if p=="EXACT_PAIR" else p
        ready=key in materials if p=="EXACT_PAIR" else False
        extra=residual(r)
        fixed=rect is not None and rect[:2]==rect[2:]
        overlap=occupied[(r["floor"],*rect[:2])] if fixed else []
        by_class[r["classification"]][status]+=1
        rows.append(dict(r,birth_rect=rect,move_rect=s["move_rect_candidate"],population_cap=s["population_cap"],
                         respawn_time=s["respawn_time"],remaining_structural_issues=extra,
                         existing_fixed_source_keys=overlap,graphic_status=status,
                         previously_screened_pair=key in previous,strict_original_material=ready,
                         native_role_verified=False,runtime_admitted=False))
    return dict(schema="stoneage.character-npc.template-graphics.r1",source_rows=116,
                classification_counts=report["classification_counts"],
                graphic_status_counts=dict(Counter(r["graphic_status"] for r in rows)),
                class_graphic_counts={k:dict(v) for k,v in by_class.items()},
                residual_issue_counts=dict(Counter(i for r in rows for i in r["remaining_structural_issues"])),
                no_other_structural_issues=sum(not r["remaining_structural_issues"] for r in rows),
                strict_graphic_rows=sum(r["strict_original_material"] for r in rows),
                requested_pairs=len(statuses),previously_screened_pairs=len(statuses.keys()&previous.keys()),
                new_image_records=sum(str(i) not in images for i in decoded),
                rows=rows,images=decoded,source_sprite_groups=groups,
                pairs=[dict(graphic=g,direction=d,status=s,material=materials.get((g,d))) for (g,d),s in sorted(statuses.items())],
                native_template_lookup_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","spawn","graphics","generation","adrn","real","palette","spr-index","spr","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.spawn,a.graphics,a.generation,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("rows","images","source_sprite_groups","pairs")},
                      "report_bytes":len(raw),"report_sha256":digest(raw)},sort_keys=True))
