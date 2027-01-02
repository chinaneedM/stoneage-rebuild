"""Build a candidate matrix for the 15 numbered REQUEST/ACCEPT collisions.

The matrix compares source metadata only. Same-script, ordinal proximity, shared
condition terms, item references and flag references are candidate clues, never
proof of runtime pairing, reply, transfer or task completion.
"""
from collections import Counter

from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as crosswalk
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest


def _terms(groups):
    return {tuple(term) for group in (groups or []) for term in group}


def report():
    source = crosswalk.report()
    rows = []
    for opening in source["entries"]:
        group = opening["numbered_request_group"]
        if group["status"] != "multiple":
            continue
        accept_groups = opening["accept_condition_groups"]
        accept_terms = _terms(accept_groups)
        accept_getitem = set(opening["accept_item_refs"].get("GetItem", []))
        accept_predicate = set(opening["accept_item_refs"].get("predicate_ITEM", []))
        accept_delitem = set(opening["accept_item_refs"].get("DelItem", []))
        for candidate in group["request_candidates"]:
            request_groups = candidate["conditions"]
            request_terms = _terms(request_groups)
            condition_comparison_status = (
                "both_literal_extracted" if accept_groups is not None and request_groups is not None
                else "accept_literal_not_extracted" if accept_groups is None
                else "request_literal_not_extracted"
            )
            condition_group_comparisons = None
            flag_group_comparisons = None
            if condition_comparison_status == "both_literal_extracted":
                condition_group_comparisons = []
                flag_group_comparisons = []
                for request_group_index, request_group in enumerate(request_groups, 1):
                    request_group_terms = {tuple(term) for term in request_group}
                    request_flag_terms = {
                        tuple(term[:3]) for term in request_group
                        if term[0] in ("ENDEV", "NOWEV")
                    }
                    for accept_group_index, accept_group in enumerate(accept_groups, 1):
                        accept_group_terms = {tuple(term) for term in accept_group}
                        accept_flag_terms = {
                            tuple(term[:3]) for term in accept_group
                            if term[0] in ("ENDEV", "NOWEV")
                        }
                        shared = sorted(
                            request_group_terms & accept_group_terms,
                            key=lambda term: (term[0], term[1], term[2],
                                              -1 if term[3] is None else term[3],
                                              -1 if term[4] is None else term[4]),
                        )
                        condition_group_comparisons.append(dict(
                            request_group=request_group_index,
                            accept_group=accept_group_index,
                            request_distinct_terms=len(request_group_terms),
                            accept_distinct_terms=len(accept_group_terms),
                            shared_terms=[list(term) for term in shared],
                        ))
                        flag_group_comparisons.append(dict(
                            request_group=request_group_index,
                            accept_group=accept_group_index,
                            request_endev_reads=[list(term) for term in sorted(
                                term for term in request_flag_terms if term[0] == "ENDEV"
                            )],
                            request_nowev_reads=[list(term) for term in sorted(
                                term for term in request_flag_terms if term[0] == "NOWEV"
                            )],
                            accept_endev_reads=[list(term) for term in sorted(
                                term for term in accept_flag_terms if term[0] == "ENDEV"
                            )],
                            accept_nowev_reads=[list(term) for term in sorted(
                                term for term in accept_flag_terms if term[0] == "NOWEV"
                            )],
                            request_endflag_vs_accept_endev_numbers=sorted(
                                request_flags & {term[2] for term in accept_flag_terms if term[0] == "ENDEV"}
                            ),
                            request_endflag_vs_accept_nowev_numbers=sorted(
                                request_flags & {term[2] for term in accept_flag_terms if term[0] == "NOWEV"}
                            ),
                            accept_endflag_vs_request_endev_numbers=sorted(
                                accept_flags & {term[2] for term in request_flag_terms if term[0] == "ENDEV"}
                            ),
                            accept_endflag_vs_request_nowev_numbers=sorted(
                                accept_flags & {term[2] for term in request_flag_terms if term[0] == "NOWEV"}
                            ),
                        ))
            request_getitem = set(candidate["item_refs"].get("GetItem", []))
            request_delitem = set(candidate["item_refs"].get("DelItem", []))
            request_predicate = set(candidate["item_refs"].get("predicate_ITEM", []))
            request_flags = set(candidate["end_flags"])
            accept_flags = set(opening["accept_end_flags"])
            request_endev_tests = {term[2] for term in request_terms if term[0] == "ENDEV"}
            request_nowev_tests = {term[2] for term in request_terms if term[0] == "NOWEV"}
            accept_endev_tests = {term[2] for term in accept_terms if term[0] == "ENDEV"}
            accept_nowev_tests = {term[2] for term in accept_terms if term[0] == "NOWEV"}
            rows.append(dict(
                opening_index=opening["opening_index"],
                event_number=opening["number"],
                accept_script=opening["script"],
                accept_ordinal=opening["ordinal"],
                accept_group=opening["group"],
                accept_source_file_sha256=opening["source_file_sha256"],
                accept_section_sha256=opening["section_sha256"],
                accept_condition_sha256=opening["condition_sha256"],
                accept_condition_source_status=opening["accept_condition_source_status"],
                request_script=candidate["path"],
                request_ordinal=candidate["ordinal"],
                request_source_file_sha256=candidate["source_file_sha256"],
                request_section_sha256=candidate["section_sha256"],
                request_condition_sha256=candidate["condition_sha256"],
                request_condition_literal_extracted=candidate["conditions"] is not None,
                request_section_closed=candidate["closed"],
                same_script=candidate["path"] == opening["script"],
                ordinal_delta=opening["ordinal"] - candidate["ordinal"]
                    if candidate["path"] == opening["script"] else None,
                condition_comparison_status=condition_comparison_status,
                request_condition_group_count=len(request_groups) if request_groups is not None else None,
                accept_condition_group_count=len(accept_groups) if accept_groups is not None else None,
                condition_group_comparisons=condition_group_comparisons,
                flag_group_comparisons=flag_group_comparisons,
                distinct_request_condition_terms=len(request_terms) if request_groups is not None else None,
                distinct_accept_condition_terms=len(accept_terms) if accept_groups is not None else None,
                request_condition_term_occurrences=(
                    sum(len(branch) for branch in request_groups) if request_groups is not None else None
                ),
                accept_condition_term_occurrences=(
                    sum(len(branch) for branch in accept_groups) if accept_groups is not None else None
                ),
                exact_shared_condition_terms=(
                    [list(term) for term in sorted(
                        request_terms & accept_terms,
                        key=lambda term: (term[0], term[1], term[2],
                                          -1 if term[3] is None else term[3],
                                          -1 if term[4] is None else term[4]),
                    )]
                    if condition_comparison_status == "both_literal_extracted" else None
                ),
                request_getitem_ids=sorted(request_getitem),
                request_delitem_ids=sorted(request_delitem),
                request_predicate_item_ids=sorted(request_predicate),
                accept_getitem_ids=sorted(accept_getitem),
                accept_predicate_item_ids=sorted(accept_predicate),
                accept_delitem_ids=sorted(accept_delitem),
                request_getitem_vs_accept_predicate_overlap=sorted(request_getitem & accept_predicate),
                request_getitem_vs_accept_delitem_overlap=sorted(request_getitem & accept_delitem),
                request_delitem_vs_accept_predicate_overlap=sorted(request_delitem & accept_predicate),
                request_delitem_vs_accept_getitem_overlap=sorted(request_delitem & accept_getitem),
                request_predicate_vs_accept_getitem_overlap=sorted(request_predicate & accept_getitem),
                request_predicate_vs_accept_delitem_overlap=sorted(request_predicate & accept_delitem),
                request_flag_writers=sorted(request_flags),
                accept_flag_writers=sorted(accept_flags),
                request_endev_tests=(
                    sorted(request_endev_tests) if request_groups is not None else None
                ),
                request_nowev_tests=(
                    sorted(request_nowev_tests) if request_groups is not None else None
                ),
                accept_endev_tests=(
                    sorted(accept_endev_tests) if accept_groups is not None else None
                ),
                accept_nowev_tests=(
                    sorted(accept_nowev_tests) if accept_groups is not None else None
                ),
                request_endflag_endev_numeric_overlap=(
                    sorted(request_flags & accept_endev_tests) if accept_groups is not None else None
                ),
                request_endflag_nowev_numeric_overlap=(
                    sorted(request_flags & accept_nowev_tests) if accept_groups is not None else None
                ),
                accept_endflag_endev_numeric_overlap=(
                    sorted(accept_flags & request_endev_tests) if request_groups is not None else None
                ),
                accept_endflag_nowev_numeric_overlap=(
                    sorted(accept_flags & request_nowev_tests) if request_groups is not None else None
                ),
                shared_written_flags=sorted(request_flags & accept_flags),

                candidate_is_unique_identity=False,
                direct_reply_witness=False,
                service_return_observed=False,
                task_completion_proven=False,
            ))
    by_opening = Counter(row["opening_index"] for row in rows)
    candidate_counts = Counter(
        len(row["numbered_request_group"]["request_candidates"])
        for row in source["entries"]
        if row["numbered_request_group"]["status"] == "multiple"
    )
    require(len(by_opening) == 15 and len(rows) == 26
            and candidate_counts == {1: 7, 2: 5, 3: 3},
            "pending-opening/request-candidate matrix denominator changed")
    require(all(not row["candidate_is_unique_identity"] and
                not row["direct_reply_witness"] and
                not row["service_return_observed"] and
                not row["task_completion_proven"] for row in rows),
            "candidate matrix promoted metadata to execution")
    summary = dict(
        collision_openings=len(by_opening),
        pending_opening_request_candidate_comparisons=len(rows),
        request_candidates_per_opening=dict(sorted(Counter(
            str(len(row["numbered_request_group"]["request_candidates"]))
            for row in source["entries"]
            if row["numbered_request_group"]["status"] == "multiple"
        ).items())),
        same_script_pairs=sum(row["same_script"] for row in rows),
        pairs_with_exact_shared_condition_terms=sum(bool(row["exact_shared_condition_terms"]) for row in rows),
        pairs_with_unavailable_condition_text=sum(
            row["condition_comparison_status"] != "both_literal_extracted" for row in rows
        ),
        pairs_with_item_reference_overlap=sum(bool(
            row["request_getitem_vs_accept_predicate_overlap"] or
            row["request_getitem_vs_accept_delitem_overlap"] or
            row["request_delitem_vs_accept_predicate_overlap"] or
            row["request_delitem_vs_accept_getitem_overlap"] or
            row["request_predicate_vs_accept_getitem_overlap"] or
            row["request_predicate_vs_accept_delitem_overlap"]
        ) for row in rows),
        request_grants_overlapping_accept_predicates=sum(
            bool(row["request_getitem_vs_accept_predicate_overlap"]) for row in rows
        ),
        request_grants_overlapping_accept_debits=sum(
            bool(row["request_getitem_vs_accept_delitem_overlap"]) for row in rows
        ),
        request_debits_overlapping_accept_predicates=sum(
            bool(row["request_delitem_vs_accept_predicate_overlap"]) for row in rows
        ),
        request_predicates_overlapping_accept_grants=sum(
            bool(row["request_predicate_vs_accept_getitem_overlap"]) for row in rows
        ),
        flag_group_pair_comparisons=sum(
            len(row["flag_group_comparisons"]) for row in rows
            if row["flag_group_comparisons"] is not None
        ),
        flag_group_pairs_request_endflag_vs_accept_endev=sum(
            bool(pair["request_endflag_vs_accept_endev_numbers"])
            for row in rows if row["flag_group_comparisons"] is not None
            for pair in row["flag_group_comparisons"]
        ),
        flag_group_pairs_request_endflag_vs_accept_nowev=sum(
            bool(pair["request_endflag_vs_accept_nowev_numbers"])
            for row in rows if row["flag_group_comparisons"] is not None
            for pair in row["flag_group_comparisons"]
        ),
        flag_group_pairs_accept_endflag_vs_request_endev=sum(
            bool(pair["accept_endflag_vs_request_endev_numbers"])
            for row in rows if row["flag_group_comparisons"] is not None
            for pair in row["flag_group_comparisons"]
        ),
        flag_group_pairs_accept_endflag_vs_request_nowev=sum(
            bool(pair["accept_endflag_vs_request_nowev_numbers"])
            for row in rows if row["flag_group_comparisons"] is not None
            for pair in row["flag_group_comparisons"]
        ),
        pairs_with_shared_written_flags=sum(bool(row["shared_written_flags"]) for row in rows),
        request_endflag_endev_numeric_overlaps=sum(
            bool(row["request_endflag_endev_numeric_overlap"])
            for row in rows if row["request_endflag_endev_numeric_overlap"] is not None
        ),
        request_endflag_nowev_numeric_overlaps=sum(
            bool(row["request_endflag_nowev_numeric_overlap"])
            for row in rows if row["request_endflag_nowev_numeric_overlap"] is not None
        ),
        accept_endflag_endev_numeric_overlaps=sum(
            bool(row["accept_endflag_endev_numeric_overlap"])
            for row in rows if row["accept_endflag_endev_numeric_overlap"] is not None
        ),
        accept_endflag_nowev_numeric_overlaps=sum(
            bool(row["accept_endflag_nowev_numeric_overlap"])
            for row in rows if row["accept_endflag_nowev_numeric_overlap"] is not None
        ),
        accept_flag_read_fields_unavailable=sum(
            row["accept_endev_tests"] is None for row in rows
        ),
        request_flag_read_fields_unavailable=sum(
            row["request_endev_tests"] is None for row in rows
        ),
        direct_reply_witnesses=0,
        service_returns=0,
        task_completions=0,
    )
    document = dict(
        schema="stoneage.quest.nonstation.request-accept-collision-matrix.r1",
        source_crosswalk_sha256=source["sha256"],
        summary=summary,
        entries=rows,
        limits=dict(
            same_script_is_identity_proof=False,
            ordinal_proximity_is_identity_proof=False,
            shared_condition_is_execution_proof=False,
            item_reference_is_transfer=False,
            flag_reference_is_runtime_state=False,
            direct_reply_witnesses_added=False,
            service_return_observed=False,
            task_completion_proven=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    import json
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
