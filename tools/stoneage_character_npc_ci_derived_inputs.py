"""Reopen accepted owner-derived input archives for existing NPC CI.

Never extract paths from an archive. The same exact report pins used by
owner installation remain mandatory. No originals or runtime saves.
"""
import argparse
from pathlib import Path
from tools.stoneage_map_world_portable_npc import report_input as legacy
from tools.stoneage_map_world_npc_full_visual_provision import report_input as full
from tools.stoneage_map_world_npc_reference_materials import report_input as reference

DESTINATIONS={
    "npc-spawn-report.json":"npc-spawn-accepted",
    "npc-graphics-report.json":"npc-graphics-accepted",
    "npc-activity-catalogue.json":"npc-activity-accepted",
    "npc-generation-graphics.json":"npc-generation-graphics-accepted",
    "npc-template-graphics.json":"npc-template-graphics-accepted",
    "npc-template-placement.json":"npc-template-seed-accepted",
    "npc-random-region-graphic.json":"npc-random-region-accepted",
    "npc-direction-independent-appearance.json":"npc-static-direction-accepted",
}

def unpack(source,target):
    source,target=Path(source),Path(target)
    a=legacy(source/"NPC-derived-inputs.zip")
    b=full(source/"NPC-full-visual-derived-inputs.zip")
    c=reference(source/"NPC-reference-derived-inputs.zip")
    if any(a[k]!=b[k] for k in set(a)&set(b)):
        raise ValueError("derived input mismatch")
    rows={**a,**b,**c}
    if set(rows)!=set(DESTINATIONS):raise ValueError("exact report inventory")
    for n,raw in rows.items():
        d=target/DESTINATIONS[n];d.mkdir(parents=True,exist_ok=True)
        p=d/n
        with p.open("xb") as stream:stream.write(raw)
    return len(rows)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True);p.add_argument("--target",type=Path,required=True)
    a=p.parse_args();print("Exact derived reports reopened:",unpack(a.source,a.target))
