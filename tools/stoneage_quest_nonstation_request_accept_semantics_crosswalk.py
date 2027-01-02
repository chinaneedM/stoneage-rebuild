"""Crosswalk the 27 pending openings to their numbered REQUEST/ACCEPT source semantics.

This is a source metadata join, not a runtime trace, reply witness or completion claim.
"""
from collections import Counter
from hashlib import sha256
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools import stoneage_quest_request_accept_index as accept_index
from tools import stoneage_quest_request_index as request_index
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import digest


def report():
    base = coverage.verify()
    pending = [row for row in base["entries"] if row["status"] == "opening_only"]
    require(len(pending) == 27 and all(row["witness_count"] == 0 for row in pending),
            "pending opening denominator or witness boundary changed")
    accept_receipt, accept_rows = accept_index.collect()
    accepts = {(row["script"], row["ordinal"]): row for row in accept_rows}
    index = request_index.request_index()
    groups = {row["event_number"]: row for row in index["groups"]}
    pairs = {row["event_number"]: row for row in index["pairs"]}
    request_candidates = {}
    for row in index["requests"]:
        if row["event_number"] is not None and row["event_number"] >= 0:
            request_candidates.setdefault(row["event_number"], []).append(row)
    cat = frozen_catalogue()
    script_shas = {row["path"]: row["original_sha256"] for row in cat["source_scripts"]}
    source_blocks = {
        (row["script_path"], row["script_block_ordinal"]): row
        for row in cat["source_event_blocks"]
    }
    condition_details = request_index._conditions(source_blocks, script_shas)
    owners = {}
    for row in cat["source_creation_references"]:
        owners.setdefault(row["original_script_path"], []).append(row)

    rows = []
    for opening in pending:
        key = opening["script"], opening["ordinal"]
        source = accepts.get(key)
        require(source is not None and source["number"] == opening["number"]
                and source["section"] == opening["section"],
                "pending opening does not bind to exact ACCEPT index row")
        require(source["syntax"] in ("parsed", "time", "dr", "malformed"),
                "unknown ACCEPT syntax class")
        group = opening["group"]
        if source["group_sizes"]:
            require(type(group) is int and 1 <= group <= len(source["group_sizes"]),
                    "opening group outside ACCEPT condition branches")
        group_record = groups.get(opening["number"])
        pair = pairs.get(opening["number"])
        if group_record is not None:
            require(key in [tuple(value) for value in group_record["accept_keys"]],
                    "numbered request group does not own this ACCEPT section")
        if pair is not None:
            accept = pair["accept"]
            require((accept["path"], accept["ordinal"], accept["event_number"],
                     accept["section_sha256"]) ==
                    (key[0], key[1], opening["number"], opening["section"]),
                    "unique REQUEST/ACCEPT pair does not bind exact section")
            condition_groups = accept["conditions"]
            if condition_groups is not None:
                require(group <= len(condition_groups), "condition group absent from paired section")
                selected_conditions = condition_groups[group - 1]
            else:
                selected_conditions = None
            request = pair["request"]
            request_summary = dict(
                event_number=request["event_number"],
                path=request["path"], ordinal=request["ordinal"],
                section_sha256=request["section_sha256"],
                condition_sha256=request["condition_sha256"],
                conditions=request["conditions"], item_refs=request["item_refs"],
                end_flags=request["end_flags"], operations=request["operations"],
                closed=request["closed"],
            )
            pair_summary = dict(
                status="one_each", batch=pair["batch"],
                both_conditions=pair["both_conditions"],
                shared_items=pair["shared_items"], predicate_only=pair["predicate_only"],
                debit_only=pair["debit_only"],
                additional_accept_item_refs=pair["additional_accept_item_refs"],
                same_number_end_flag=pair["same_number_end_flag"],
                request=request_summary, selected_accept_condition=selected_conditions,
            )
        else:
            pair_summary = dict(
                status=group_record["status"] if group_record else "no_same_number_request_group",
                both_conditions=None, shared_items=[], predicate_only=[], debit_only=[],
                additional_accept_item_refs=[], same_number_end_flag=None,
                request=None, selected_accept_condition=None,
            )
        row_owners = owners.get(key[0], [])
        require(row_owners and all(row["original_script_sha"] == script_shas[key[0]]
                                   for row in row_owners),
                "NPC CREATE references do not bind the same source script")
        same_script_candidates = [
            dict(path=candidate["path"], ordinal=candidate["ordinal"],
                 ordinal_delta=key[1] - candidate["ordinal"])
            for candidate in request_candidates.get(opening["number"], [])
            if candidate["path"] == key[0]
        ]
        source_block = source_blocks[key]
        condition_record = condition_details.get(key)
        require(source_block["condition_expression_decoded_cp950_UTF8_sha256"] == source["condition"],
                "ACCEPT condition digest does not bind to the exact source section")
        if condition_record is not None and condition_record[0] is not None:
            require(sha256(condition_record[1].encode()).hexdigest() == source["condition"],
                    "extracted ACCEPT condition does not bind to the exact source section")
            accept_condition_groups = request_index._terms(condition_record[1])
            require(len(accept_condition_groups) == len(source["group_sizes"])
                    and all(len(group) == size for group, size in
                            zip(accept_condition_groups, source["group_sizes"], strict=True)),
                    "ACCEPT condition group shape mismatch")
            accept_condition_source_status = "extracted_and_hash_bound"
        else:
            # The ACCEPT index retains source syntax shape and condition digest,
            # but its prior literal-condition ledger does not cover every section.
            # Preserve that gap; never synthesize the missing expression.
            accept_condition_groups = None
            accept_condition_source_status = "literal_not_in_prior_condition_ledger"
        rows.append(dict(
            opening_index=opening["index"], number=opening["number"],
            script=key[0], ordinal=key[1], group=group,
            source_file_sha256=script_shas[key[0]],
            section_sha256=source["section"], condition_sha256=source["condition"],
            syntax=source["syntax"], group_sizes=source["group_sizes"],
            accept_condition_groups=accept_condition_groups,
            accept_condition_source_status=accept_condition_source_status,
            accept_item_refs=source_block["item_numeric_refs"],
            accept_end_flags=source_block["end_set_flags"],
            accept_operations=source_block["source_operations"],
            accept_classification=source["classification"],
            declared_debit=source["declared_debit"],
            numeric_debit=source["numeric_debit"],
            noninteger_operations=source["noninteger"],
            accept_create_references=source["owners"],
            npc_create_owners=[dict(path=r["create_source_path"],
                                    ordinal=r["create_brace_ordinal"],
                                    floor=r["floorid"],
                                    graphic_alias=r["graphic_alias_numeric"],
                                    origin_class=r["origin_class"]) for r in row_owners],
            numbered_request_group=dict(
                status=group_record["status"] if group_record else "absent",
                request_keys=group_record["request_keys"] if group_record else [],
                accept_keys=group_record["accept_keys"] if group_record else [],
                number_only_cartesian_candidate_count=(
                    len(group_record["request_keys"]) * len(group_record["accept_keys"])
                    if group_record else 0
                ),
                request_candidates=[
                    dict(
                        path=candidate["path"], ordinal=candidate["ordinal"],
                        source_file_sha256=candidate["script_sha256"],
                        section_sha256=candidate["section_sha256"],
                        condition_sha256=candidate["condition_sha256"],
                        conditions=candidate["conditions"], item_refs=candidate["item_refs"],
                        end_flags=candidate["end_flags"], operations=candidate["operations"],
                        closed=candidate["closed"],
                    )
                    for candidate in request_candidates.get(opening["number"], [])
                ],
                same_script_candidate_count=len(same_script_candidates),
                same_script_candidates=same_script_candidates,
                same_script_match_is_not_identity_proof=True,
                number_only_candidates_are_not_identity_proof=True,
            ),
            request_pair=pair_summary,
            reply_gap_priority=dict(
                comparisons=opening["reply_gap_review"]["comparisons"],
                expectations=opening["reply_gap_review"]["expectations"],
                other_selections=opening["reply_gap_review"]["other_selections"],
            ),
            direct_reply_witnesses=0,
            task_completion_proven=False,
        ))
    multiple_groups = {
        row["number"]: row["numbered_request_group"]
        for row in rows if row["numbered_request_group"]["status"] == "multiple"
    }
    distinct_number_only_cartesian_candidates = sum(
        group["number_only_cartesian_candidate_count"]
        for group in multiple_groups.values()
    )
    repeated_per_opening_cartesian_candidate_sum = sum(
        row["numbered_request_group"]["number_only_cartesian_candidate_count"]
        for row in rows if row["numbered_request_group"]["status"] == "multiple"
    )
    summary = dict(
        pending_openings=len(rows),
        distinct_multiple_number_groups=len(multiple_groups),
        number_only_cartesian_candidates_across_distinct_groups=distinct_number_only_cartesian_candidates,
        repeated_per_opening_cartesian_candidate_sum=repeated_per_opening_cartesian_candidate_sum,
        paired_unique_request_accept=sum(row["request_pair"]["status"] == "one_each" for row in rows),
        non_unique_or_unpaired=sum(row["request_pair"]["status"] != "one_each" for row in rows),
        accept_syntax=dict(Counter(row["syntax"] for row in rows)),
        numbered_request_group_status=dict(Counter(row["numbered_request_group"]["status"] for row in rows)),
        same_script_request_candidate_count_distribution=dict(Counter(
            str(row["numbered_request_group"]["same_script_candidate_count"])
            for row in rows
        )),
        same_script_matches_are_structural_only=True,
        direct_reply_witnesses=0,
    )
    document = dict(
        schema="stoneage.quest.nonstation.request-accept-semantics-crosswalk.r1",
        source_coverage_sha256=base["sha256"],
        accept_index_table_sha256=accept_receipt["table_sha256"],
        request_index_summary=index["summary"],
        summary=summary,
        entries=rows,
        limits=dict(
            source_metadata_is_runtime_execution=False,
            request_accept_number_match_is_completion=False,
            item_reference_is_item_transfer=False,
            source_condition_is_successful_predicate=False,
            direct_reply_witnesses_added=False,
            native_runtime_execution_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
