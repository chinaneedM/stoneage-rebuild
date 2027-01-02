"""Bind unresolved non-station opening 41 to the audited QUEST21 Liuli source."""
from pathlib import Path
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

QUEST21_PATH = "STONEAGE-QUEST21-LIULI-ORIGINAL-SOURCE-COMPARISON-R1.json"
QUEST21_BLOB = "c5c3fb2901f496a6f6bbf826d2ba74262cb87092"
TARGET = (41, "jaruga/event/ruri01", 0, 39)


def report():
    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    raw = (root / QUEST21_PATH).read_bytes()
    require(git_blob(raw) == QUEST21_BLOB, "QUEST21 report blob changed")
    q21 = json.loads(raw)
    cat = frozen_catalogue()
    require(len(cat["source_scripts"]) == 295
            and len(cat["source_event_blocks"]) == 1349,
            "frozen catalogue population changed")
    index, path, ordinal, number = TARGET
    opening = next(row for row in coverage.report()["entries"] if row["index"] == index)
    source = next(row for row in q21["source_scripts"] if row["path"] == path)
    source_event = next(row for row in source["events"] if row["ordinal"] == ordinal)
    block = next(row for row in cat["source_event_blocks"]
                 if row["script_path"] == path and row["script_block_ordinal"] == ordinal)
    owners = [row for row in cat["source_creation_references"]
              if row["original_script_path"] == path]
    require(opening["status"] == "opening_only" and opening["witness_count"] == 0
            and opening["script"] == path and opening["ordinal"] == ordinal
            and opening["number"] == number and opening["group"] == 1,
            "QUEST21 opening identity or unresolved status changed")
    require(source["sha256"] == block["source_file_sha"]
            and source_event["type"] == block["raw_type"] == "ACCEPT"
            and source_event["event_no"] == block["event_number"] == number
            and source_event["condition_sha256"] ==
                block["condition_expression_decoded_cp950_UTF8_sha256"]
            and source_event["section_sha256"] ==
                block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            "QUEST21 source section identity changed")
    require(owners and all(row["original_script_sha"] == source["sha256"] for row in owners),
            "QUEST21 CREATE ownership does not bind the source script")
    row = dict(
        opening_index=index, request_number=number, script=path, ordinal=ordinal, group=1,
        source_file_sha256=source["sha256"], source_line=block["source_eventno_line"],
        event_type=block["raw_type"], event_number=block["event_number"],
        condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
        section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
        source_operations=block["source_operations"],
        source_condition_literal=source_event["condition_literal"],
        source_actions=source_event["commands"],
        create_owners=[dict(path=r["create_source_path"], ordinal=r["create_brace_ordinal"],
                            floor=r["floorid"], graphic_alias=r["graphic_alias_numeric"],
                            origin_class=r["origin_class"]) for r in owners],
        direct_reply_witnesses=opening["witness_count"],
        reply_comparisons=opening["reply_gap_review"]["comparisons"],
        expectation_rows=opening["reply_gap_review"]["expectations"],
        other_selections=opening["reply_gap_review"]["other_selections"],
        status="source_branch_audited_reply_still_open",
    )
    return dict(schema="stoneage.quest.nonstation.quest21-source-branch-join.r1",
                source_report_blob=QUEST21_BLOB, openings=1,
                direct_reply_witnesses=0, task_completion_proven=False, rows=[row])


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
