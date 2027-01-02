"""Verify the ten highest-priority REQUEST/ACCEPT source pairs from raw NPC bytes.

The raw condition literals are SHA-256 bound to the preserved mixed25 source
sections and cross-checked against the public source catalogue. This remains
static source evidence, not a dispatched request or returned service result.
"""
import hashlib
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-PRIORITY-REQUEST-ACCEPT-RAW-CONDITIONS-20270102.json"
MATRIX = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json"
MATRIX_BLOB = "2ec952cc1a3d34b31b485340a4499d086bb94508"
BINDINGS = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-NPC-SOURCE-BINDINGS-20270102.json"
BINDINGS_BLOB = "8b9056f2890d32eed887282e66cb6305b1983f9a"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"

EXPECTED_KEYS = [
    (8, "giiru/event/garunaev2", 3, "giiru/event/garunaev3", 4),
    (10, "giiru/event/garunaev5", 3, "giiru/event/garunaev6", 6),
    (14, "jaruga/event/20501ev1", 4, "jaruga/event/20501ev1", 1),
    (24, "jaruga/event/event07_1", 1, "jaruga/event/event07_2", 0),
    (41, "jaruga/event/ruri02", 1, "jaruga/event/ruri01", 0),
    (47, "sainasu/event/event02_1", 2, "sainasu/event/event02_1", 1),
    (47, "sainasu/event/event02_2", 2, "sainasu/event/event02_1", 1),
    (57, "sainasu/event/event13_1", 2, "sainasu/event/event13_1", 0),
    (59, "seimu/event/event01_1", 0, "seimu/event/event01_2", 1),
    (60, "seimu/event/event01_1", 1, "seimu/event/event01_2", 2),
]


def _read(name):
    return (REC / name).read_bytes()


def _block(blocks, path, ordinal):
    row = next((item for item in blocks if item["script_path"] == path
                and item["script_block_ordinal"] == ordinal), None)
    require(row is not None, "source block missing: " + path + "#" + str(ordinal))
    return row


def _binding_projection(row):
    return dict(
        request=row["request_npc_source_binding"],
        target=row["target_npc_source_binding"],
        same_create_identity=row["same_create_identity"],
        same_floor=row["same_floor"],
        same_spawn_coordinate=row["same_spawn_coordinate"],
    )


