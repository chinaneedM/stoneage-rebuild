"""Bind unresolved non-station opening 12 to the audited QUEST12 mining-competition source."""
from pathlib import Path
from hashlib import sha256
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

QUEST12_PATH = "STONEAGE-QUEST12-MINING-COMPETITION-ORIGINAL-SOURCE-R1.json"
QUEST12_BLOB = "95631cbaeea40260bfc14f7c37039950b495e000"
TARGETS = {
    11: ("giiru/event/giruev2_1", 1, 27),
    12: ("giiru/event/giruev2_2", 3, 27),
}

def report():
    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    raw = (root / QUEST12_PATH).read_bytes()
    require(git_blob(raw) == QUEST12_BLOB, "QUEST12 report blob changed")
    q12 = json.loads(raw)
    cat = frozen_catalogue()
    require(len(cat["source_scripts"]) == 295
            and len(cat["source_event_blocks"]) == 1349,
            "frozen catalogue population changed")
    rows = []
    for index, (path, ordinal, number) in TARGETS.items():
        opening = next(row for row in coverage.report()["entries"] if row["index"] == index)
        source = next(row for row in q12["scripts"] if row["path"] == path)
        source_event = next(row for row in source["events"] if row["ordinal"] == ordinal)
        block = next(row for row in cat["source_event_blocks"]
                     if row["script_path"] == path and row["script_block_ordinal"] == ordinal)
        owners = [row for row in cat["source_creation_references"]
                  if row["original_script_path"] == path]
        require(opening["status"] == "opening_only" and opening["witness_count"] == 0
                and opening["script"] == path and opening["ordinal"] == ordinal
                and opening["number"] == number and opening["group"] == 1,
                "QUEST12 opening identity or unresolved status changed")
        require(source["sha256"] == block["source_file_sha"]
                and source_event["type"] == block["raw_type"] == "ACCEPT"
                and source_event["event_number"] == block["event_number"] == number
                and source_event["source_start_line"] == block["source_eventno_line"]
                and source_event["source_block_sha256"]
                and sha256(source_event["raw_condition"].encode()).hexdigest()
                    == block["condition_expression_decoded_cp950_UTF8_sha256"],
                "QUEST12 source section identity changed")
        require(owners and all(row["original_script_sha"] == source["sha256"] for row in owners),
                "QUEST12 CREATE ownership does not bind the source script")
        rows.append(dict(
            opening_index=index, request_number=number, script=path, ordinal=ordinal, group=1,
            source_file_sha256=source["sha256"], source_line=block["source_eventno_line"],
            event_type=block["raw_type"], event_number=block["event_number"],
            condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
            section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            source_operations=block["source_operations"],
            source_condition_literal=source_event["raw_condition"],
            source_actions=source_event["commands"],
            create_owners=[dict(path=r["create_source_path"], ordinal=r["create_brace_ordinal"],
                                floor=r["floorid"], graphic_alias=r["graphic_alias_numeric"],
                                origin_class=r["origin_class"]) for r in owners],
            direct_reply_witnesses=opening["witness_count"],
            reply_comparisons=opening["reply_gap_review"]["comparisons"],
            expectation_rows=opening["reply_gap_review"]["expectations"],
            other_selections=opening["reply_gap_review"]["other_selections"],
            status="source_branch_audited_reply_still_open",
        ))
    return dict(schema="stoneage.quest.nonstation.quest12-source-branch-join.r1",
                source_report_blob=QUEST12_BLOB, openings=len(rows),
                direct_reply_witnesses=0, task_completion_proven=False, rows=[row])


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
