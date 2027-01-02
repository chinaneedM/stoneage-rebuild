"""Verify the Seimu event01 32->33->34 ENDEV dependency chain.

This is a source-level prerequisite and item crosswalk. A separate controlled
GMSV probe supplies analogous helper-callback evidence for events 3 and 5 only;
it does not prove native helper storage or per-event runtime behavior here.
"""
import hashlib
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-SEIMU-EVENT01-THREE-STAGE-ENDEV-CHAIN-20270102.json"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
PRIORITY = "STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json"
PRIORITY_BLOB = "87c69ca409e2415e0cdb092c6b2bd915dce338c5"
CHAIN = "STONEAGE-QUEST-REQUEST-CHAIN-20261225.json"
CHAIN_BLOB = "85b1a1587a69e621225c0c1db0b558c245aea448"
ITEM_NAMES = "STONEAGE-INTEGRATION72-DREAM-SAGE-FOUR-ITEM-TW1-ORIGINAL-PIXEL-SOURCE-R1.json"
ITEM_NAMES_BLOB = "ea741a92546924fceda7ee56a7ef33a7a3cdc6b5"


def _read(name):
    return (REC / name).read_bytes()


def _block(blocks, path, ordinal):
    row = next((b for b in blocks if b["script_path"] == path
                and b["script_block_ordinal"] == ordinal), None)
    require(row is not None, "source block missing: " + path + "#" + str(ordinal))
    return row