def verify():
    doc = json.loads(_read(REPORT))
    matrix_raw, binding_raw, catalogue_raw = _read(MATRIX), _read(BINDINGS), _read(CATALOGUE)
    require(git_blob(matrix_raw) == MATRIX_BLOB, "candidate matrix blob changed")
    require(git_blob(binding_raw) == BINDINGS_BLOB, "NPC binding crosswalk blob changed")
    require(git_blob(catalogue_raw) == CATALOGUE_BLOB, "source catalogue blob changed")
    matrix, binding, catalogue = map(json.loads, (matrix_raw, binding_raw, catalogue_raw))
    require(doc["schema"] == "stoneage.quest.nonstation.priority-request-accept-raw-condition-pairs.r1",
            "priority raw-condition report schema changed")
    require(doc["sources"]["private_npc_zip_sha256"] == ZIP_SHA256
            and doc["sources"]["quest_catalogue_git_blob"] == CATALOGUE_BLOB
            and doc["sources"]["candidate_matrix_git_blob"] == MATRIX_BLOB
            and doc["sources"]["npc_binding_crosswalk_git_blob"] == BINDINGS_BLOB,
            "priority raw-condition source pins changed")
    require(len(doc["entries"]) == len(EXPECTED_KEYS) == 10, "priority edge count changed")
    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    blocks = catalogue["source_event_blocks"]

    relation_counts = dict(
        request_grants_accept_predicate_or_debit_item=0,
        request_grants_accept_extra_debit_not_predicate=0,
        request_grants_accept_reward_item=0,
    )
    binding_count = 0
    for entry, expected in zip(doc["entries"], EXPECTED_KEYS, strict=True):
        target_index, request_path, request_ordinal, accept_path, accept_ordinal = expected
        require((entry["target_index"], entry["request"]["script"], entry["request"]["ordinal"],
                 entry["accept"]["script"], entry["accept"]["ordinal"]) == expected,
                "priority edge order or identity changed")
        request = _block(blocks, request_path, request_ordinal)
        accept = _block(blocks, accept_path, accept_ordinal)
        for side, block, path in (("request", request, request_path), ("accept", accept, accept_path)):
            item = entry[side]
            require(item["source_file_sha256"] == scripts[path]["original_sha256"]
                    and item["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    and item["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"]
                    and hashlib.sha256(item["condition"].encode("utf-8")).hexdigest()
                    == item["condition_sha256"],
                    side + " raw condition or source hash mismatch")
            require(item["source_lines"] == [block["source_eventno_line"], block["source_type_line"]],
                    side + " source line anchors changed")
            require(item["item_numeric_refs"] == block["item_numeric_refs"],
                    side + " numeric item references changed")

        matrix_edge = next(row for row in matrix["edges"]
                           if row["target_index"] == target_index
                           and row["request_script"] == request_path
                           and row["request_ordinal"] == request_ordinal)
        require(entry["same_event_number"] == matrix_edge["same_event_number"]
                and entry["item_reference_intersections"] == matrix_edge["item_reference_intersections"],
                "priority edge relation changed")
        expected_bindings = [
            _binding_projection(row) for row in binding["edges"]
            if row["target_index"] == target_index
            and row["request_script"] == request_path
            and row["request_ordinal"] == request_ordinal
        ]
        actual_bindings = entry["npc_source_binding_pairs"]
        require(actual_bindings == expected_bindings
                and all(row["request"]["status"] == row["target"]["status"] == "PARTIAL_BINDING"
                        for row in actual_bindings),
                "priority edge NPC source bindings changed")
        binding_count += len(actual_bindings)

        request_get = set(request.get("item_numeric_refs", {}).get("GetItem", []))
        accept_pred = set(accept.get("item_numeric_refs", {}).get("predicate_ITEM", []))
        accept_del = set(accept.get("item_numeric_refs", {}).get("DelItem", []))
        accept_get = set(accept.get("item_numeric_refs", {}).get("GetItem", []))
        if request_get & (accept_pred | accept_del):
            relation = "request_grants_accept_predicate_and_debit_item" if request_get & accept_pred and request_get & accept_del else "request_grants_accept_predicate_item" if request_get & accept_pred else "request_grants_accept_debit_item"
            # Both cases belong to the combined source-level predicate/debit category.
            relation_counts["request_grants_accept_predicate_or_debit_item"] += 1
        elif request_get & accept_del:
            relation = "request_grants_accept_extra_debit_not_predicate"
            relation_counts["request_grants_accept_extra_debit_not_predicate"] += 1
        elif request_get & accept_get:
            relation = "request_grants_accept_reward_item"
            relation_counts["request_grants_accept_reward_item"] += 1
        else:
            raise AssertionError("priority edge lost its numeric relation")
        require(entry["relation"] == relation, "priority relation label changed")

    expected_summary = dict(
        priority_edges=10, unique_target_indices=9, same_event_number_edges=10,
        request_grants_accept_predicate_or_debit_item=7,
        request_grants_accept_extra_debit_not_predicate=2,
        request_grants_accept_reward_item=1,
        all_request_accept_section_hashes_bound=True,
        all_npc_binding_pairs_resolved=True,
        direct_reply_witnesses=0, service_returns=0, task_completions=0,
        npc_binding_pair_count=binding_count,
    )
    require(doc["summary"] == expected_summary, "priority edge summary changed")
    require(doc["limits"]["raw_condition_pair_is_static_source_evidence"]
            and doc["limits"]["same_event_number_does_not_prove_dispatch"]
            and doc["limits"]["request_getitem_does_not_prove_item_was_granted"]
            and doc["limits"]["source_binding_does_not_prove_npc_spawn_or_walkability"]
            and doc["limits"]["controlled_replay_is_not_historical_player_reply"]
            and not doc["limits"]["service_return_proven"]
            and not doc["limits"]["task_completion_proven"]
            and not doc["limits"]["player_save_read_or_write"]
            and not doc["limits"]["gameplay_enabled"],
            "priority evidence limits changed")
    return doc


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
