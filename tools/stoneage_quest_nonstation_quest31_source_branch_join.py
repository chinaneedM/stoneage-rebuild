"""Bind three unresolved non-station ACCEPT openings to the audited QUEST31 four-village source family."""
from pathlib import Path
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

QUEST31_PATH = "STONEAGE-QUEST31-FOUR-VILLAGE-EVENT09-12-SOURCE-R1.json"
QUEST31_BLOB = "0a17857fc55fd5884963d1c00ffeb292ebc9f59b"
TARGETS = {
    51: ("sainasu/event/event09", 0, 9),
    53: ("sainasu/event/event10", 1, 10),
    54: ("sainasu/event/event11", 0, 11),
    52: ("sainasu/event/event10", 0, 10),
    55: ("sainasu/event/event11", 1, 11),
}


def report():
    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    raw = (root / QUEST31_PATH).read_bytes()
    require(git_blob(raw) == QUEST31_BLOB, "QUEST31 report blob changed")
    q31 = json.loads(raw)
    cat = frozen_catalogue()
    require(len(cat["source_scripts"]) == 295
            and len(cat["source_event_blocks"]) == 1349,
            "frozen catalogue population changed")
    source_files = {row["path"]: row["sha256"] for row in q31["source_scripts"]}
    source_events = {(row["path"], event["ordinal"]): event
                     for row in q31["source_scripts"] for event in row["events"]}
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
                "QUEST31 opening identity or unresolved status changed")
        block = blocks[path, ordinal]
        source_event = source_events[path, ordinal]
        require(source_files[path] == block["source_file_sha"]
                and block["raw_type"] == source_event["type"] == "ACCEPT"
                and block["event_number"] == source_event["event_no"] == number
                and block["source_End_found"] is True,
                "QUEST31 source section identity changed")
        linked = owners.get(path, [])
        require(linked and all(row["original_script_sha"] == source_files[path]
                               for row in linked),
                "QUEST31 CREATE ownership does not bind the source script")
        rows.append(dict(
            opening_index=index, request_number=number, script=path,
            ordinal=ordinal, group=1, source_file_sha256=source_files[path],
            source_line=block["source_eventno_line"], event_type=block["raw_type"],
            event_number=block["event_number"],
            condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
            section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
            source_operations=block["source_operations"],
            source_condition_literal=source_event["condition_literal"],
            source_actions=source_event["commands"],
            create_owners=[dict(path=r["create_source_path"], ordinal=r["create_brace_ordinal"],
                                 floor=r["floorid"], graphic_alias=r["graphic_alias_numeric"],
                                 origin_class=r["origin_class"]) for r in linked],
            direct_reply_witnesses=opening["witness_count"],
            reply_comparisons=opening["reply_gap_review"]["comparisons"],
            expectation_rows=opening["reply_gap_review"]["expectations"],
            other_selections=opening["reply_gap_review"]["other_selections"],
            status="source_branch_audited_reply_still_open",
        ))
    return dict(schema="stoneage.quest.nonstation.quest31-source-branch-join.r1",
                source_report_blob=QUEST31_BLOB, openings=len(rows),
                direct_reply_witnesses=0, task_completion_proven=False, rows=rows)


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
