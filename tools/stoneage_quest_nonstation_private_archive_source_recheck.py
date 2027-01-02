"""Verify the private mixed25 archive recheck against pinned public source metadata.

The private ZIP bytes were read in the research session. CI verifies the
published derived hashes and catalogue joins; it does not claim to reopen the
private archive or authenticate an official deployment.
"""
import hashlib
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_probe import digest

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-PRIVATE-ARCHIVE-SOURCE-RECHECK-20270102.json"
TARGETS = "STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json"
TARGETS_BLOB = "37a1d5fa947515336e22eae2d602496103cd465e"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"


def _read(name):
    return (REC / name).read_bytes()


def verify():
    report = json.loads(_read(REPORT))
    targets_raw = _read(TARGETS)
    catalogue_raw = _read(CATALOGUE)
    require(git_blob(targets_raw) == TARGETS_BLOB, "pending target report blob changed")
    require(git_blob(catalogue_raw) == CATALOGUE_BLOB, "quest source catalogue blob changed")
    targets = json.loads(targets_raw)
    catalogue = json.loads(catalogue_raw)

    require(report["schema"] == "stoneage.quest.nonstation.private-archive-source-recheck.r1",
            "private archive recheck schema changed")
    require(report["private_source"]["sha256"] == ZIP_SHA256
            and report["private_source"]["bytes"] == 995176
            and report["private_source"]["zip_member_count"] == 2205
            and report["private_source"]["zip_member_crc_verified"] == 2205,
            "private NPC ZIP custody pin changed")
    require(report["source_pins"]["pending_targets_git_blob"] == TARGETS_BLOB
            and report["source_pins"]["quest_catalogue_git_blob"] == CATALOGUE_BLOB,
            "source provenance pin changed")

    scripts = {row["path"]: row for row in catalogue["source_scripts"]}
    blocks = {}
    for row in catalogue["source_event_blocks"]:
        blocks.setdefault(row["script_path"], []).append(row)
    expected_targets = {row["index"]: row for row in targets["targets"]}
    require(len(expected_targets) == 23 and len(report["entries"]) == 23,
            "target denominator changed")
    require([row["index"] for row in report["entries"]] == list(expected_targets),
            "target index order changed")

    request_total = 0
    scripts_with_requests = 0
    for row in report["entries"]:
        target = expected_targets[row["index"]]
        require((row["event_number"], row["script"], row["ordinal"], row["group"],
                 row["section_sha256"]) ==
                (target["number"], target["script"], target["ordinal"], target["group"],
                 target["section_expected"]), "target identity changed")
        script = scripts.get(row["script"])
        require(script is not None
                and (row["source_file_bytes"], row["source_file_sha256"]) ==
                (script["original_size"], script["original_sha256"]),
                "original script file identity changed")
        local = blocks[row["script"]]
        block = next((item for item in local
                      if item["script_block_ordinal"] == row["ordinal"]), None)
        require(block is not None and block["raw_type"] == "ACCEPT"
                and block["event_number"] == row["event_number"]
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == row["section_sha256"]
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == row["condition_sha256"],
                "ACCEPT section or condition binding changed")
        require(row["condition"] == block["condition_expression"]
                and row["source_operations"] == block["source_operations"]
                and row["item_numeric_refs"] == block["item_numeric_refs"]
                and row["end_set_flags"] == block["end_set_flags"],
                "ACCEPT metadata projection changed")

        actual_requests = []
        for item in local:
            if item["raw_type"] == "REQUEST":
                actual_requests.append(dict(
                    ordinal=item["script_block_ordinal"],
                    event_number=item["event_number"],
                    condition=item["condition_expression"],
                    condition_sha256=item["condition_expression_decoded_cp950_UTF8_sha256"],
                    source_operations=item["source_operations"],
                    item_numeric_refs=item["item_numeric_refs"],
                    end_set_flags=item["end_set_flags"],
                ))
        require(row["same_script_request_sections"] == actual_requests,
                "same-script REQUEST section inventory changed")
        request_total += len(actual_requests)
        scripts_with_requests += int(bool(actual_requests))

    anomalies = []
    for path in sorted({row["script"] for row in report["entries"]}):
        for item in blocks[path]:
            if item["source_eventno_line"] is None or item["source_type_line"] is None:
                anomalies.append(dict(
                    script=path, ordinal=item["script_block_ordinal"],
                    event_number=item["event_number"], raw_type=item["raw_type"],
                    source_eventno_line=item["source_eventno_line"],
                    source_type_line=item["source_type_line"],
                    condition=item["condition_expression"],
                    section_sha256=item["source_section_decoded_cp950_normalized_UTF8_sha256"],
                ))
    require(report["source_format_anomalies"] == anomalies
            and len(anomalies) == 1
            and anomalies[0]["script"] == "giiru/event/garunaev6"
            and anomalies[0]["ordinal"] == 3
            and anomalies[0]["raw_type"] == "MESSAGE"
            and anomalies[0]["source_eventno_line"] is None,
            "malformed EventNo source anomaly changed")
    summary = report["summary"]
    require(summary == dict(
        target_count=23, unique_original_script_files=20,
        exact_source_file_sha_matches=23, exact_accept_section_sha_matches=23,
        same_script_request_sections=request_total,
        scripts_with_same_script_request=scripts_with_requests,
        malformed_or_missing_eventno_sections=1,
        direct_reply_witnesses=0, service_returns=0, task_completions=0,
    ), "private archive recheck summary changed")
    require(report["limits"]["same_script_request_is_not_proof_of_accept_dispatch"]
            and report["limits"]["same_script_item_reference_is_not_item_transfer"]
            and report["limits"]["controlled_replay_is_not_historical_player_reply"]
            and not report["limits"]["service_return_proven"]
            and not report["limits"]["player_save_read_or_write"]
            and not report["limits"]["gameplay_enabled"],
            "evidence limits changed")
    return report


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
