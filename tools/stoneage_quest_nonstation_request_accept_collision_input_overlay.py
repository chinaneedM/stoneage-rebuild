"""Join controlled-input receipts and flag/item relationships to 15 collision openings.

Observations remain attached to their ACCEPT opening only. They are not assigned
to competing REQUEST candidates, and no metadata is promoted to execution proof.
"""
from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools import stoneage_quest_nonstation_request_accept_collision_matrix as candidates
from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as crosswalk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest


def _terms(groups):
    return {tuple(term) for group in (groups or []) for term in group}


def _flag_tests(terms):
    rows = [list(term) for term in terms if term and term[0] in ("ENDEV", "NOWEV")]
    return sorted(rows, key=lambda row: tuple(str(value) for value in row))


def _flag_ids(rows):
    return {row[2] for row in rows if len(row) > 2 and type(row[2]) is int}


def _compact(row):
    keys = ("source", "position", "differences", "slot_changes", "replies",
            "stop", "same_header", "trace")
    return {key: row[key] for key in keys if key in row}


def report():
    source = crosswalk.report()
    matrix = candidates.report()
    base = coverage.verify()
    pending = {row["index"]: row for row in base["entries"]
               if row["status"] == "opening_only"}
    cross_rows = {row["opening_index"]: row for row in source["entries"]}
    matrix_rows = matrix["entries"]
    candidate_by_opening = {}
    for row in matrix_rows:
        candidate_by_opening.setdefault(row["opening_index"], []).append(row)
    collision_indices = sorted(candidate_by_opening)
    require(len(collision_indices) == 15 and len(matrix_rows) == 26,
            "collision candidate denominator changed")
    rows = []
    comparison_total = expectation_total = other_total = 0
    flag_summary = dict(
        request_writes_accept_tests=0, accept_writes_request_tests=0,
        shared_written_flags=0, shared_tested_flags=0,
        request_getitem_vs_accept_predicate=0, request_getitem_vs_accept_debit=0,
    )
    for index in collision_indices:
        opening = pending[index]
        cross = cross_rows[index]
        require((opening["script"], opening["ordinal"], opening["section"]) ==
                (cross["script"], cross["ordinal"], cross["section_sha256"]),
                "controlled-input receipt does not bind to exact ACCEPT opening")
        gap = opening["reply_gap_review"]
        comparisons = gap["comparison_rows"]
        expectations = gap["expectation_rows"]
        other = gap["other_selection_rows"]
        candidate_rows = sorted(candidate_by_opening[index],
                                key=lambda row: (row["request_script"], row["request_ordinal"]))
        require(len(candidate_rows) == len(cross["numbered_request_group"]["request_candidates"]),
                "candidate row count differs from numbered REQUEST group")
        candidate_refs = []
        for row in candidate_rows:
            candidate = next(
                item for item in cross["numbered_request_group"]["request_candidates"]
                if item["path"] == row["request_script"] and item["ordinal"] == row["request_ordinal"]
            )
            request_terms = _terms(candidate["conditions"])
            accept_terms = _terms(cross["accept_condition_groups"])
            request_tests = _flag_tests(request_terms)
            accept_tests = _flag_tests(accept_terms)
            request_test_ids = _flag_ids(request_tests)
            accept_test_ids = _flag_ids(accept_tests)
            request_writes = set(candidate["end_flags"])
            accept_writes = set(cross["accept_end_flags"])
            request_refs = candidate["item_refs"]
            accept_refs = cross["accept_item_refs"]
            request_get = set(request_refs.get("GetItem", []))
            accept_predicate = set(accept_refs.get("predicate_ITEM", []))
            accept_debit = set(accept_refs.get("DelItem", []))
            relations = dict(
                request_writes_accept_tests=sorted(request_writes & accept_test_ids),
                accept_writes_request_tests=sorted(accept_writes & request_test_ids),
                shared_written_flags=sorted(request_writes & accept_writes),
                shared_tested_flags=sorted(request_test_ids & accept_test_ids),
                request_getitem_vs_accept_predicate=sorted(request_get & accept_predicate),
                request_getitem_vs_accept_debit=sorted(request_get & accept_debit),
            )
            for key, values in relations.items():
                flag_summary[key] += bool(values)
            candidate_refs.append(dict(
                request_script=row["request_script"],
                request_ordinal=row["request_ordinal"],
                same_script=row["same_script"],
                ordinal_delta=row["ordinal_delta"],
                request_condition_terms=[list(term) for term in sorted(request_terms)],
                exact_shared_condition_terms=row["exact_shared_condition_terms"],
                request_operations=candidate["operations"],
                accept_operations=cross["accept_operations"],
                request_flag_tests=request_tests,
                accept_flag_tests=accept_tests,
                request_flag_writers=sorted(request_writes),
                accept_flag_writers=sorted(accept_writes),
                flag_and_item_relations=relations,
                observation_assignment="not_assigned",
                pairing_status="candidate_only",
            ))
        compact_comparisons = [_compact(row) for row in comparisons]
        compact_expectations = [_compact(row) for row in expectations]
        compact_other = [_compact(row) for row in other]
        comparison_total += len(comparisons)
        expectation_total += len(expectations)
        other_total += len(other)
        rows.append(dict(
            opening_index=index, event_number=opening["number"],
            script=opening["script"], ordinal=opening["ordinal"],
            group=opening["group"], section_sha256=opening["section"],
            min_ordinary_fields=gap["min_ordinary_fields"],
            request_candidate_count=len(candidate_refs),
            request_candidates=candidate_refs,
            observed_comparison_count=len(comparisons),
            observed_comparisons=compact_comparisons,
            expectation_count=len(expectations),
            expectations=compact_expectations,
            other_selection_count=len(other),
            other_selections=compact_other,
            controlled_inputs_assigned_to_request_candidates=0,
            direct_reply_witnesses=0,
            service_return_observed=False,
            task_completion_proven=False,
        ))
    summary = dict(
        collision_openings=len(rows),
        request_accept_candidate_pairs=len(matrix_rows),
        observed_comparison_references=comparison_total,
        expectation_references=expectation_total,
        nonmatching_selection_references=other_total,
        openings_with_observed_comparisons=sum(bool(row["observed_comparison_count"]) for row in rows),
        openings_with_expectations=sum(bool(row["expectation_count"]) for row in rows),
        openings_with_nonmatching_selections=sum(bool(row["other_selection_count"]) for row in rows),
        candidate_pairs_with_flag_or_item_relations=flag_summary,
        controlled_inputs_assigned_to_request_candidates=0,
        direct_reply_witnesses=0,
        service_returns=0,
        task_completions=0,
    )
    require(summary["collision_openings"] == 15
            and summary["request_accept_candidate_pairs"] == 26
            and summary["controlled_inputs_assigned_to_request_candidates"] == 0,
            "collision input overlay boundary changed")
    document = dict(
        schema="stoneage.quest.nonstation.request-accept-collision-input-overlay.r1",
        source_crosswalk_sha256=source["sha256"],
        candidate_matrix_sha256=matrix["sha256"],
        coverage_sha256=base["sha256"],
        summary=summary,
        entries=rows,
        limits=dict(
            observed_input_comparison_is_request_pairing=False,
            expectation_is_observation=False,
            nonmatching_selection_is_target_reply=False,
            observation_is_assigned_to_candidate=False,
            same_script_or_ordinal_is_identity_proof=False,
            flag_or_item_overlap_is_pairing_proof=False,
            direct_reply_witnesses_added=False,
            service_return_observed=False,
            task_completion_proven=False,
            player_save_read_or_write=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    import json
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
