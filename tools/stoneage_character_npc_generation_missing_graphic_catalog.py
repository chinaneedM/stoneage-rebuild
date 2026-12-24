"""Find cross-version metadata leads for eight source-held generation NPCs.
Numeric matches do not authorize substituting a different carrier's appearance.
"""
import json
from collections import Counter
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_character_npc_missing_graphic_catalog import LANES,TABLES,blob,sha,tsv,query

RECEIPTS={
    "GENERATION-SOURCE":("65ea22a70bad6d12b6f57e3d27950962f8ec6076",51294306735,158453096231),
    "GENERATION-REUSE":("c18392f8b546aafe109137b964a8807af3cfb503",51298733893,158468041172),
    "GENERATION-NEW-VISUAL":("e4d8d14162cb7f267d5a8520cb50fa66ef696bc4",51304429523,158487386762),
    "TRANSPORT-VISUAL":("b791f29670d6fa54edcd558f7c1c991fa5794464",51340871089,158611496189),
}
IDS={16496,16354}
KEYS={("sa60/newbie/"+kind+".create",i) for kind in ("newbie","tiger") for i in range(4)}
QUALIFIED={"QUALIFIED_TEMPORARY_ADDITION","REUSED_EXISTING_SEED"}

def select(source,prior,new,transport):
    keys={tuple(r["key"]):r for r in source}
    require(len(keys)==len(source)==148,"exact generation source denominator")
    admitted=set()
    attempted=set()
    for rows,expected in ((prior,54),(new,63),(transport,12)):
        current={tuple(r["key"]) for r in rows if r["status"] in QUALIFIED}
        require(len(current)==expected and not current&admitted and current<=keys.keys(),"exact disjoint generation admissions")
        admitted.update(current)
        attempted.update(tuple(r["key"]) for r in rows)
    require(len(admitted)==129,"exact current generation visual scope")
    missing=keys.keys()-attempted
    require(len(missing)==10,"exact unattempted generation rows")
    held=[keys[k] for k in sorted(missing) if keys[k]["time_status"]=="MISSING" and keys[k]["direction"] in range(8)]
    require({tuple(r["key"]) for r in held}==KEYS and len(held)==8 and
            Counter((r["graphic"],r["role"]) for r in held)=={(16496,"ExChangeMan"):4,(16354,"WarpMan"):4},
            "exact eight missing graphic rows")
    require(all(r["direction"]==6 and r["birth_rect"][:2]==r["birth_rect"][2:] for r in held),"exact fixed position/direction scope")
    return held

def run():
    reports={}
    for name,(pin,run_id,job_id) in RECEIPTS.items():
        r=pinned(ROOT/("STONEAGE-CHARACTER-NPC-"+name+"-CI-20261223.json"),pin)
        require((r["run_id"],r["job_id"])==(run_id,job_id),"exact accepted receipt identity")
        reports[name]=r["result"]
    held=select(reports["GENERATION-SOURCE"]["source_rows"],reports["GENERATION-REUSE"]["rows"],
                reports["GENERATION-NEW-VISUAL"]["rows"],reports["TRANSPORT-VISUAL"]["rows"])
    ix=indexed(read(next(iter(PINS)))["create_rows"])
    for r in held:
        s=ix[tuple(r["key"])]
        require((s[4],s[5],s[6],s[10])==(r["block_sha256"],r["floor"],r["graphic"],r["direction"]),"exact original indexed row")
    lanes={}
    for lane,pin in LANES.items():
        folder=ROOT/pin["folder"]
        require(blob((folder/pin["manifest"]).read_bytes())==pin["blob"],"manifest identity "+lane)
        for name,digest in zip(TABLES,pin["hashes"]):
            require(sha(folder/name)==digest,"metadata identity "+lane+"/"+name)
        rows,counts=query(*(tsv(folder/name) for name in TABLES),IDS)
        require(counts==pin["counts"],"complete source catalog "+lane)
        lanes[lane]=dict(table_counts=list(counts),rows=rows)
    return dict(schema="stoneage.character-npc.generation-missing-graphic-catalog.r1",source_rows=held,
                exact_source_rows=8,distinct_graphic_ids=2,lanes=lanes,
                same_carrier_graphics_recovered=0,new_runtime_admissions=0,native_identity_verified=False,
                original_pixels_published=False,quest_unlocked=False,combat_enabled=False)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
