"""Replay raw CP950 source blocks for the 45 station opening-only inputs.

The private NPC ZIP is supplied at runtime and never committed. Output contains
only hashes, numeric operands, source locations and structural metadata.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

from tools import stoneage_quest_request_station_outcomes as station_outcomes
from tools.stoneage_character_npc_exchange_reference import frozen_catalogue
from tools.stoneage_character_npc_world_census import read as read_npc
from tools.stoneage_map_world_inventory_audit import read as read_map
from tools.stoneage_quest32_module_audit import ROOT, REC
from tools.stoneage_quest_nonstation_raw_source_replay import (
    OP_KEYS, _private_binding, evaluate_condition, parse_event_blocks,
)
from tools.stoneage_quest_request_probe import digest

NPC_INDEX="STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
ITEM_INDEXES=(
    ("item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-01-R1.json",
     "d39ef58c88f1326d227b2844ca06ed5e23e2965a"),
    ("item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json",
     "b91bc8335db508998f4595144ce371979ea8c849"),
)


def targets():
    rows=[row for row in station_outcomes.report()["entries"] if row["status"]=="opening_only"]
    if len(rows)!=45:
        raise ValueError("station opening-only target count changed")
    return rows


def replay(npc_archive:Path):
    target_rows=targets()
    catalogue=frozen_catalogue()
    npc=read_npc(NPC_INDEX)
    manifest=read_map("MAP-SCENE-MODULE-01-ORIGINAL-SOURCE-MANIFEST-R1.json")
    scripts={row["path"]:row for row in catalogue["source_scripts"]}
    blocks={(row["script_path"],row["script_block_ordinal"]):row
            for row in catalogue["source_event_blocks"]}
    creation_refs=catalogue["source_creation_references"]
    item_rows={}
    item_pins={}
    for relative,expected in ITEM_INDEXES:
        raw=(ROOT/REC/relative).read_bytes()
        from tools.stoneage_quest32_module_audit import git_blob
        if git_blob(raw)!=expected:
            raise ValueError("item index pin drift: "+relative)
        item_pins[relative]=expected
        for row in json.loads(raw)["rows"]:
            item_rows[int(row[0])]=row

    results=[]
    with zipfile.ZipFile(npc_archive) as archive:
        bad_member=archive.testzip()
        names=set(archive.namelist())
        zip_uncompressed_bytes=sum(info.file_size for info in archive.infolist())
        for target in target_rows:
            path=target["script"]
            member="npc/"+path
            raw=archive.read(member) if member in names else None
            script_meta=scripts.get(path)
            script_ok=bool(raw and script_meta and
                           hashlib.sha256(raw).hexdigest()==script_meta["original_sha256"])
            raw_blocks=parse_event_blocks(raw) if raw else []
            raw_block=raw_blocks[target["ordinal"]] if target["ordinal"]<len(raw_blocks) else None
            source_block=blocks.get((path,target["ordinal"]))
            identity_ok=bool(raw_block and source_block and
                raw_block["event_number"]==source_block["event_number"] and
                raw_block["raw_type"]==source_block["raw_type"] and
                raw_block["condition_sha256"]==source_block["condition_expression_decoded_cp950_UTF8_sha256"])
            condition=(evaluate_condition(raw_block["condition"],target["before"],target["group"])
                       if raw_block else None)
            refs=[ref for ref in creation_refs if ref["original_script_path"]==path]
            bindings=[_private_binding(ref,archive,names,npc,manifest) for ref in refs]
            action_ids=raw_block["item_action_ids"] if raw_block else {}
            raw_counts=raw_block["action_counts"] if raw_block else {}
            catalogue_ops=({k:v for k,v in source_block["source_operations"].items() if k in OP_KEYS}
                           if source_block else {})
            action_comparison={k:dict(raw=raw_counts.get(k,0),catalogue=catalogue_ops.get(k,0),
                                      equal=raw_counts.get(k,0)==catalogue_ops.get(k,0))
                               for k in sorted(set(raw_counts)|set(catalogue_ops))}
            catalogue_refs=source_block["item_numeric_refs"] if source_block else {}
            item_comparison={k:dict(raw=action_ids.get(k,[]),catalogue=catalogue_refs.get(k,[]),
                                    equal=action_ids.get(k,[])==catalogue_refs.get(k,[]))
                             for k in ("GetItem","DelItem")}
            end_projection_match=bool(raw_block and source_block and
                raw_block["end_set_flags"]==source_block["end_set_flags"])
            condition_ids=(sorted({int(x) for x in re.findall(r"ITEM!?=(\d+)",raw_block["condition"])})
                           if raw_block else [])
            item_ids=sorted(set(condition_ids+action_ids.get("GetItem",[])+action_ids.get("DelItem",[])))
            cross=[]
            for item_id in item_ids:
                row=item_rows.get(item_id)
                cross.append(dict(item_id=item_id,present_in_any_index=row is not None,
                    itemset_row_sha256=row[1] if row else None,
                    itemset0710_row_sha256=row[2] if row else None,
                    present_in_both=bool(row and row[1] and row[2])))
            results.append(dict(
                index=target["index"],number=target["number"],script=path,ordinal=target["ordinal"],
                group=target["group"],state_before=target["before"],
                source_file_sha_ok=script_ok,raw_event_block_count=len(raw_blocks),
                raw_event_block_found=raw_block is not None,
                raw_event_number=raw_block["event_number"] if raw_block else None,
                raw_type=raw_block["raw_type"] if raw_block else None,
                catalogue_condition_sha_ok=identity_ok,
                raw_condition_sha256=raw_block["condition_sha256"] if raw_block else None,
                condition_evaluation=condition,
                raw_actions=raw_block["actions"] if raw_block else [],
                raw_action_counts=raw_counts,catalogue_source_operations=catalogue_ops,
                action_count_comparison=action_comparison,
                raw_end_set_flags=raw_block["end_set_flags"] if raw_block else [],
                catalogue_end_set_flags_projection=source_block["end_set_flags"] if source_block else None,
                end_set_flag_projection_matches=end_projection_match,
                raw_item_action_ids=action_ids,item_ref_comparison=item_comparison,
                condition_item_ids=condition_ids,npc_bindings=bindings,item_crosswalk=cross,
            ))
    summary=dict(
        target_count=len(results),unique_scripts=len({r["script"] for r in results}),
        npc_zip_sha256=hashlib.sha256(npc_archive.read_bytes()).hexdigest(),
        npc_zip_bytes=npc_archive.stat().st_size,npc_zip_testzip=bad_member,
        npc_zip_members=len(names),npc_zip_uncompressed_bytes=zip_uncompressed_bytes,
        script_sha_matches=sum(r["source_file_sha_ok"] for r in results),
        raw_event_blocks_found=sum(r["raw_event_block_found"] for r in results),
        raw_condition_sha_matches=sum(r["catalogue_condition_sha_ok"] for r in results),
        selected_group_condition_pass=sum(r["condition_evaluation"] and
            r["condition_evaluation"]["selected_group_result"]=="PASS" for r in results),
        selected_group_condition_fail=sum(r["condition_evaluation"] and
            r["condition_evaluation"]["selected_group_result"]=="FAIL" for r in results),
        selected_group_condition_unknown=sum(r["condition_evaluation"] and
            r["condition_evaluation"]["selected_group_result"] not in ("PASS","FAIL") for r in results),
        npc_binding_count=sum(len(r["npc_bindings"]) for r in results),
        npc_create_files_sha_ok=sum(b.get("create_file_sha_ok",False) for r in results for b in r["npc_bindings"]),
        npc_create_blocks_sha_ok=sum(b.get("create_block_sha_ok",False) for r in results for b in r["npc_bindings"]),
        npc_create_field_mismatches=sum(1 for r in results for b in r["npc_bindings"]
            for value in b.get("create_field_matches",{}).values() if not value),
        targets_with_action_count_mismatches=sum(not all(v["equal"] for v in r["action_count_comparison"].values())
            for r in results),
        targets_with_item_reference_mismatches=sum(not all(v["equal"] for v in r["item_ref_comparison"].values())
            for r in results),
        targets_with_end_set_flag_projection_mismatches=sum(not r["end_set_flag_projection_matches"] for r in results),
        item_ids=sorted({i["item_id"] for r in results for i in r["item_crosswalk"]}),
    )
    document=dict(schema="stoneage.quest.station.raw-source-replay.r1",
        sources=dict(original_community_carrier_sha256=npc["source_archive"]["original_rar_sha256"],
            original_community_carrier_bytes=npc["source_archive"]["original_rar_bytes"],
            item_index_blobs=item_pins),
        summary=summary,targets=results,
        limits=dict(community_archive_not_official_retail_authentication=True,
            condition_evaluation_supports_only_ITEM_NOWEV_ENDEV_LV_FIELD17=True,
            unsupported_predicates_remain_unknown=True,
            normalized_whole_section_hash_recomputed=False,
            native_dispatch_or_service_return_proven=False,
            npc_template_binding_is_not_historical_character_authentication=True,
            map_grid_is_not_terrain_or_collision_validation=True,
            itemset_presence_is_not_item_acquisition=True,
            player_save_read_or_write=False,gameplay_enabled=False))
    document["sha256"]=digest(document)
    return document


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-archive",type=Path,required=True,
        help="Private mixed25 NPC source ZIP; never copied into the repository.")
    args=parser.parse_args(argv)
    print(json.dumps(replay(args.npc_archive),ensure_ascii=False,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