def _verify_block(row, block, scripts, *, condition, event, kind, flags, refs):
    require(row["condition"] == condition
            and hashlib.sha256(condition.encode("utf-8")).hexdigest()
            == block["condition_expression_decoded_cp950_UTF8_sha256"]
            and row["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"],
            "condition literal/hash changed")
    require(row["event_number"] == event == block["event_number"]
            and row["type"] == kind == block["raw_type"]
            and row["source_file_sha256"] == scripts[row["script"]]["original_sha256"]
            and row["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
            and row["end_set_flags"] == flags == block["end_set_flags"]
            and row["item_numeric_refs"] == refs == block["item_numeric_refs"],
            "source block identity or operation changed")


def verify():
    doc = json.loads(_read(REPORT))
    catalogue_raw, priority_raw, chain_raw = _read(CATALOGUE), _read(PRIORITY), _read(CHAIN)
    require(git_blob(catalogue_raw) == CATALOGUE_BLOB, "source catalogue blob changed")
    require(git_blob(priority_raw) == PRIORITY_BLOB, "priority report blob changed")
    require(git_blob(chain_raw) == CHAIN_BLOB, "controlled request chain blob changed")
    cat, priority, chain = map(json.loads, (catalogue_raw, priority_raw, chain_raw))
    item_names_raw = _read(ITEM_NAMES)
    require(git_blob(item_names_raw) == ITEM_NAMES_BLOB, "item-name crosswalk blob changed")
    item_names = json.loads(item_names_raw)
    require(doc["schema"] == "stoneage.quest.seimu.event01.three-stage-endev-dependency-chain.r1",
            "Seimu dependency report schema changed")
    require(doc["sources"] == dict(
        source_catalogue_git_blob=CATALOGUE_BLOB,
        priority_raw_condition_report_git_blob=PRIORITY_BLOB,
        controlled_request_chain_git_blob=CHAIN_BLOB,
        controlled_request_chain_carrier_sha256="d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5",
        integration72_item_name_crosswalk_git_blob=ITEM_NAMES_BLOB,
    ), "Seimu source pins changed")

    blocks, scripts = cat["source_event_blocks"], {
        row["path"]: row for row in cat["source_scripts"]
    }
    request_rows, accept_rows = [], []
    for event, ordinal, condition, refs in (
        (34, 0, "ENDEV=4&ENDEV=33&ENDEV=32", {"GetItem": [2603], "predicate_ITEM": []}),
        (33, 1, "ENDEV=4&ENDEV=32", {"GetItem": [2603], "predicate_ITEM": []}),
        (32, 2, "ENDEV=4", {"GetItem": [2603], "predicate_ITEM": []}),
    ):
        block = _block(blocks, "seimu/event/event01_1", ordinal)
        row = next(x for x in doc["stages"] if x["event_number"] == event)["request"]
        _verify_block(row, block, scripts, condition=condition, event=event,
                      kind="REQUEST", flags=[], refs=refs)
        require(row["prerequisites_end_flags"] == [int(v.split("=")[1]) for v in condition.split("&")],
                "request prerequisite flag list changed")
        request_rows.append(row)

    for event, ordinal, condition, reward in (
        (34, 1, "ENDEV=4&ITEM=2603&ENDEV=33&ENDEV=32", 2604),
        (33, 2, "ENDEV=4&ITEM=2603&ENDEV=32", 2605),
        (32, 3, "ENDEV=4&ITEM=2603", 2606),
    ):
        block = _block(blocks, "seimu/event/event01_2", ordinal)
        row = next(x for x in doc["stages"] if x["event_number"] == event)["accept"]
        refs = {"DelItem": [2603], "GetItem": [reward], "predicate_ITEM": [2603]}
        _verify_block(row, block, scripts, condition=condition, event=event,
                      kind="ACCEPT", flags=[event], refs=refs)
        require(row["prerequisites_end_flags"] == [int(v.split("=")[1]) for v in condition.split("&")
                if v.startswith("ENDEV=")], "accept prerequisite flags changed")
        accept_rows.append(row)

    require([row["event_number"] for row in doc["stages"]] == [32, 33, 34],
            "stage order changed")
    require(doc["summary"] == dict(
        ordered_stages=[32, 33, 34], request_blocks=3, accept_blocks=3,
        each_request_gets_item2603=True, each_accept_deletes_item2603=True,
        accept_rewards={"32": 2606, "33": 2605, "34": 2604},
        accept_end_set_flags={"32": 32, "33": 33, "34": 34},
        stage33_requires_stage32=True, stage34_requires_stages32and33=True,
        endev4_has_two_competing_source_writers=True,
        priority_edges_59_60_explained_except_endev4_source=True,
        endev4_source_unresolved=True,
    ), "Seimu chain summary changed")

    # The only source candidates for the ENDEV=4 prerequisite retained here.
    expected_flag4 = [
        ("jaruga/event/event04_1", 0, "ITEM=2417*15", [4], {"DelItem": [2417], "GetItem": [2418], "predicate_ITEM": [2417]}),
        ("my/chengren/chengren.arg", 0, "LV>29", [4], {"predicate_ITEM": []}),
    ]
    require(len(doc["prerequisite_flag_4_candidate_writers"]) == 2,
            "ENDEV4 candidate writer count changed")
    for row, (path, ordinal, condition, flags, refs) in zip(
            doc["prerequisite_flag_4_candidate_writers"], expected_flag4, strict=True):
        block = _block(blocks, path, ordinal)
        _verify_block(row, block, scripts, condition=condition, event=4,
                      kind="ACCEPT", flags=flags, refs=refs)
        ref = next(r for r in cat["source_creation_references"]
                   if r["original_script_path"] == path)
        require(row["npc_create_bindings"] == [dict(
            create_source_path=ref["create_source_path"], create_ordinal=ref["create_brace_ordinal"],
            floor_id=ref["floorid"], graphic_alias=ref["graphic_alias_numeric"],
            source_create_file_sha256=ref["create_source_sha"])],
            "ENDEV4 NPC source binding changed")

    for row in doc["stages"]:
        path = row["request"]["script"]
        ref = next(r for r in cat["source_creation_references"]
                   if r["original_script_path"] == path)
        require(ref["floorid"] == 6000, "Seimu request NPC floor changed")
    accept_refs = [r for r in cat["source_creation_references"]
                   if r["original_script_path"] == "seimu/event/event01_2"]
    require(doc["npc_placements"]["request_npc"] == [dict(
        create_source_path="seimu/event/event01.create", create_ordinal=2, floor_id=6000,
        graphic_alias=16001,
        source_create_file_sha256=next(r for r in cat["source_creation_references"]
            if r["original_script_path"] == "seimu/event/event01_1")["create_source_sha"])],
        "request NPC placement changed")
    require([(r["floor_id"], r["graphic_alias"]) for r in doc["npc_placements"]["accept_npcs"]]
            == [(41, 16024), (42, 16024)] and len(accept_refs) == 2,
            "accept NPC duplicate floor placements changed")

    observation = chain["observation"]["main"]
    expected_calls = [
        (3, [["create"], ["insert"], ["take", 3]], [3], []),
        (3, [["remove"], ["clear", 3], ["finish", 3]], [], [3]),
        (5, [["create"], ["insert"], ["take", 5]], [5], [3]),
        (5, [["remove"], ["create"], ["insert"], ["clear", 5], ["finish", 5]], [], [3, 5]),
    ]
    require(len(observation) >= 4, "controlled call pattern sample changed")
    for row, (event, ops, now, end) in zip(observation[:4], expected_calls, strict=True):
        changes = row["changes"]
        flat = changes[0][1] if changes else []
        require([op for op in flat] == ops, "controlled helper callback sequence changed")
        require(row["post"][1] == now and row["post"][2] == end,
                "controlled model post-state changed")
    require(chain["limits"]["native_flag_storage"] is False
            and chain["limits"]["live_route"] is False
            and chain["limits"]["production_write"] is False,
            "controlled callback evidence boundary changed")
    pattern = doc["controlled_callback_pattern_from_other_pair"]
    require(pattern["report_git_blob"] == CHAIN_BLOB
            and pattern["applies_to_event32_33_34_as_direct_observation"] is False,
            "cross-sample callback pattern was promoted")

    require(doc["post_sequence_branches"]["seimu_event01_1_request_minus1"]["condition"]
            == "LV>34&ENDEV=4&ENDEV=33&ENDEV=32&ENDEV=34"
            and doc["post_sequence_branches"]["separate_high_gate_request"]["event_number"] == 173,
            "post-sequence branches changed")
    source_names = {row["item_id"]: row for row in item_names["original_source_item_and_cross_carrier_pixel_candidates"]
                    if row["item_id"] in (2603, 2604, 2605, 2606)}
    expected_names = {2603: "先見之光", 2604: "空想的衣服",
                      2605: "空想的帽子", 2606: "空想的豎琴"}
    require(set(source_names) == set(expected_names), "Dream Sage item name candidate set changed")
    report_names = {row["item_id"]: row for row in doc["item_name_candidates"]["items"]}
    require(set(report_names) == set(expected_names)
            and doc["item_name_candidates"]["scope"] ==
            "CROSS_CARRIER_SHORT_NAME_CANDIDATES_NOT_SAME_DEPLOYMENT_AUTHENTICATION",
            "cross-carrier item name scope changed")
    for item_id, name in expected_names.items():
        source = source_names[item_id]
        row = report_names[item_id]
        require(source["source_item_short_name"] == name
                and row["source_item_short_name"] == name
                and row["source_a_full_94_field_row_sha256"] == source["source_a_full_94_field_row_sha256"]
                and row["source_b_full_94_field_row_sha256"] == source["source_b_full_94_field_row_sha256"]
                and source["source_item_and_TW1_graphics_authenticated_same_official_deployment"] is False
                and row["source_item_and_TW1_graphics_authenticated_same_official_deployment"] is False,
                "cross-carrier item name row or version boundary changed")
    for stage in doc["stages"]:
        reward_id = stage["accept"]["accept_get_item_ids"][0]
        require(stage["request"]["request_item_name_candidate"] == expected_names[2603]
                and stage["accept"]["accept_reward_item_name_candidate"] == expected_names[reward_id],
                "stage item label candidate changed")

    require(doc["limits"]["endev4_writer_identity_unresolved"]
            and doc["limits"]["exact_runtime_order_not_proven"]
            and doc["limits"]["generic_request_accept_callback_pattern_is_cross_sample_only"]
            and doc["limits"]["helper_bodies_and_native_flag_storage_not_executed"]
            and not doc["limits"]["historical_player_reply_proven"]
            and not doc["limits"]["service_return_proven"]
            and not doc["limits"]["task_completion_proven"]
            and not doc["limits"]["player_save_read_or_write"]
            and not doc["limits"]["gameplay_enabled"],
            "Seimu chain evidence limits changed")
    return doc


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
