"""Source-only follow-up for 14 nonstation REQUEST/ACCEPT candidate targets.

This preserves candidate multiplicity, source hashes, partial NPC CREATE bindings,
and condition/action syntax status. It never selects a unique task chain or claims
historical dispatch, service success, player state mutation, or completion.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json

from tools import stoneage_quest_condition_action_grammar_inventory as grammar
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB\nfrom tools.stoneage_quest_exchange_audit import frozen_catalogue, require

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
RELATION = ROOT / "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-SOURCE-RELATION-CANDIDATES-20270102.json"
NPC_BINDINGS = ROOT / "STONEAGE-QUEST-NONSTATION-REQUEST-ACCEPT-NPC-SOURCE-BINDINGS-20270102.json"
RELATION_BLOB = "2ec952cc1a3d34b31b485340a4499d086bb94508"
NPC_BLOB = "8b9056f2890d32eed887282e66cb6305b1983f9a"
CATALOGUE_BLOB = "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2"
PARENT_RAR = "d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5"
PRIVATE_NPC_ZIP = "c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f"
TARGETS = (7, 9, 12, 15, 31, 36, 37, 38, 39, 40, 51, 52, 55, 58)
ITEM_INTERSECTIONS = (
    "request_get_vs_accept_predicate", "request_get_vs_accept_delete",
    "request_get_vs_accept_reward", "request_delete_vs_accept_predicate",
    "request_delete_vs_accept_delete", "request_delete_vs_accept_reward",
)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _key(script, ordinal):
    return script, int(ordinal)


def report():
    rel = _load(RELATION)
    npc = _load(NPC_BINDINGS)
    cat = frozen_catalogue()
    require(cat["source"]["original_RAR_sha256"] == PARENT_RAR
            and CATALOGUE_BLOB == CATALOGUE_BLOB, "catalogue identity changed")
    require(rel["sources"]["quest_catalogue_git_blob"] == CATALOGUE_BLOB
            and rel["sources"]["private_npc_zip_sha256"] == PRIVATE_NPC_ZIP
            and rel["sources"]["private_npc_zip_bytes"] == 995176
            and rel["sources"]["private_npc_zip_crc_verified"] == 2205,
            "REQUEST/ACCEPT relation source identity changed")
    require(npc["sources"]["request_accept_candidate_matrix_git_blob"] == RELATION_BLOB
            and npc["sources"]["quest_catalogue_git_blob"] == CATALOGUE_BLOB
            and npc["sources"]["private_npc_zip_sha256"] == PRIVATE_NPC_ZIP,
            "NPC CREATE binding source identity changed")
    require(len(rel["edges"]) == 64 and rel["summary"]["target_openings_with_candidates"] == 23
            and len(npc["edges"]) == 72 and npc["summary"]["relation_edges"] == 64,
            "candidate matrix denominator changed")

    blocks = {(b["script_path"], b["script_block_ordinal"]): b
              for b in cat["source_event_blocks"]}
    grammar_report = grammar.report()
    conditions = {_key(r["script"], r["ordinal"]): r for r in grammar_report["condition_rows"]}
    actions = defaultdict(list)
    for row in grammar_report["action_rows"]:
        actions[_key(row["script"], row["ordinal"])].append(row)

    rel_edges = [e for e in rel["edges"] if e["target_index"] in TARGETS]
    npc_edges = [e for e in npc["edges"] if e["target_index"] in TARGETS]
    require(len(rel_edges) == 30 and len(npc_edges) == 30
            and {e["target_index"] for e in rel_edges} == set(TARGETS)
            and {e["target_index"] for e in npc_edges} == set(TARGETS),
            "14-target subset changed")

    npc_by_key = defaultdict(list)
    for e in npc_edges:
        k = (e["target_index"], e["target_script"], e["target_ordinal"],
             e["request_script"], e["request_ordinal"])
        npc_by_key[k].append(e)

    def validate_section(script, ordinal, file_sha, section_sha, event_number):
        key = _key(script, ordinal)
        require(key in blocks, f"missing source section: {key}")
        b = blocks[key]
        require(b["source_file_sha"] == file_sha
                and b["source_section_decoded_cp950_normalized_UTF8_sha256"] == section_sha
                and int(b["event_number"]) == int(event_number),
                f"source identity mismatch: {key}")
        return b

    edge_rows = []
    for e in rel_edges:
        target = validate_section(e["target_script"], e["target_ordinal"],
                                  e["target_source_file_sha256"], e["target_section_sha256"],
                                  e["target_event_number"])
        request = validate_section(e["request_script"], e["request_ordinal"],
                                   e["request_source_file_sha256"], e["request_section_sha256"],
                                   e["request_event_number"])
        k = (e["target_index"], e["target_script"], e["target_ordinal"],
             e["request_script"], e["request_ordinal"])
        matches = npc_by_key[k]
        require(len(matches) == 1, "NPC binding edge missing or duplicated")
        n = matches[0]
        tb, rb = n["target_npc_source_binding"], n["request_npc_source_binding"]
        require(tb["status"] == rb["status"] == "PARTIAL_BINDING"
                and tb["origin_class"] == rb["origin_class"] == "UNRESOLVED"
                and n["binding_comparison_status"] == "SOURCE_CREATE_BOUND",
                "unexpected NPC binding promotion")
        require(tb["source_create_file_sha256"] and rb["source_create_file_sha256"],
                "missing source CREATE file identity")

        tc = conditions.get(_key(e["target_script"], e["target_ordinal"]))
        rc = conditions.get(_key(e["request_script"], e["request_ordinal"]))
        intersections = [name for name in ITEM_INTERSECTIONS
                         if e["item_reference_intersections"].get(name)]
        edge_rows.append(dict(
            target_index=e["target_index"], target_event_number=e["target_event_number"],
            target_script=e["target_script"], target_ordinal=e["target_ordinal"],
            target_file_sha256=e["target_source_file_sha256"],
            target_section_sha256=e["target_section_sha256"],
            target_condition_status=tc["status"] if tc else "missing_condition_row",
            target_action_commands=sorted({a["command"] for a in actions.get(
                _key(e["target_script"], e["target_ordinal"]), [])}),
            request_script=e["request_script"], request_ordinal=e["request_ordinal"],
            request_event_number=e["request_event_number"],
            request_file_sha256=e["request_source_file_sha256"],
            request_section_sha256=e["request_section_sha256"],
            request_condition_status=rc["status"] if rc else "missing_condition_row",
            request_action_commands=sorted({a["command"] for a in actions.get(
                _key(e["request_script"], e["request_ordinal"]), [])}),
            relation_class=("same_script_same_event" if e["same_script"] and e["same_event_number"]
                            else "cross_script_same_event" if e["same_event_number"]
                            else "request_event_minus_one" if int(e["request_event_number"]) == -1
                            else "other_candidate"),
            same_script=e["same_script"], same_event_number=e["same_event_number"],
            item_intersection_categories=intersections,
            request_create=dict(path=rb["create_path"], ordinal=rb["create_ordinal"],
                                block_sha256=rb["create_block_sha256"],
                                file_sha256=rb["source_create_file_sha256"],
                                floor_id=rb["floor_id"], coordinate=rb["spawn_coordinate"],
                                direction=rb["direction"], origin_class=rb["origin_class"]),
            target_create=dict(path=tb["create_path"], ordinal=tb["create_ordinal"],
                               block_sha256=tb["create_block_sha256"],
                               file_sha256=tb["source_create_file_sha256"],
                               floor_id=tb["floor_id"], coordinate=tb["spawn_coordinate"],
                               direction=tb["direction"], origin_class=tb["origin_class"]),
            same_create_identity=n["same_create_identity"],
            same_floor=n["same_floor"], same_spawn_coordinate=n["same_spawn_coordinate"],
        ))

    per_target = []
    for target_index in TARGETS:
        rows = [r for r in edge_rows if r["target_index"] == target_index]
        first = rows[0]
        target_create = first["target_create"]
        require(all(r["target_script"] == first["target_script"]
                    and r["target_ordinal"] == first["target_ordinal"]
                    and r["target_section_sha256"] == first["target_section_sha256"]
                    for r in rows), "target identity is not stable")
        require(all(r["target_create"] == target_create for r in rows),
                "target CREATE identity is not stable")
        per_target.append(dict(
            target_index=target_index, event_number=first["target_event_number"],
            script=first["target_script"], ordinal=first["target_ordinal"],
            section_sha256=first["target_section_sha256"],
            condition_status=first["target_condition_status"],
            action_commands=first["target_action_commands"],
            candidate_edges=len(rows),
            request_scripts=sorted({r["request_script"] for r in rows}),
            relation_classes=dict(Counter(r["relation_class"] for r in rows)),
            item_intersection_edges=sum(bool(r["item_intersection_categories"]) for r in rows),
            target_create=target_create,
            create_binding_scope="PARTIAL_SOURCE_CREATE_REFERENCE_ORIGIN_UNRESOLVED",
        ))

    relation_classes = Counter(r["relation_class"] for r in edge_rows)
    intersections = sum(bool(r["item_intersection_categories"]) for r in edge_rows)
    require(relation_classes == {
        "same_script_same_event": 10,
        "cross_script_same_event": 12,
        "request_event_minus_one": 7,
        "other_candidate": 1,
    } and intersections == 8, "candidate relation class census changed")
    require(len({r["request_script"] for r in edge_rows}) == 16
            and len({r["target_script"] for r in edge_rows}) == 12,
            "candidate script census changed")
    require(all(r["request_create"]["origin_class"] == r["target_create"]["origin_class"] == "UNRESOLVED"
                for r in edge_rows), "source origin unexpectedly promoted")

    return dict(
        schema="stoneage.quest.nonstation.14-target-request-accept-followup.r1",
        sources=dict(
            relation_report_git_blob=RELATION_BLOB,
            npc_binding_report_git_blob=NPC_BLOB,
            catalogue_git_blob=CATALOGUE_BLOB,
            parent_rar_sha256=PARENT_RAR,
            private_npc_zip_sha256=PRIVATE_NPC_ZIP,
            private_npc_zip_bytes=995176,
            private_npc_zip_crc_verified=2205,
        ),
        summary=dict(
            target_indices=list(TARGETS), targets=len(per_target),
            candidate_edges=len(edge_rows),
            unique_accept_scripts=len({r["target_script"] for r in edge_rows}),
            unique_request_scripts=len({r["request_script"] for r in edge_rows}),
            relation_classes=dict(relation_classes),
            edges_with_item_reference_intersections=intersections,
            npc_binding_edges=len(npc_edges),
            partial_create_bindings=len(edge_rows),
            origin_unresolved=len(edge_rows),
        ),
        limits=dict(
            relation_is_candidate_not_unique_task_chain=True,
            same_event_number_does_not_prove_dispatch=True,
            item_reference_intersection_does_not_prove_transfer=True,
            npc_create_binding_is_static_source_reference=True,
            floor_coordinate_is_not_walkability_or_collision_proof=True,
            native_dispatch_proven=False,
            npc_interaction_proven=False,
            service_return_proven=0,
            player_state_writes_proven=0,
            save_reload_proven=0,
            task_completion_proven=0,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
        targets=per_target,
        edges=edge_rows,
    )


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
