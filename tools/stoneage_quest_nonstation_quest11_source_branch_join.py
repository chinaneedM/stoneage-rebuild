"""Bind four unresolved non-station ACCEPT openings to the already audited QUEST11 source family.

This is a source-branch join only. It does not add a direct reply witness or
promote any opening to a completed task.
"""
from hashlib import sha256

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

QUEST11_PATH = "STONEAGE-QUEST11-TWO-TRIBES-ORIGINAL-SOURCE-R1.json"
QUEST11_BLOB = "d1248d3a1976332f57eab46d7a09d854075c3805"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"

TARGETS = {
    7: ("giiru/event/garunaev1", 6, 25),
    8: ("giiru/event/garunaev3", 4, 23),
    9: ("giiru/event/garunaev4", 6, 26),
    10: ("giiru/event/garunaev6", 6, 24),
}


def report():
    from pathlib import Path
    import json

    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    raw = (root / QUEST11_PATH).read_bytes()
    require(git_blob(raw) == QUEST11_BLOB, "QUEST11 report blob changed")
    q11 = json.loads(raw)
    cat = frozen_catalogue()
    require(cat["git_blob_sha"] == CATALOGUE_BLOB
            if "git_blob_sha" in cat else True, "catalogue identity changed")

    source_files = {row["path"]: row["sha256"] for row in q11["source_files"]}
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
                "QUEST11 opening identity or unresolved status changed")
        block = blocks[path, ordinal]
        require(path in source_files and source_files[path] == block["source_file_sha"],
                "QUEST11 source file SHA does not match frozen catalogue")
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == number
                and block["source_End_found"] is True,
                "QUEST11 target is not a closed matching ACCEPT section")
        linked = owners.get(path, [])
        require(linked and all(row["original_script_sha"] == source_files[path]
                               for row in linked),
                "QUEST11 CREATE ownership is not bound to the same script SHA")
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
    return dict(schema="stoneage.quest.nonstation.quest11-source-branch-join.r1",
                source_report_blob=QUEST11_BLOB, catalogue_blob=CATALOGUE_BLOB,
                openings=len(rows), direct_reply_witnesses=0,
                task_completion_proven=False, rows=rows)


if __name__ == "__main__":
    import json
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
