"""Bind pending REQUEST/ACCEPT source files to the existing audited source families.

This is a provenance join only. It does not prove that a REQUEST opened a
particular ACCEPT, nor that a reply, service, transfer or completion occurred.
"""
from collections import Counter
import json
from pathlib import Path

from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as crosswalk
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_probe import digest

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
REPORTS = {
    "quest11": ("STONEAGE-QUEST11-TWO-TRIBES-ORIGINAL-SOURCE-R1.json",
                "d1248d3a1976332f57eab46d7a09d854075c3805"),
    "quest12": ("STONEAGE-QUEST12-MINING-COMPETITION-ORIGINAL-SOURCE-R1.json",
                "95631cbaeea40260bfc14f7c37039950b495e000"),
    "quest16": ("STONEAGE-QUEST16-AXE-WOOD-SOURCE-R1.json",
                "b72c208b02c07e9d8f98cd2fda0248a4b975cd8e"),
    "quest13": ("STONEAGE-QUEST13-GOA-ULI-LETTERS-ORIGINAL-SOURCE-R1.json",
                "660a9fb36e0ee5bb83d57e191c797c689b77314b"),
    "quest15": ("STONEAGE-QUEST15-BANDIT-EVENT20-ORIGINAL-SOURCE-R1.json",
                "e18743c702ee979cc96f009bed4d4f62a27f5bbc"),
    "quest22": ("STONEAGE-QUEST22-HEKISEI-ORIGINAL-SOURCE-AND-THREE-SCENES-R1.json",
                "b68107f63acd624f6c07b8eb490ab64961a8afed"),
    "quest21": ("STONEAGE-QUEST21-LIULI-ORIGINAL-SOURCE-COMPARISON-R1.json",
                "c5c3fb2901f496a6f6bbf826d2ba74262cb87092"),
    "quest26": ("STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json",
                "c106547ab9228c9505d84f69d8198743a6c2c17c"),
    "quest31": ("STONEAGE-QUEST31-FOUR-VILLAGE-EVENT09-12-SOURCE-R1.json",
                "0a17857fc55fd5884963d1c00ffeb292ebc9f59b"),
    "event13": ("STONEAGE-INTEGRATION112-FOOTPRINT-NPC-EVENT13-SOURCE-R1.json",
                "a5c8096276bdd9b6c1a40a81f85684bc5458952d"),
    "genou": ("STONEAGE-INTEGRATION65-GENOU-THREE-SCRIPTS-25-ITEMS-18-TW1-CANDIDATES-R1.json",
              "6676bc788f897bfa42f6ad67220e700f4d106db5"),
    "dream": ("STONEAGE-QUEST09-DREAM-CAVE-ORIGINAL-CONTROLS-R1.json",
              "6e4606c26256f93875362326d2005cfa68a8d68e"),
}
FAMILY_BY_OPENING = {
    7: "quest11", 8: "quest11", 9: "quest11", 10: "quest11",
    11: "quest12", 12: "quest12",
    14: "quest16", 15: "quest16",
    24: "quest13",
    31: "quest15", 32: "quest15", 36: "quest15", 37: "quest15",
    38: "quest22", 39: "quest22", 40: "quest22",
    41: "quest21",
    47: "quest26",
    51: "quest31", 52: "quest31", 53: "quest31", 54: "quest31", 55: "quest31",
    57: "event13", 58: "genou", 59: "dream", 60: "dream",
}
PATH_KEYS = {
    "path", "script_path", "source_path", "original_script_path",
    "original_event13_script",
}


def _has_source_pin(value, path, file_sha):
    if isinstance(value, dict):
        paths = [v for key, v in value.items() if key in PATH_KEYS]
        hashes = [v for key, v in value.items()
                  if "sha256" in key.lower() or key in ("sha", "original_script_sha")]
        if path in paths and file_sha in hashes:
            return True
        return any(_has_source_pin(child, path, file_sha) for child in value.values())
    if isinstance(value, list):
        return any(_has_source_pin(child, path, file_sha) for child in value)
    return False


