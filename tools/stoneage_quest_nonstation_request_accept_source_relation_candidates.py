"""Verify source-level REQUEST/ACCEPT candidate edges for 23 pending openings.

The report is a bounded numeric crosswalk over the original source catalogue.
It is not evidence that a REQUEST was dispatched or that an ACCEPT was received.
"""
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json"
TARGETS = "STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json"
TARGETS_BLOB = "37a1d5fa947515336e22eae2d602496103cd465e"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"


def _read(name):
    return (REC / name).read_bytes()


def _set(block, key):
    return set(block.get("item_numeric_refs", {}).get(key, []))


def _intersection(left, right):
    return sorted(left & right)


def report():
    raw = _read(REPORT)
    targets_raw = _read(TARGETS)
    catalogue_raw = _read(CATALOGUE)
    require(git_blob(targets_raw) == TARGETS_BLOB, "pending target report blob changed")
    require(git_blob(catalogue_raw) == CATALOGUE_BLOB, "source catalogue blob changed")
    doc = json.loads(raw)
    targets = json.loads(targets_raw)["targets"]
    catalogue = json.loads(catalogue_raw)
    require(doc["schema"] == "stoneage.quest.nonstation.request-accept-source-relation-candidates.r1",
            "candidate relation schema changed")
    require(doc["sources"]["private_npc_zip_sha256"] == ZIP_SHA256
            and doc["sources"]["private_npc_zip_bytes"] == 995176
            and doc["sources"]["private_npc_zip_crc_verified"] == 2205,
            "private archive custody pin changed")
    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    by_path = {}
    for block in catalogue["source_event_blocks"]:
        by_path.setdefault(block["script_path"], []).append(block)

    expected_edges = []
    for target in targets:
        local = by_path[target["script"]]
        accept = next((block for block in local
                       if block["script_block_ordinal"] == target["ordinal"]), None)
        require(accept is not None and accept["raw_type"] == "ACCEPT"
                and accept["event_number"] == target["number"]
                and accept["source_section_decoded_cp950_normalized_UTF8_sha256"]
                == target["section_expected"], "target ACCEPT source identity changed")
        predicate, debit, reward = (_set(accept, key)
                                    for key in ("predicate_ITEM", "DelItem", "GetItem"))
        for request in catalogue["source_event_blocks"]:
            if request["raw_type"] != "REQUEST":
                continue
            request_get, request_del = _set(request, "GetItem"), _set(request, "DelItem")
            hits = dict(
                request_get_vs_accept_predicate=_intersection(request_get, predicate),
                request_get_vs_accept_delete=_intersection(request_get, debit),
                request_get_vs_accept_reward=_intersection(request_get, reward),
                request_delete_vs_accept_predicate=_intersection(request_del, predicate),
                request_delete_vs_accept_delete=_intersection(request_del, debit),
                request_delete_vs_accept_reward=_intersection(request_del, reward),
            )
            same_event = request["event_number"] == target["number"]
            if not same_event and not any(hits.values()):
                continue
            request_script = scripts[request["script_path"]]
            expected_edges.append(dict(
                target_index=target["index"],
                target_event_number=target["number"],
                target_script=target["script"],
                target_ordinal=target["ordinal"],
                target_source_file_sha256=scripts[target["script"]]["original_sha256"],
                target_section_sha256=accept["source_section_decoded_cp950_normalized_UTF8_sha256"],
                target_predicate_item_refs=sorted(predicate),
                target_del_item_refs=sorted(debit),
                target_get_item_refs=sorted(reward),
                request_script=request["script_path"],
                request_ordinal=request["script_block_ordinal"],
                request_event_number=request["event_number"],
                request_source_file_sha256=request_script["original_sha256"],
                request_section_sha256=request["source_section_decoded_cp950_normalized_UTF8_sha256"],
                request_item_numeric_refs=request["item_numeric_refs"],
                request_source_operations=request["source_operations"],
                request_end_set_flags=request["end_set_flags"],
                same_event_number=same_event,
                same_script=request["script_path"] == target["script"],
                item_reference_intersections=hits,
            ))
    require(doc["edges"] == expected_edges, "REQUEST/ACCEPT candidate edge matrix changed")
    edges = expected_edges
    summary = dict(
        candidate_edges=len(edges),
        unique_request_sections=len({(row["request_script"], row["request_ordinal"]) for row in edges}),
        target_openings_with_candidates=len({row["target_index"] for row in edges}),
        same_event_number_edges=sum(row["same_event_number"] for row in edges),
        same_script_edges=sum(row["same_script"] for row in edges),
        edges_with_item_intersections=sum(any(row["item_reference_intersections"].values()) for row in edges),
        source_catalogue_request_sections=sum(row["raw_type"] == "REQUEST"
                                              for row in catalogue["source_event_blocks"]),
        source_catalogue_script_files=len(catalogue["source_scripts"]),
        source_catalogue_event_blocks=len(catalogue["source_event_blocks"]),
    )
    require(doc["summary"] == summary, "candidate relation summary changed")
    require(doc["limits"]["edge_is_candidate_not_unique_task_chain"]
            and doc["limits"]["same_event_number_does_not_prove_same_dispatch"]
            and doc["limits"]["numeric_item_intersection_does_not_prove_item_transfer"]
            and doc["limits"]["source_file_relation_does_not_prove_historical_player_reply"]
            and not doc["limits"]["native_dispatch_proven"]
            and not doc["limits"]["service_return_proven"]
            and not doc["limits"]["task_completion_proven"]
            and not doc["limits"]["player_save_read_or_write"]
            and not doc["limits"]["gameplay_enabled"],
            "candidate evidence limits changed")
    return doc


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
