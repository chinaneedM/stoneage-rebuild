"""Identify unresolved openings whose nearest reply differs only outside the ACCEPT predicate.

Predicate projection is a static comparison of extracted source conditions and
controlled reply inputs. It is not a dispatch, reply, service-return or completion witness.
"""
from collections import Counter
import json

from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as semantics
from tools import stoneage_quest_request_reply_gaps as gaps
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest

FIELD_TO_PREDICATE = {
    "slots": "ITEM",
    "now": "NOWEV",
    "end": "ENDEV",
    "level": "LV",
    "field30": "SP",
    "field17": "FIELD17",
}


def _predicate_variables(groups):
    return sorted({term[0] for group in groups for term in group})


def report():
    semantic = semantics.report()
    gap = gaps.report()
    by_index = {row["opening_index"]: row for row in semantic["entries"]}
    rows = []
    for opening in gap["entries"]:
        source = by_index[opening["index"]]
        groups = source["accept_condition_groups"]
        if groups is None:
            continue
        variables = set(_predicate_variables(groups))
        for comparison in opening["comparisons"]:
            changed = sorted(comparison["differences"])
            mapped = {FIELD_TO_PREDICATE.get(name, name.upper()) for name in changed}
            if not mapped.isdisjoint(variables):
                continue
            rows.append(dict(
                opening_index=opening["index"],
                event_number=opening["number"],
                script=opening["script"],
                accept_ordinal=opening["ordinal"],
                group=opening["group"],
                source_file_sha256=source["source_file_sha256"],
                accept_section_sha256=source["section_sha256"],
                accept_condition_sha256=source["condition_sha256"],
                condition_source_status=source["accept_condition_source_status"],
                accept_condition_groups=groups,
                accept_predicate_variables=sorted(variables),
                comparison_source=comparison["source"],
                comparison_position=comparison["position"],
                comparison_trace=comparison["trace"],
                changed_input_fields=changed,
                changed_predicate_variables=sorted(mapped),
                same_selected_branch_and_header=True,
                classification="predicate_projection_equivalent_candidate",
                direct_reply_witness=False,
            ))
    rows.sort(key=lambda row: (row["opening_index"], row["comparison_source"],
                               tuple(row["comparison_position"])))
    summary = dict(
        candidate_rows=len(rows),
        distinct_openings=len({row["opening_index"] for row in rows}),
        opening_indices=sorted({row["opening_index"] for row in rows}),
        by_changed_field=dict(Counter(field for row in rows
                                      for field in row["changed_input_fields"])),
        direct_reply_witnesses=0,
        service_returns=0,
        task_completions=0,
    )
    document = dict(
        schema="stoneage.quest.nonstation.accept-predicate-projection.r1",
        source_semantics_sha256=semantic["sha256"],
        reply_gap_sha256=gap["sha256"],
        summary=summary,
        entries=rows,
        limits=dict(
            projection_uses_only_extracted_explicit_predicate_terms=True,
            unknown_or_hidden_runtime_inputs_excluded=True,
            selected_branch_and_header_match_does_not_prove_same_dispatch=False,
            predicate_projection_is_direct_reply=False,
            service_return_proven=False,
            continuous_player_session_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
