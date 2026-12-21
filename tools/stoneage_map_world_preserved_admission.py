"""Admit safe preserved ordinary corridors only in the existing 1067 expansion.

Do not enable the nine routes whose exit depends on the unqualified 117
interaction or the five routes into 817. Local connectivity is not evidence
of a legitimate external ingress. The default 826 profile is unchanged.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.stoneage_map_world_inventory_audit import require, unique
from tools.stoneage_map_world_missing_floor_audit import pinned
from tools.stoneage_map_world_mapwarp_frontier import preserved
from tools.stoneage_map_world_preserved_corridors import REPORT
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_singleplayer_world import HistoricalWorldTopology, LegacyWarpEdge

REPORT_BLOB="c37381be84c679114287b3420347f22a5db36e37"
CARRIER_RECEIPT=REPORT.parent/"STONEAGE-MAP-WORLD-PRESERVED-CORRIDOR-CARRIER-CI-20261221.json"
SAFE_TERMINALS={1000:2,5106:3,30016:37}
SAFE_SOURCES={148,9355,9356,9357,30022,30023,30024,30025,30026}
HELD_LINES={414,415,416,417,418,419,420,421,422,*range(2930,2935)}


def evidence():
    from collections import Counter
    prior=json.loads(pinned(REPORT,REPORT_BLOB))
    ci=json.loads(CARRIER_RECEIPT.read_bytes())
    require(ci["head"]=="8c9b4297e982936384d5b094f5696f2653c33837"
            and ci["run_id"]==50719216350 and ci["job_id"]==156507331382
            and ci["result"]["complete_report_equal"] is True
            and ci["result"]["prior_blob"]==REPORT_BLOB
            and ci["result"]["normalized_report_sha256"]=="4646e71bc2ab73a5b4a366df013b20a5e9cdcb7fff8794e582b7be648b999119",
            "accepted carrier replay identity")
    require(prior["tested"]==51 and prior["independent_replay"] is True
            and prior["synthetic_test_origins"] is True and prior["birth_route_verified"] is False,
            "local witness boundary")
    chosen=[r for r in prior["rows"] if r["terminal"] in SAFE_TERMINALS]
    require(len(chosen)==42 and Counter(r["terminal"] for r in chosen)==SAFE_TERMINALS
            and {r["origin"][0] for r in chosen}==SAFE_SOURCES,"safe corridor scope")
    ids={r["line"] for r in chosen}
    require(len(ids)==42 and not ids&HELD_LINES
            and {r["line"] for r in prior["rows"]}-ids==HELD_LINES-set(range(2930,2935))
            and all(set(r["further_lines"])<=ids and all(n in ids for n,_ in r["next_steps"])
                    and r["reentry"] in ("RECIPROCAL","NO_TRIGGER") for r in chosen),
            "unsafe or external continuation")
    return prior,chosen


def qualified(mapwarp):
    from tools.stoneage_map_world_r3_probe_stack import incident_rows
    prior,chosen=evidence()
    source=unique((r["line"],r) for r in incident_rows(preserved(mapwarp)))
    ids={r["line"] for r in chosen}
    require(set(source)==ids|HELD_LINES,"preserved line partition")
    rows=[]
    for proof in chosen:
        r=source[proof["line"]]
        require(tuple(proof["origin"])==r["origin"] and tuple(proof["landing"])==r["destination"],
                "original endpoints differ")
        rows.append(r)
    return rows


def admit(stack,mapwarp):
    rows=qualified(mapwarp)
    adapter=stack.world_adapter
    old=adapter.topology
    require(len(old.maps)==1067 and len(old.legacy_warps)==2729
            and all(not e.active or e.destination.floor_id not in SAFE_SOURCES
                    or e.source.floor_id in SAFE_SOURCES for e in old.legacy_warps),
            "existing expansion or external ingress changed")
    edges=[]
    for r in rows:
        a,b=MapPosition(*r["origin"]),MapPosition(*r["destination"])
        require(old.is_valid_position(a) and old.is_valid_position(b)
                and old.active_warp_at(a) is None,"existing source conflict")
        edges.append(LegacyWarpEdge(source=a,destination=b,time_token=None,active=True))
    new=HistoricalWorldTopology.from_provenance_maps(old.maps,legacy_warps=old.legacy_warps+tuple(edges))
    raw=dict(adapter.profile.raw)
    raw["world"]=dict(raw["world"],active_classic_warp_count=len(new.legacy_warps))
    candidate=replace(adapter,profile=replace(adapter.profile,raw=raw),
                      runtime=replace(adapter.runtime,topology=new))
    candidate._validate()
    require(new.maps==old.maps and len(new.legacy_warps)==2771
            and new.legacy_warps[:2729]==old.legacy_warps,"existing topology mutated")
    return replace(stack,profile=candidate.profile,world_adapter=candidate)


def verify(a):
    from tools.stoneage_map_world_region300_carrier_replay import CARRIER_SHA, hash_file
    from tools.stoneage_map_world_region300_birth_walk import configuration
    from tools.stoneage_map_world_preserved_corridors import crossings,onward,follow
    from tools.stoneage_map_world_start import make_facade
    require(a.bundle.stat().st_size==361255180 and hash_file(a.bundle)==CARRIER_SHA,"carrier identity")
    prior,proofs=evidence()
    with TemporaryDirectory(prefix="admitted-corridors-") as folder:
        args=argparse.Namespace(saves=Path(folder),client_dat_dir=a.client,npc_dir=a.npc,
                                server_map_root=a.server,setup=a.setup,mapset=a.mapset,
                                client_adrn=a.adrn,expansion_1067=True,expansion_carrier=a.bundle)
        control,_=configuration(args)
        first,second=make_facade(args),make_facade(args)
        graph=first.coordinator.topology
        require(len(graph.legacy_warps)==len(second.coordinator.topology.legacy_warps)==2807
                and first.coordinator.stack.collision_router is not second.coordinator.stack.collision_router,
                "actual expansion entry did not admit batch")
        rows=qualified(a.server/"mapwarp.txt")
        records,sessions,routes=crossings(control,first,second,rows)
        exits=onward(first,second,records,sessions,routes)
        require(list(records.values())==proofs,"admitted local witnesses differ")
        require(set(exits)==set(SAFE_TERMINALS),"unexpected exit")
        # Reopen each exit with the unchanged default 826 profile and repeat
        # the accepted onward path. No new save format or relocation in a user save.
        args.expansion_1067=False
        old,independent=make_facade(args),make_facade(args)
        continuations=[]
        for terminal,expected in sorted(exits.items()):
            slots=[f"exit-{i}" for i,r in records.items() if r["terminal"]==terminal]
            require(all(old.continue_game(slot)==independent.continue_game(slot)==expected for slot in slots),
                    "default save reopen differs")
            continuations.append(follow(old,independent,old.continue_game(slots[0]),
                                        {1000:1006,5106:300,30016:300}[terminal]))
        require(continuations==prior["onward"]["continuations"],"default onward continuation drift")
        return dict(schema="stoneage.map-world.preserved-safe-admission.r1",
                    expansion_edges=len(graph.legacy_warps),default_edges=len(old.coordinator.topology.legacy_warps),
                    admitted_edges=len(rows),held_lines=sorted(HELD_LINES),
                    local_replay_count=len(records),onward_replays=sum(map(len,routes.values())),
                    safe_terminal_counts=SAFE_TERMINALS,default_reopen_count=len(records),
                    source_floors=sorted(SAFE_SOURCES),birth_ingress_verified=False,
                    new_birth_reachable_floors=[],synthetic_test_origins=True,
                    private_r3_bytes_verified=False,raw_assets_published=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("bundle","client","npc","server","setup","mapset","adrn"):
        p.add_argument("--"+k,type=Path,required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True))
