"""Prioritize independent observations for the 27 still-unresolved non-station openings.

One-field differences are input-design hints from separate trials, not witnesses.
Expectations and nonmatching selections remain separate and are never promoted.
"""
from collections import Counter
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_exchange_audit import require


def _compact(row):
    keys = ("source", "position", "differences", "slot_changes", "replies",
            "stop", "same_header", "trace")
    return {key: row[key] for key in keys if key in row}


def report():
    base = coverage.verify()
    pending = [row for row in base["entries"] if row["status"] == "opening_only"]
    require(len(pending) == 27 and all(row["witness_count"] == 0 for row in pending),
            "pending non-station denominator or witness boundary changed")
    rows = []
    for entry in pending:
        gap = entry["reply_gap_review"]
        require(gap is not None, "pending opening lost its reply-gap review")
        minimum = gap["min_ordinary_fields"]
        comparisons = gap["comparison_rows"]
        nearest = ([row for row in comparisons
                    if len(row.get("differences", {})) == minimum]
                   if minimum is not None else [])
        other = gap["other_selection_rows"]
        expectations = gap["expectation_rows"]
        if minimum == 1:
            priority = "one_top_level_input_field_difference"
        elif minimum is not None:
            priority = "multiple_top_level_input_field_differences"
        elif other:
            priority = "nonmatching_selections_only"
        elif comparisons:
            priority = "no_ordinary_comparison"
        else:
            priority = "no_comparison"
        rows.append(dict(
            index=entry["index"], number=entry["number"], script=entry["script"],
            ordinal=entry["ordinal"], group=entry["group"],
            section_sha256=entry["section"], priority=priority,
            min_ordinary_fields=minimum,
            comparison_count=len(comparisons),
            nearest_comparisons=[_compact(row) for row in nearest],
            expectation_count=len(expectations),
            expectations=[_compact(row) for row in expectations],
            other_selection_count=len(other),
            other_selections=[_compact(row) for row in other],
            direct_reply_witnesses=entry["witness_count"],
            status="opening_only",
        ))
    by_min = Counter(str(row["min_ordinary_fields"])
                     if row["min_ordinary_fields"] is not None else "none"
                     for row in rows)
    one_field = [row["index"] for row in rows if row["min_ordinary_fields"] == 1]
    other_only = [row["index"] for row in rows
                  if row["min_ordinary_fields"] is None and row["other_selection_count"]]
    expectation_inputs = [row["index"] for row in rows if row["expectation_count"]]
    require(by_min == {"1": 16, "2": 1, "3": 3, "4": 1, "5": 2, "none": 4}
            and one_field == [8, 10, 11, 12, 24, 32, 36, 38, 39, 40, 41, 47, 57, 58, 59, 60]
            and other_only == [31, 37, 53, 54]
            and expectation_inputs == [47],
            "reply-gap priority distribution changed")
    document = dict(
        schema="stoneage.quest.nonstation.reply-gap-priority.r1",
        source_coverage_sha256=base["sha256"],
        summary=dict(
            pending_openings=len(rows), min_ordinary_field_distribution=dict(sorted(by_min.items())),
            one_top_level_field_inputs=one_field,
            nonmatching_selection_only_inputs=other_only,
            expectation_inputs=expectation_inputs,
            total_expectations=sum(row["expectation_count"] for row in rows),
            direct_reply_witnesses=0,
        ),
        entries=rows,
        limits=dict(
            comparison_is_direct_witness=False,
            expectation_is_observation=False,
            nonmatching_selection_is_target_reply=False,
            one_top_level_field_difference_is_completion=False,
            cross_trial_state_match_is_continuous_session=False,
            native_runtime_execution_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
