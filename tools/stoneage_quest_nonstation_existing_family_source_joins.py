"""Join six pending ACCEPT openings to previously audited source-family receipts."""
from pathlib import Path
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_exchange_audit import frozen_catalogue, git_blob, require

REPORTS = {
    "hougyoku": ("STONEAGE-INTEGRATION64-HOUGYOKU-SIX-ITEMS-ORIGINAL-SOURCE-R1.json",
                 "e30d42ef610f76b427777318bdc41261e663f7a7"),
    "marju": ("STONEAGE-QUEST19-MARJU-POST-TREASUREBAG-SOURCE-R1.json",
              "ea0dc007016e4857550b76a1073cdbbd7975f00c"),
    "sink": ("STONEAGE-QUEST18-GIIRU-SINK-SOURCE-R1.json",
             "3924e900e265a957429aff2fbc7d51ac3dd5d937"),
    "herb": ("STONEAGE-QUEST28-HERB-MEDICINE-FOUR-SCENES-SOURCE-R1.json",
             "0cdd6b8f63c9620e47259d8f0b74649e1efb25b0"),
    "dream": ("STONEAGE-QUEST09-DREAM-CAVE-ORIGINAL-CONTROLS-R1.json",
              "6e4606c26256f93875362326d2005cfa68a8d68e"),
    "event13": ("STONEAGE-INTEGRATION112-FOOTPRINT-NPC-EVENT13-SOURCE-R1.json",
                "a5c8096276bdd9b6c1a40a81f85684bc5458952d"),
    "genou": ("STONEAGE-INTEGRATION65-GENOU-THREE-SCRIPTS-25-ITEMS-18-TW1-CANDIDATES-R1.json",
              "6676bc788f897bfa42f6ad67220e700f4d106db5"),
}
TARGETS = {
    0: ("extra/event/hougyoku", 0, 45, "hougyoku"),
    1: ("extra/event/marju", 1, 38, "marju"),
    13: ("giiru/event/sink/sink02", 0, 40, "sink"),
    16: ("jaruga/event/event01_1", 0, 1, "herb"),
    59: ("seimu/event/event01_2", 1, 34, "dream"),
    60: ("seimu/event/event01_2", 2, 33, "dream"),
    57: ("sainasu/event/event13_1", 0, 13, "event13"),
    58: ("sainasu/event/genou_1", 0, 42, "genou"),
}


def _contains_source_pin(value, path, sha):
    if isinstance(value, dict):
        path_values = [v for k, v in value.items() if k in
                       ("path", "original_event_script_path", "original_event13_script", "source_path", "script_path")]
        hash_values = [v for k, v in value.items() if "sha256" in k.lower() or k == "sha"]
        if path in path_values and sha in hash_values:
            return True
        return any(_contains_source_pin(v, path, sha) for v in value.values())
    if isinstance(value, list):
        return any(_contains_source_pin(v, path, sha) for v in value)
    return False


def report():
    root = Path(__file__).resolve().parents[1] / "research" / "recovered"
    reports = {}
    for key, (filename, blob) in REPORTS.items():
        raw = (root / filename).read_bytes()
        require(git_blob(raw) == blob, key + " source report blob changed")
        reports[key] = json.loads(raw)
    cat = frozen_catalogue()
    require(len(cat["source_scripts"]) == 295
            and len(cat["source_event_blocks"]) == 1349,
            "frozen catalogue population changed")
    blocks = {(row["script_path"], row["script_block_ordinal"]): row
              for row in cat["source_event_blocks"]}
    owners = {}
    for row in cat["source_creation_references"]:
        owners.setdefault(row["original_script_path"], []).append(row)
    pending = {row["index"]: row for row in coverage.report()["entries"]}
    rows = []
    for index, (path, ordinal, number, family) in TARGETS.items():
        opening = pending[index]
        block = blocks[path, ordinal]
        require(opening["status"] == "opening_only" and opening["witness_count"] == 0
                and opening["script"] == path and opening["ordinal"] == ordinal
                and opening["number"] == number and opening["group"] == 1,
                "pending opening identity or status changed")
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == number
                and block["source_End_found"] is True,
                "catalogue target is not the expected closed ACCEPT")
        script = next(row for row in cat["source_scripts"] if row["path"] == path)
        linked = owners.get(path, [])
        require(linked and all(row["original_script_sha"] == script["original_sha256"]
                               for row in linked),
                "CREATE owner does not bind the frozen original script")
        require(_contains_source_pin(reports[family], path, script["original_sha256"]),
                "family report does not pin the same original script SHA")
        rows.append(dict(
            opening_index=index, request_number=number, script=path, ordinal=ordinal, group=1,
            family=family, family_report=REPORTS[family][0], family_report_blob=REPORTS[family][1],
            source_file_sha256=script["original_sha256"],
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
    return dict(schema="stoneage.quest.nonstation.existing-family-source-joins.r1",
                openings=len(rows), direct_reply_witnesses=0,
                task_completion_proven=False, rows=rows)


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