def report():
    source = crosswalk.report()
    require(len(source["entries"]) == 27
            and {row["opening_index"] for row in source["entries"]} == set(FAMILY_BY_OPENING),
            "source-family target population changed")
    docs = {}
    for family, (filename, expected_blob) in REPORTS.items():
        raw = (ROOT / filename).read_bytes()
        actual_blob = git_blob(raw)
        require(actual_blob == expected_blob, family + " source family report blob changed")
        docs[family] = json.loads(raw)

    rows = []
    for opening in source["entries"]:
        index = opening["opening_index"]
        family = FAMILY_BY_OPENING[index]
        filename, report_blob = REPORTS[family]
        doc = docs[family]
        accept_path = opening["script"]
        accept_sha = opening["source_file_sha256"]
        accept_pinned = _has_source_pin(doc, accept_path, accept_sha)
        require(accept_pinned, "family report does not pin exact ACCEPT source file: " + accept_path)
        candidates = []
        for candidate in opening["numbered_request_group"]["request_candidates"]:
            request_path = candidate["path"]
            request_sha = candidate["source_file_sha256"]
            pinned = _has_source_pin(doc, request_path, request_sha)
            candidates.append(dict(
                request_path=request_path,
                request_ordinal=candidate["ordinal"],
                request_source_file_sha256=request_sha,
                request_source_pinned_in_family_report=pinned,
                request_section_sha256=candidate["section_sha256"],
                request_condition_sha256=candidate["condition_sha256"],
            ))
        rows.append(dict(
            opening_index=index,
            event_number=opening["number"],
            family=family,
            family_report=filename,
            family_report_blob=report_blob,
            accept_path=accept_path,
            accept_ordinal=opening["ordinal"],
            accept_source_file_sha256=accept_sha,
            accept_source_pinned_in_family_report=accept_pinned,
            accept_section_sha256=opening["section_sha256"],
            numbered_request_group_status=opening["numbered_request_group"]["status"],
            request_candidate_count=len(candidates),
            request_candidates=candidates,
            request_candidates_all_pinned=all(row["request_source_pinned_in_family_report"]
                                               for row in candidates),
            direct_reply_witnesses=0,
            service_return_observed=False,
            task_completion_proven=False,
        ))
    summary = dict(
        pending_openings=len(rows),
        source_family_reports=len(docs),
        accept_source_file_pins=sum(row["accept_source_pinned_in_family_report"] for row in rows),
        request_candidate_source_file_pins=sum(
            candidate["request_source_pinned_in_family_report"]
            for row in rows for candidate in row["request_candidates"]
        ),
        request_candidate_source_files=sum(len(row["request_candidates"]) for row in rows),
        collision_request_candidate_source_files=sum(
            len(row["request_candidates"]) for row in rows
            if row["numbered_request_group_status"] == "multiple"
        ),
        collision_request_candidate_source_pins=sum(
            candidate["request_source_pinned_in_family_report"]
            for row in rows if row["numbered_request_group_status"] == "multiple"
            for candidate in row["request_candidates"]
        ),
        openings_with_all_request_candidates_pinned=sum(row["request_candidates_all_pinned"] for row in rows),
        openings_with_unpinned_request_candidates=sum(not row["request_candidates_all_pinned"] for row in rows),
        direct_reply_witnesses=0,
        service_returns=0,
        task_completions=0,
    )
    require(summary["pending_openings"] == 27
            and summary["accept_source_file_pins"] == 27
            and summary["request_candidate_source_files"] == 38
            and summary["collision_request_candidate_source_files"] == 26,
            "source-family file pin denominator changed")
    document = dict(
        schema="stoneage.quest.nonstation.request-candidate-family-pins.r1",
        source_crosswalk_sha256=source["sha256"],
        family_reports={key: dict(path=value[0], blob=value[1]) for key, value in REPORTS.items()},
        summary=summary,
        entries=rows,
        limits=dict(
            source_file_family_pin_is_section_execution=False,
            request_file_family_pin_is_request_accept_pairing=False,
            request_accept_pairing_is_reply=False,
            reply_is_service_return=False,
            service_return_is_task_completion=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
