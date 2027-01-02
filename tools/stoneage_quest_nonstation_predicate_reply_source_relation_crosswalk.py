"""Join predicate-equivalent controlled response groups to source REQUEST candidates.

Controlled response traces are isolated observations. They are not historical
player replies; the joined REQUEST/ACCEPT edges remain static source candidates.
"""
import json
from pathlib import Path

from tools import stoneage_quest_nonstation_reply_gap_priority as gap
from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
MATRIX = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json"
MATRIX_BLOB = "2ec952cc1a3d34b31b485340a4499d086bb94508"
BINDINGS = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-NPC-SOURCE-BINDINGS-20270102.json"
BINDINGS_BLOB = "8b9056f2890d32eed887282e66cb6305b1983f9a"
GAP_REPORT_SHA = "60c2a155bf18c7766b591215cae505e6498e9c9183e1bcf63d376cf3d27afecb"


def _read(name):
    return (REC / name).read_bytes()


def report():
    matrix_raw, binding_raw = _read(MATRIX), _read(BINDINGS)
    require(git_blob(matrix_raw) == MATRIX_BLOB, "REQUEST/ACCEPT matrix blob changed")
    require(git_blob(binding_raw) == BINDINGS_BLOB, "NPC binding crosswalk blob changed")
    matrix, bindings = json.loads(matrix_raw), json.loads(binding_raw)
    gap_doc = gap.report()
    require(gap_doc["sha256"] == GAP_REPORT_SHA, "predicate-equivalent reply-gap report changed")
    controlled = gap_doc["predicate_equivalent_controlled_replays"]
    rows = []
    for target in controlled["entries"]:
        index = target["index"]
        candidate_edges = [edge for edge in matrix["edges"] if edge["target_index"] == index]
        edge_rows = []
        for edge in candidate_edges:
            binding_rows = [
                dict(
                    request=row["request_npc_source_binding"],
                    target=row["target_npc_source_binding"],
                    same_create_identity=row["same_create_identity"],
                    same_floor=row["same_floor"],
                    same_spawn_coordinate=row["same_spawn_coordinate"],
                )
                for row in bindings["edges"]
                if row["target_index"] == index
                and row["request_script"] == edge["request_script"]
                and row["request_ordinal"] == edge["request_ordinal"]
            ]
            edge_rows.append(dict(
                request_script=edge["request_script"],
                request_ordinal=edge["request_ordinal"],
                request_event_number=edge["request_event_number"],
                same_event_number=edge["same_event_number"],
                same_script=edge["same_script"],
                item_reference_intersections=edge["item_reference_intersections"],
                npc_source_binding_pairs=binding_rows,
            ))
        traces = []
        for trace in target["controlled_response_traces"]:
            traces.append(dict(
                source=trace["source"],
                source_blob=trace["source_blob"],
                trace=trace["trace"],
                observations=[
                    dict(
                        position=observation["position"],
                        differences=observation["differences"],
                        replies=observation["replies"],
                        stop=observation["stop"],
                    )
                    for observation in trace["observations"]
                ],
            ))
        rows.append(dict(
            target_index=index,
            event_number=target["number"],
            script=target["script"],
            ordinal=target["ordinal"],
            source_status=target["source_status"],
            active_source_target=target["active_source_target"],
            source_file_sha256=target["source_file_sha256"],
            section_sha256=target["section_sha256"],
            condition_sha256=target["condition_sha256"],
            predicate_state_fields=target["predicate_state_fields"],
            ignored_difference_fields=target["ignored_difference_fields"],
            target_predicate_true=target["target_predicate_true"],
            exact_full_state_match=target["exact_full_state_match"],
            controlled_response_traces=traces,
            controlled_trace_count=len(traces),
            controlled_source_position_count=sum(len(t["observations"]) for t in traces),
            request_accept_candidate_edges=edge_rows,
            candidate_edge_count=len(edge_rows),
            edges_with_item_intersections=sum(
                any(values for values in edge["item_reference_intersections"].values())
                for edge in edge_rows
            ),
            same_event_number_edges=sum(edge["same_event_number"] for edge in edge_rows),
            same_event_and_item_edges=sum(
                edge["same_event_number"]
                and any(values for values in edge["item_reference_intersections"].values())
                for edge in edge_rows
            ),
            direct_reply_witnesses=target["direct_reply_witnesses"],
            task_completion_proven=target["task_completion_proven"],
        ))

    active = [row for row in rows if row["active_source_target"]]
    priority_indices = {8, 10, 14, 24, 41, 47, 57, 59, 60}
    summary = dict(
        predicate_equivalent_groups=len(rows),
        active_predicate_equivalent_groups=len(active),
        terminal_predicate_equivalent_groups=len(rows) - len(active),
        controlled_response_traces=sum(row["controlled_trace_count"] for row in rows),
        controlled_source_positions=sum(row["controlled_source_position_count"] for row in rows),
        active_groups_with_item_intersection=sum(row["edges_with_item_intersections"] > 0 for row in active),
        active_groups_with_same_event_and_item_edge=sum(row["same_event_and_item_edges"] > 0 for row in active),
        active_groups_in_ten_priority_raw_condition_pairs=sum(row["target_index"] in priority_indices for row in active),
        joined_request_accept_candidate_edges=sum(row["candidate_edge_count"] for row in rows),
        direct_reply_witnesses=sum(row["direct_reply_witnesses"] for row in rows),
        task_completions_proven=sum(row["task_completion_proven"] for row in rows),
    )
    require([row["target_index"] for row in rows] == [8, 10, 11, 12, 47, 57, 58],
            "predicate-equivalent target index list changed")
    require(summary == dict(
        predicate_equivalent_groups=7,
        active_predicate_equivalent_groups=6,
        terminal_predicate_equivalent_groups=1,
        controlled_response_traces=7,
        controlled_source_positions=11,
        active_groups_with_item_intersection=5,
        active_groups_with_same_event_and_item_edge=4,
        active_groups_in_ten_priority_raw_condition_pairs=4,
        joined_request_accept_candidate_edges=20,
        direct_reply_witnesses=0,
        task_completions_proven=0,
    ), "predicate-equivalent/source relation crosswalk summary changed")
    document = dict(
        schema="stoneage.quest.nonstation.predicate-reply-source-relation-crosswalk.r1",
        gap_report_sha256=GAP_REPORT_SHA,
        request_accept_matrix_git_blob=MATRIX_BLOB,
        npc_binding_crosswalk_git_blob=BINDINGS_BLOB,
        summary=summary,
        entries=rows,
        limits=dict(
            controlled_response_is_not_historical_player_reply=True,
            predicate_equivalence_is_not_exact_full_state_match=True,
            request_accept_edge_is_not_dispatch_proof=True,
            source_npc_binding_is_not_walkability_proof=True,
            service_return_proven=False,
            task_completion_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
