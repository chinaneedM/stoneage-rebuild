"""Verify the exact-byte observer recheck and complete EndSetFlg census.

The private observer ZIP is not published. This verifier pins the derived
receipt to the frozen source catalogue and independent source-level crosswalks.
"""
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-SOURCE-OBSERVER-EXACT-BYTE-AND-FLAG-WRITE-CENSUS-20270102.json"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
PRIORITY = "STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json"
PRIORITY_BLOB = "87c69ca409e2415e0cdb092c6b2bd915dce338c5"


def _read(name):
    return (REC / name).read_bytes()


def verify():
    doc = json.loads(_read(REPORT))
    cat_raw = _read(CATALOGUE)
    priority_raw = _read(PRIORITY)
    require(git_blob(cat_raw) == CATALOGUE_BLOB, "source catalogue blob changed")
    require(git_blob(priority_raw) == PRIORITY_BLOB, "priority source report blob changed")
    cat, priority = json.loads(cat_raw), json.loads(priority_raw)
    require(doc["schema"] == "stoneage.quest.source.observer.exact-byte-reconstruction-and-flag-write-census.r1",
            "observer recheck schema changed")
    source = doc["source_artifacts"]
    require(source["private_observer_zip"] == dict(
        name="StoneAge-QUEST01-private-original-source-observer.zip",
        bytes=100574,
        sha256="920e431fd972c58b2f94aba2997ce9415f77d71baf14d6e07fd26914b9729818",
        zip_crc_test="PASS",
    ), "private observer ZIP custody pin changed")
    require(source["html_member"] == dict(
        name="StoneAge-QUEST01-private-original-295-script-observer.html",
        bytes=577177,
        sha256="b69d1275ca1596fe4c0e7aab7af61d222996afeb754b2f2246894a996847b15d",
    ), "observer HTML member pin changed")
    require(source["parent_archive"]["bytes"] == 361255180
            and source["parent_archive"]["sha256"] == "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5",
            "preserved parent archive pin changed")
    require(source["public_source_catalogue_git_blob"] == CATALOGUE_BLOB
            and source["public_source_index_sha256"] == "25b915ecdc5c73e05438b48983dcf7acdaad35997a03b03553a945254ce4ee65",
            "source index/catalogue provenance changed")

    blocks = cat["source_event_blocks"]
    scripts = cat["source_scripts"]
    type_counts = {}
    for kind in ("REQUEST", "ACCEPT", "MESSAGE", "CLEAN"):
        type_counts[kind] = sum(row["raw_type"] == kind for row in blocks)
    require(len(scripts) == 295 and len(blocks) == 1349, "catalogue source denominator changed")
    require(type_counts == {"REQUEST": 81, "ACCEPT": 494, "MESSAGE": 769, "CLEAN": 5},
            "source event type census changed")
    flagged = [row for row in blocks if row["source_operations"].get("EndSetFlg", 0)]
    flagged_by_type = {kind: sum(row["raw_type"] == kind for row in flagged)
                       for kind in ("REQUEST", "ACCEPT", "MESSAGE", "CLEAN")}
    require(flagged_by_type == {"REQUEST": 1, "ACCEPT": 75, "MESSAGE": 0, "CLEAN": 0},
            "EndSetFlg source operation census changed")
    require(doc["summary"] == dict(
        reconstructed_script_files=295,
        exact_script_file_size_and_sha256_matches=295,
        reconstructed_event_blocks=1349,
        exact_event_section_sha256_matches=1349,
        exact_condition_sha256_matches=1349,
        exact_type_matches=1349,
        exact_event_number_matches=1349,
        mismatches=0,
        block_type_counts=type_counts,
        end_set_flg_blocks=76,
        end_set_flg_blocks_by_type=flagged_by_type,
        accept_blocks_with_single_numeric_flag=72,
        accept_blocks_with_two_numeric_flags=3,
        request_blocks_with_end_set_flg=1,
        total_numeric_end_set_flg_values=79,
        priority_request_blocks=10,
        priority_requests_with_end_set_flg=0,
        priority_accept_blocks_with_end_set_flg=10,
        priority_accept_nowev_predicates=8,
        priority_accept_endev_predicates=2,
    ), "observer exact-byte or EndSetFlg summary changed")

    exceptions = [
        ("king/event69_11", 1, -1, [122, 123], "53af9c5eea9dc12fd63959c5c6fc87b34dab302d5c1752f653d0b9de1e7c4ef8",
         "5963937926ffea367d9858158fe97468193af5bceaf40148f4e34e74ba7ddd56"),
        ("sainasu/event/event10", 0, 10, [10, 12], "99456b8431026d4c83f3d121b5d454209b8fb3ad1e0d45a4f288ba9ffc838e64",
         "0717d66d01a3262012fa7428b9d929c44859a34782aeca325a138954766f94e8"),
        ("sainasu/event/event11", 0, 11, [11, 12], "bc1746ea9313faa2e6de2505ca028c4e08013f674710dbd196aba94d564eaa0c",
         "5b982d62a21715f7bc9b902d90e495e3f0fc9098083c38fed9c89d4ad8e816f8"),
    ]
    require(len(doc["flag_list_parser_exceptions"]) == 3, "flag-list parser exception count changed")
    for row, (path, ordinal, event_no, flags, file_sha, section_sha) in zip(
            doc["flag_list_parser_exceptions"], exceptions, strict=True):
        block = next(b for b in blocks if b["script_path"] == path
                     and b["script_block_ordinal"] == ordinal)
        require((row["script"], row["ordinal"], row["event_number"], row["end_set_flags"],
                 row["source_file_sha256"], row["section_sha256"]) ==
                (path, ordinal, event_no, flags, file_sha, section_sha),
                "comma-separated numeric EndSetFlg exception changed")
        require(block["raw_type"] == "ACCEPT"
                and block["source_file_sha"] == file_sha
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == section_sha
                and block["source_operations"].get("EndSetFlg") == 1
                and not block["end_set_flags"]
                and "EndSetFlg" in block["has_noninteger_operation_arguments"]
                and row["catalogue_misclassified_as_noninteger"],
                "catalogue parser limitation no longer matches source block")

    request = doc["sole_request_flag_write"]
    special = next(b for b in blocks if b["script_path"] == "extra/event/marju01"
                   and b["script_block_ordinal"] == 0)
    require((request["event_number"], request["raw_type"], request["condition"],
             request["end_set_flags"], request["item_numeric_refs"]) ==
            (38, "REQUEST", "NOWEV=37&LV>49&ITEM=2687&ITEM!=2697", [37],
             {"DelItem": [2687], "GetItem": [2697], "predicate_ITEM": [2687, 2697]}),
            "sole REQUEST EndSetFlg write changed")
    require(special["event_number"] == 38 and special["raw_type"] == "REQUEST"
            and special["source_file_sha"] == request["source_file_sha256"]
            and special["source_section_decoded_cp950_normalized_UTF8_sha256"] == request["section_sha256"]
            and special["end_set_flags"] == [37],
            "sole REQUEST source binding changed")

    marju = doc["marju_cross_npc_flag_chain"]
    require(len(marju) == 6, "Marju chain block count changed")
    for row in marju:
        block = next(b for b in blocks if b["script_path"] == row["script"]
                     and b["script_block_ordinal"] == row["ordinal"])
        ref = next(r for r in cat["source_creation_references"]
                   if r["original_script_path"] == row["script"])
        require(row["event_number"] == block["event_number"]
                and row["type"] == block["raw_type"]
                and row["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"]
                and row["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and row["source_file_sha256"] == block["source_file_sha"]
                and row["create_source_path"] == ref["create_source_path"]
                and row["create_ordinal"] == ref["create_brace_ordinal"]
                and row["floor_id"] == ref["floorid"],
                "Marju chain source/NPC binding changed")

    require(len(doc["priority_ten_flag_crosswalk"]) == 10, "priority crosswalk denominator changed")
    for row, edge in zip(doc["priority_ten_flag_crosswalk"], priority["entries"], strict=True):
        req = next(b for b in blocks if b["script_path"] == edge["request"]["script"]
                   and b["script_block_ordinal"] == edge["request"]["ordinal"])
        acc = next(b for b in blocks if b["script_path"] == edge["accept"]["script"]
                   and b["script_block_ordinal"] == edge["accept"]["ordinal"])
        require(row["request_end_set_flags"] == req["end_set_flags"] == []
                and row["accept_end_set_flags"] == acc["end_set_flags"] == [acc["event_number"]]
                and row["accept_event_number"] == acc["event_number"]
                and row["accept_condition"] == edge["accept"]["condition"],
                "priority REQUEST/ACCEPT flag crosswalk changed")
    require(sum(row["accept_condition_has_nowev"] for row in doc["priority_ten_flag_crosswalk"]) == 8
            and sum(row["accept_condition_has_endev"] for row in doc["priority_ten_flag_crosswalk"]) == 2,
            "priority ACCEPT predicate families changed")

    classes = doc["flag_write_semantic_classes"]
    class_rows = classes["event_number_minus_one"] + classes["positive_cross_only"] + classes["positive_mixed"]
    require(classes["summary"] == dict(
        total_blocks=76, total_numeric_operands=79,
        eventno_minus_one_blocks=14, eventno_minus_one_operands=15,
        positive_event_blocks=62, positive_event_operands=64,
        same_number_operands=58, cross_number_operands=21,
        positive_cross_only_blocks=4, positive_mixed_blocks=2,
    ), "EndSetFlg EventNo/operand classes changed")
    require(len(classes["event_number_minus_one"]) == 14
            and len(classes["positive_cross_only"]) == 4
            and len(classes["positive_mixed"]) == 2
            and all(row["role"] == "ACCEPT" for row in classes["event_number_minus_one"])
            and classes["fixed_descendant_comparison"]["mixed25_deployment_semantics_proven"] is False,
            "EndSetFlg special class evidence limits changed")
    for row in class_rows:
        block = next(b for b in blocks if b["script_path"] == row["script"]
                     and b["script_block_ordinal"] == row["ordinal"])
        require(row["event_number"] == block["event_number"]
                and row["role"] == block["raw_type"]
                and row["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and row["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"],
                "EndSetFlg special class source identity changed")

    writer = doc["flag_writer_observation_crosswalk"]
    require(writer["source_tool_git_blob"] == "a32e2d4238c7d01600c72170bb844eecc419401b"
            and writer["source_test_git_blob"] == "7f1660286cab0594e32b18886690135ddbf9e782",
            "flag-writer observation source pins changed")
    require(writer["summary"] == dict(
        writers=76, operands=79, distinct_flags=61, numbered_request_targets=52,
        without_declaration=[173], paired_return_positions=57,
        boundaries=dict(returned_delta=33, roster_controls=3, service_stop=12,
                        opening_only=4, conflicting_return=5, declined=6,
                        foreign_opening=5, auxiliary_return=2, auxiliary_unverified=6),
    ), "flag-writer observation summary changed")
    special_writer = writer["sole_request_writer"]
    require((special_writer["flag"], special_writer["script"], special_writer["ordinal"],
             special_writer["event_number"], special_writer["boundary"],
             special_writer["overlap_between_now_and_end_flags"]) ==
            (37, "extra/event/marju01", 0, 38, "conflicting_return", [37])
            and special_writer["historical_player_reply"] is False
            and special_writer["live_server_execution"] is False,
            "REQUEST flag37 overlap classification changed")
    for rel, expected in (
        ("tools/stoneage_quest_request_flag_writers.py", writer["source_tool_git_blob"]),
        ("tests/test_stoneage_quest_request_flag_writers.py", writer["source_test_git_blob"]),
    ):
        require(git_blob((ROOT / rel).read_bytes()) == expected, "flag-writer source blob changed")

    require(doc["fixed_descendant_semantics_comparison"]["source_document_git_blob"]
            == "01f52554813b8c702e31b5b53c97266c5ab2e0af"
            and doc["fixed_descendant_semantics_comparison"]["mutation_model_git_blob"]
            == "205924bd24db6e642cc74abb1f68dfcb62e5f6e9"
            and doc["fixed_descendant_semantics_comparison"]["runtime_semantics_verified_for_this_mixed25_archive"] is False,
            "fixed-descendant comparison scope changed")
    require(doc["limits"]["exact_file_reconstruction_is_not_official_deployment_authentication"]
            and doc["limits"]["original_parent_rar_reextracted_this_turn"] is False
            and doc["limits"]["gmsv_original_full_exe_reverified_this_turn"] is False
            and doc["limits"]["mixed25_native_request_dispatch_proven"] is False
            and doc["limits"]["mixed25_automatic_event_flag_lifecycle_proven"] is False
            and doc["limits"]["service_returns_proven"] is False
            and doc["limits"]["task_completions_proven"] is False
            and doc["limits"]["historical_player_reply_proven"] is False
            and doc["limits"]["player_save_read_or_write"] is False
            and doc["limits"]["gameplay_enabled"] is False,
            "runtime/official evidence boundary changed")
    return doc


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
