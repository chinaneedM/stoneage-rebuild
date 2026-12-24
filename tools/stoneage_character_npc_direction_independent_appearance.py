"""Find direction-independent original static appearances for all eight held rows.

The original raw direction is preserved. All eight legal graphic queries
must resolve to one identical strict static ADRN image before allowing a
direction-independent appearance candidate. A sprite is never normalized.
"""
import argparse,json
from pathlib import Path
from hashlib import sha256
from tools.stoneage_character_npc_world_census import ROOT,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_direction_parser_replay import originals
from tools.stoneage_character_npc_graphic_qualification import decode_pairs

def invariant_static(graphic,materials,status):
    pairs=[(graphic,d) for d in range(8)]
    if any(status.get(k)!="STATIC_STRICT" for k in pairs):return None
    indices=set()
    for k in pairs:
        m=materials.get(k)
        require(m is not None and m["kind"]=="STATIC_ADRN" and m["source_direction"]==k[1],"strict static pair identity")
        indices.add(m["index"])
    if len(indices)!=1:return None
    return indices.pop()

def run(npc,adrn,real,palette,spr_index,spr):
    receipt=pinned(ROOT/"STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json","8b620364d9113dfcd098aee8bcf285a6d0adf518")
    require((receipt["run_id"],receipt["job_id"])==(51334278692,158589086743),"exact residual source")
    proof=receipt["result"];cases=originals(npc,proof)
    rows=proof["direction_rows"];require(len(cases)==len(rows)==8,"eight exact source rows")
    graphics=sorted({r["graphic"] for r in rows})
    require(graphics==[10062,10063,100401,100406],"exact four graphics")
    requested=[dict(graphic=g,direction=d) for g in graphics for d in range(8)]
    mats,status,images,groups,_=decode_pairs(requested,adrn,real,palette,spr_index,spr)
    require(set(status)=={(g,d) for g in graphics for d in range(8)},"32 original pair probes")
    invariant={g:invariant_static(g,mats,status) for g in graphics}
    wanted={i for i in invariant.values() if i is not None}
    require(wanted<=set(images),"exact strict invariant image metadata")
    result=[]
    for r,parsed in zip(rows,[8,8,6,6,4,46,0,8]):
        idx=invariant[r["graphic"]]
        result.append(dict(key=r["key"],floor=r["floor"],graphic=r["graphic"],raw_direction=r["direction"],
                           accepted_parser_value=parsed,static_index=idx,
                           status="DIRECTION_INDEPENDENT_STATIC" if idx is not None else "HELD_DIRECTION_DEPENDENT_OR_MISSING"))
    return dict(schema="stoneage.character-npc.direction-independent-appearance.r1",source_rows=8,
                probed_pairs=32,strict_invariant_rows=sum(r["static_index"] is not None for r in result),
                strict_invariant_out_of_range=sum(r["static_index"] is not None and not 0<=r["accepted_parser_value"]<8 for r in result),
                rows=result,pair_statuses=[dict(graphic=g,direction=d,status=status[g,d]) for g,d in sorted(status)],
                images={str(i):images[i] for i in sorted(wanted)},source_sprite_groups=groups,
                original_direction_normalized=False,native_final_direction_verified=False,
                native_character_creation_verified=False,new_runtime_admissions=0,quest_unlocked=False,
                combat_enabled=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","adrn","real","palette","spr-index","spr","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();r=run(a.npc,a.adrn,a.real,a.palette,a.spr_index,a.spr)
    raw=json.dumps(r,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in r.items() if k not in ("images","source_sprite_groups")},
                      "strict_image_records":len(r["images"]),"report_bytes":len(raw),"report_sha256":sha256(raw).hexdigest()},sort_keys=True))
