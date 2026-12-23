"""Resolve the exact 47 fixed-source NPC gaps, not the whole source population.

All four inputs are already accepted derived reports from the same carrier.
Output contains identities, reasons and role/graphic metadata only. In
particular, absence from the baseline collision profile is not evidence
that an NPC is blocking or overable. Do not admit new runtime entities.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_visual_layer import exact,records,SPAWN_BYTES,SPAWN_SHA,GRAPHICS_BYTES,GRAPHICS_SHA
from tools.stoneage_character_npc_activity_catalogue import BINDING_BYTES,BINDING_SHA,FIXED_BYTES,FIXED_SHA
from tools.stoneage_character_npc_world_census import read,PINS,indexed,require
from tools.stoneage_versioned_npc_overability_profile import load_recovered25_npc_overability_profile

def unique(rows,key):
    out={key(r):r for r in rows}
    require(len(out)==len(rows),"duplicate gap identity")
    return out

def partition(spawn,visual,binding,fixed):
    structural=unique(spawn["candidates"],lambda r:(r["source_ref"],r["ordinal"]))
    gfx=unique(visual,lambda r:tuple(r["key"]))
    joined=unique(binding["rows"],lambda r:tuple(r[:2]))
    added=unique(fixed["added_rows"],lambda r:tuple(r[:2]))
    held=unique(fixed["held_rows"],lambda r:tuple(r[:2]))
    seeds={k for k,r in joined.items() if r[-1]=="exact_key_existing_unique"}
    wanted={k for k,r in joined.items() if r[-1]=="no_existing_key_known_role"}
    require(gfx.keys()==joined.keys() and gfx.keys()<=structural.keys(),"source/visual partition")
    require(not added.keys()&held.keys() and added.keys()|held.keys()==wanted
            and not seeds&added.keys(),"fixed admission partition")
    live=seeds|added.keys()
    gaps={}
    for k in structural.keys()-live:
        if k not in gfx:gaps[k]="GRAPHIC_NOT_QUALIFIED"
        elif k in held:gaps[k]=held[k][-1]
        elif joined[k][-1]=="exact_key_existing_with_other_occupants":gaps[k]="EXISTING_CELL_OVERLAP"
        elif joined[k][-1]=="no_existing_key_unresolved_role":gaps[k]="ROLE_NOT_CLOSED"
        else:raise ValueError("unexpected fixed gap: "+str(k))
    return structural,gfx,joined,live,gaps

def verify(spawn,graphics,binding,fixed):
    visual=records(spawn,graphics)
    structural,gfx,joined,live,gaps=partition(spawn,visual,binding,fixed)
    counts=Counter(gaps.values())
    require(len(structural)==1789 and len(gfx)==1784 and len(live)==1742
            and counts=={"GRAPHIC_NOT_QUALIFIED":5,"EXISTING_CELL_OVERLAP":4,"ROLE_NOT_CLOSED":32,
                "ACTIVE_WARP_CELL":2,"NO_QUALIFIED_NEIGHBOR_ENTRY":2,"RESERVED_EXISTING_REFERENCE_OR_BIRTH":2},
            "accepted fixed gap denominator")
    source=indexed(read(next(iter(PINS)))["create_rows"])
    profile=load_recovered25_npc_overability_profile()
    pairs=unique(graphics["rows"],lambda r:(r["graphic"],r["direction"]))
    out=[]
    for key,reason in sorted(gaps.items()):
        r=structural[key];src=source[key]
        require(r["block_sha256"]==src[4] and r["floor"]==src[5] and r["graphic"]==src[6],
                "gap original block correspondence")
        role=r["role"];rule=profile.rules.get(role)
        if reason=="ROLE_NOT_CLOSED":
            require(rule is None or not rule.initial_state_closed,"role gap unexpectedly closed")
        pair=pairs[r["graphic"],r["direction"]]
        if reason=="GRAPHIC_NOT_QUALIFIED":require(pair["material"] is None,"graphic gap mismatch")
        else:require(pair["material"] is not None,"qualified graphic absent")
        rect=r["birth_rect"]
        require(len(rect)==4 and rect[:2]==rect[2:],"not a fixed source")
        if key in joined:
            require(joined[key][2:5]==[r["floor"],rect[0],rect[1]] and joined[key][5]==role,
                    "gap source position")
        out.append(dict(key=list(key),block_sha256=src[4],floor=r["floor"],point=rect[:2],
                        role=role,graphic=r["graphic"],direction=r["direction"],reason=reason,
                        baseline_rule=rule.classification if rule else None,
                        baseline_initial_overable=rule.initial_overable if rule else None,
                        has_exact_graphic=pair["material"] is not None))
    return dict(schema="stoneage.character-npc.fixed-gap.r1",structural_candidates=len(structural),
                strict_visuals=len(gfx),live_fixed=len(live),gap_rows=len(out),reason_counts=dict(counts),
                role_not_closed_counts=dict(Counter(r["role"] for r in out if r["reason"]=="ROLE_NOT_CLOSED")),
                graphic_missing_ids=sorted({r["graphic"] for r in out if r["reason"]=="GRAPHIC_NOT_QUALIFIED"}),
                rows=out,new_runtime_admissions=0,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("spawn","graphics","binding","fixed"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    args=[exact(getattr(a,k).read_bytes(),n,h) for k,n,h in (
        ("spawn",SPAWN_BYTES,SPAWN_SHA),("graphics",GRAPHICS_BYTES,GRAPHICS_SHA),
        ("binding",BINDING_BYTES,BINDING_SHA),("fixed",FIXED_BYTES,FIXED_SHA))]
    print(json.dumps(verify(*args),sort_keys=True))
