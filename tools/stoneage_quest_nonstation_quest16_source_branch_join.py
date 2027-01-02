"""Bind two unresolved non-station ACCEPT openings to the audited QUEST16 axe/wood source family.

The join confirms original section and CREATE ownership only. It does not
create a reply witness or assert that the branch ran in the original client.
"""
from pathlib import Path
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

QUEST16_PATH = "STONEAGE-QUEST16-AXE-WOOD-SOURCE-R1.json"
QUEST16_BLOB = "b72c208b02c07e9d8f98cd2fda0248a4b975cd8e"
TARGETS = {
    14: ("jaruga/event/20501ev1", 1, 19),
    15: ("jaruga/event/20501ev3", 2, 18),
}


def report():
    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    raw = (root / QUEST16_PATH).read_bytes()
    require(git_blob(raw) == QUEST16_BLOB, "QUEST16 report blob changed")
    q16 = json.loads(raw)
    cat = frozen_catalogue()
    require(len(cat["source_scripts"]) == 295
            and len(cat["source_event_blocks"]) == 1349,
            "frozen catalogue population changed")
    source_files = {row["path"]: row["sha256"] for row in q16["source_files"]}
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in cat["source_event_blocks"]}
    owners = {}
    for row in cat["source_creation_references"]:
        owners.setdefault(row["original_script_path"], []).append(row)
    pending = {row["index"]: row for row in coverage.report()["entries"]}
    rows = []
    for index, (path, ordinal, number) in TARGETS.items():
        opening = pending[index]
        require(opening["status"] == "opening_only" and opening["witness_count"] == 0
                and opening["script"] == path and opening["ordinal"] == ordinal
                and opening["number"] == number and opening["group"] == 1,
                "QUEST16 opening identity or unresolved status changed")
        block = blocks[path, ordinal]
        require(path in source_files and source_files[path] == block["source_file_sha"],
                "QUEST16 source file SHA does not match frozen catalogue")
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == number
                and block["source_End_found"] is True,
                "QUEST16 target is not a closed matching ACCEPT section")
        linked = owners.get(path, [])
        require(linked and all(row["original_script_sha"] == source_files[path]
                               for row in linked),
                "QUEST16 CREATE ownership is not bound to the same script SHA")
        rows.append(dict(
            opening_index=index, request_number=number, script=path,
            ordinal=ordinal, group=1, source_file_sha256=source_files[path],
            source_line=block["source_eventno_line"], event_type=block["raw_type"],
            event_number=block["event_number"],
            condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
            section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            source_operations=block["source_operations"],
            create_owners=[dict(path=r["create_source_path"], ordinal=r["create_brace_ordinal"],
                                 floor=r["floorid"], graphic_alias=r["graphic_alias_numeric"],
                                 origin_class=r["origin_class"]) for r in linked],
            direct_reply_witnesses=opening["witness_count"],
            reply_comparisons=opening["reply_gap_review"]["comparisons"],
            expectation_rows=opening["reply_gap_review"]["expectations"],
            other_selections=opening["reply_gap_review"]["other_selections"],
            status="source_branch_audited_reply_still_open",
        ))
    return dict(schema="stoneage.quest.nonstation.quest16-source-branch-join.r1",
                source_report_blob=QUEST16_BLOB, openings=len(rows),
                direct_reply_witnesses=0, task_completion_proven=False, rows=rows)


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
