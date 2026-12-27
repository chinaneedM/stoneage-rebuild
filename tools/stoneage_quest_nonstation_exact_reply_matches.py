"""Verify exact input-identity matches for the 23 pending non-station ACCEPT openings.

This joins the existing opening/outcome and reply-gap receipts. It does not
rescan private source bytes or promote comparisons/expectations into replies.
"""
from collections import Counter
import json

from tools import stoneage_quest_nonstation_source_branch_inventory as inventory
from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_reply_gaps as gaps
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest


FIELDS = ("slots", "now", "end", "level", "field17", "field30")


def _position_key(row):
    return (row["source"], tuple(row["position"]))


def _check_identity(target, row):
    keys = ("script", "ordinal", "group", "header", "before", "field30")
    for key in keys:
        require(target[key] == row[key], "target/gap input identity changed: " + key)


def _check_difference(row):
    differences = row.get("differences", {})
    require(set(differences) <= set(FIELDS), "unknown input-difference field")
    require(bool(differences), "exact input identity appeared in a comparison/expectation")
    return len(differences)


def report():
    targets_doc = inventory.verify()
    opening_doc = openings.report(status="opening_only")
    gap_doc = gaps.report()
    opening_by_index = {row["index"]: row for row in opening_doc["entries"]}
    gap_by_index = {row["index"]: row for row in gap_doc["entries"]}

    target_rows = []
    source_refs = []
    comparison_count = expectation_count = other_selection_count = 0
    direct_witness_count = exact_match_count = 0
    difference_fields = Counter()
    for target in targets_doc["targets"]:
        index = target["index"]
        opening = opening_by_index.get(index)
        gap = gap_by_index.get(index)
        require(opening is not None and gap is not None, "missing opening or reply-gap record")
        require(opening["status"] == "opening_only" and not opening["witnesses"],
                "pending target unexpectedly has a direct witness")
        _check_identity(target, gap)

        comparisons = gap["comparisons"]
        expectations = gap["expectations"]
        other = gap["other_selections"]
        comparison_differences = [_check_difference(row) for row in comparisons]
        expectation_differences = [_check_difference(row) for row in expectations]
        comparison_count += len(comparisons)
        expectation_count += len(expectations)
        other_selection_count += len(other)
        direct_witness_count += len(opening["witnesses"])
        exact_match_count += sum(not row.get("differences") for row in comparisons + expectations)
        for count in comparison_differences + expectation_differences:
            difference_fields[count] += 1

        refs = []
        for kind, rows in (("comparison", comparisons), ("expectation", expectations),
                           ("other_selection", other)):
            for row in rows:
                ref = dict(kind=kind, source=row["source"], position=row["position"],
                           trace=row.get("trace"), differences=row.get("differences", {}),
                           same_header=row.get("same_header"))
                refs.append(ref)
                source_refs.append(ref)
        target_rows.append(dict(
            index=index,
            number=target["number"],
            script=target["script"],
            ordinal=target["ordinal"],
            group=target["group"],
            exact_input_identity_match_count=0,
            direct_witness_count=0,
            comparison_count=len(comparisons),
            expectation_count=len(expectations),
            other_selection_count=len(other),
            comparison_difference_counts=comparison_differences,
            expectation_difference_counts=expectation_differences,
            source_reference_count=len(refs),
            source_references=refs,
        ))

    unique_refs = {}
    for ref in source_refs:
        unique_refs.setdefault(_position_key(ref), ref)
    document = dict(
        schema="stoneage.quest.nonstation.exact-reply-identity-matches.r1",
        sources=dict(
            target_file_blob=targets_doc["sources"]["pending_targets_blob"],
            source_inventory_sha256=targets_doc["sha256"],
            opening_outcomes_sha256=opening_doc["sha256"],
            reply_gaps_sha256=gap_doc["sha256"],
        ),
        summary=dict(
            target_count=len(target_rows),
            exact_input_identity_match_count=exact_match_count,
            direct_witness_count=direct_witness_count,
            opening_only_count=sum(row["direct_witness_count"] == 0 for row in target_rows),
            comparison_count=comparison_count,
            expectation_count=expectation_count,
            other_selection_count=other_selection_count,
            source_reference_occurrences=len(source_refs),
            unique_source_positions=len(unique_refs),
            repeated_source_position_occurrences=len(source_refs) - len(unique_refs),
            comparison_difference_field_counts=dict(sorted(difference_fields.items())),
        ),
        targets=target_rows,
        limits=dict(
            exact_identity_requires_script_block_group_header_and_all_six_state_fields=True,
            comparison_is_direct_witness=False,
            expectation_is_observation=False,
            other_selection_is_target_reply=False,
            service_stop_is_success=False,
            cross_trial_state_is_continuous_session=False,
            native_dispatch_or_service_return_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    require(len(target_rows) == 23 and exact_match_count == 0 and direct_witness_count == 0,
            "unexpected exact reply identity or direct witness")
    document["sha256"] = digest(document)
    return document


def verify(document=None):
    actual = report()
    if document is not None:
        require(json.dumps(actual, ensure_ascii=False, sort_keys=True) ==
                json.dumps(document, ensure_ascii=False, sort_keys=True),
                "exact reply identity report drift")
    require(actual["sha256"] == digest({key: value for key, value in actual.items() if key != "sha256"}),
            "exact reply identity digest mismatch")
    return actual


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
