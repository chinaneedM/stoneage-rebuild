"""Bind REQUEST/ACCEPT candidate edges to original NPC CREATE source rows.

Coordinates and floor IDs are source metadata only. They do not establish
walkability, a real NPC instance, dispatch, or a player interaction.
"""
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "research" / "recovered"
REPORT = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-NPC-SOURCE-BINDINGS-20270102.json"
MATRIX = "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json"
MATRIX_BLOB = "2ec952cc1a3d34b31b485340a4499d086bb94508"
CATALOGUE = "STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
NPC_INDEX = "STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json"
NPC_INDEX_BLOB = "a088b61a3212f7049e7793f587123ffb29bebad7"
ZIP_SHA256 = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"


def _read(name):
    return (REC / name).read_bytes()


def _binding(script_path, refs, creates):
    rows = []
    for ref in refs.get(script_path, []):
        create = creates.get((ref["create_source_path"], ref["create_brace_ordinal"]))
        if create is None:
            rows.append(dict(status="CREATE_ROW_MISSING", create_path=ref["create_source_path"],
                             create_ordinal=ref["create_brace_ordinal"]))
            continue
        rows.append(dict(
            status="PARTIAL_BINDING",
            create_path=ref["create_source_path"],
            create_ordinal=ref["create_brace_ordinal"],
            create_block_sha256=create[4],
            floor_id=int(create[5]),
            graphic_alias=create[6],
            spawn_coordinate=[int(create[7][0]), int(create[7][1])],
            direction=create[10],
            create_count=create[9],
            source_create_file_sha256=ref["create_source_sha"],
            original_script_sha256=ref["original_script_sha"],
            template_reference=create[13],
            origin_class=ref.get("origin_class", "UNRESOLVED"),
        ))
    return rows


def verify():
    report = json.loads(_read(REPORT))
    matrix_raw = _read(MATRIX)
    catalogue_raw = _read(CATALOGUE)
    npc_raw = _read(NPC_INDEX)
    require(git_blob(matrix_raw) == MATRIX_BLOB, "REQUEST/ACCEPT candidate matrix blob changed")
    require(git_blob(catalogue_raw) == CATALOGUE_BLOB, "quest catalogue blob changed")
    require(git_blob(npc_raw) == NPC_INDEX_BLOB, "NPC source index blob changed")
    matrix = json.loads(matrix_raw)
    catalogue = json.loads(catalogue_raw)
    npc = json.loads(npc_raw)
    require(report["schema"] == "stoneage.quest.nonstation.request-accept-npc-source-binding-crosswalk.r1",
            "NPC source binding report schema changed")
    require(report["sources"]["request_accept_candidate_matrix_git_blob"] == MATRIX_BLOB
            and report["sources"]["quest_catalogue_git_blob"] == CATALOGUE_BLOB
            and report["sources"]["npc_source_index_git_blob"] == NPC_INDEX_BLOB
            and report["sources"]["private_npc_zip_sha256"] == ZIP_SHA256,
            "NPC binding provenance changed")

    refs = {}
    for ref in catalogue["source_creation_references"]:
        refs.setdefault(ref["original_script_path"], []).append(ref)
    creates = {(row[0], row[1]): row for row in npc["create_rows"]}
    expected = []
    for edge in matrix["edges"]:
        request_bindings = _binding(edge["request_script"], refs, creates)
        target_bindings = _binding(edge["target_script"], refs, creates)
        require(request_bindings and target_bindings,
                "candidate script lacks source CREATE reference")
        for request in request_bindings:
            for target in target_bindings:
                resolved = request["status"] == target["status"] == "PARTIAL_BINDING"
                same_floor = resolved and request["floor_id"] == target["floor_id"]
                same_coordinate = bool(same_floor
                    and request["spawn_coordinate"] == target["spawn_coordinate"])
                expected.append(dict(
                    target_index=edge["target_index"],
                    target_event_number=edge["target_event_number"],
                    target_script=edge["target_script"],
                    target_ordinal=edge["target_ordinal"],
                    request_script=edge["request_script"],
                    request_ordinal=edge["request_ordinal"],
                    request_event_number=edge["request_event_number"],
                    same_event_number=edge["same_event_number"],
                    same_script=edge["same_script"],
                    item_reference_intersections=edge["item_reference_intersections"],
                    request_npc_source_binding=request,
                    target_npc_source_binding=target,
                    same_create_identity=bool(resolved and
                        request["create_path"] == target["create_path"] and
                        request["create_ordinal"] == target["create_ordinal"]),
                    same_floor=bool(same_floor),
                    same_spawn_coordinate=same_coordinate,
                    binding_comparison_status="SOURCE_CREATE_BOUND" if resolved else "CREATE_ROW_MISSING",
                ))
    require(report["edges"] == expected, "NPC source binding edge matrix changed")
    summary = dict(
        relation_edges=len(matrix["edges"]),
        request_accept_binding_pairs=len(expected),
        unique_request_scripts=len({edge["request_script"] for edge in matrix["edges"]}),
        request_scripts_with_single_create_binding=sum(
            len(_binding(path, refs, creates)) == 1
            for path in {edge["request_script"] for edge in matrix["edges"]}
        ),
        unique_target_scripts=len({edge["target_script"] for edge in matrix["edges"]}),
        target_create_bindings=sum(
            len(_binding(path, refs, creates))
            for path in {edge["target_script"] for edge in matrix["edges"]}
        ),
        binding_comparisons=len(expected),
        same_create_identity=sum(edge["same_create_identity"] for edge in expected),
        same_floor=sum(edge["same_floor"] for edge in expected),
        different_floor=sum(edge["binding_comparison_status"] == "SOURCE_CREATE_BOUND"
                            and not edge["same_floor"] for edge in expected),
        same_spawn_coordinate=sum(edge["same_spawn_coordinate"] for edge in expected),
        unresolved_binding_pairs=sum(edge["binding_comparison_status"] != "SOURCE_CREATE_BOUND"
                                      for edge in expected),
    )
    require(report["summary"] == summary, "NPC source binding summary changed")
    require(summary == dict(
        relation_edges=64, request_accept_binding_pairs=72,
        unique_request_scripts=24, request_scripts_with_single_create_binding=24,
        unique_target_scripts=20, target_create_bindings=21,
        binding_comparisons=72, same_create_identity=14,
        same_floor=15, different_floor=57, same_spawn_coordinate=14,
        unresolved_binding_pairs=0,
    ), "expected NPC source binding census changed")
    require(report["limits"]["create_binding_is_static_source_reference"]
            and report["limits"]["floor_and_coordinate_are_not_walkability_or_collision_proof"]
            and report["limits"]["same_floor_does_not_prove_npc_interaction_or_request_dispatch"]
            and report["limits"]["source_pair_does_not_prove_historical_player_reply"]
            and not report["limits"]["native_dispatch_proven"]
            and not report["limits"]["service_return_proven"]
            and not report["limits"]["task_completion_proven"]
            and not report["limits"]["player_save_read_or_write"]
            and not report["limits"]["gameplay_enabled"],
            "NPC binding evidence limits changed")
    return report


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
