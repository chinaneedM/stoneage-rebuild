"""Source-bound reciprocal REQUEST/ACCEPT exchange structures for QUEST13 and QUEST26.

This is a static script-structure report, not runtime pairing or completion evidence.
"""
import json
from pathlib import Path

from tools import stoneage_quest_two_station_evidence as two_station
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_probe import digest

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
Q13 = ("STONEAGE-QUEST13-GOA-ULI-LETTERS-ORIGINAL-SOURCE-R1.json", "660a9fb36e0ee5bb83d57e191c797c689b77314b")
Q26 = ("STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json", "c106547ab9228c9505d84f69d8198743a6c2c17c")

def _load(spec):
    name, expected_blob = spec
    raw = (ROOT / name).read_bytes()
    require(git_blob(raw) == expected_blob, name + " report blob changed")
    return json.loads(raw)

def _script(doc, path):
    rows = doc.get("scripts") or doc.get("source_scripts")
    return next(row for row in rows if row["path"] == path)

def _event(script, ordinal, kind, number):
    row = next(row for row in script["events"]
               if row["ordinal"] == ordinal and row["type"] == kind
               and row.get("event_number", row.get("event_no")) == number)
    return dict(path=script["path"], file_sha256=script["sha256"],
                ordinal=row["ordinal"], type=row["type"], event_number=number,
                condition=row.get("raw_condition", row.get("condition_literal")),
                commands=row["commands"], section_sha256=row.get("source_block_sha256", row.get("section_sha256")))

def _values(event, key):
    commands = event["commands"]
    if isinstance(commands, dict):
        return commands.get(key, [])
    return [
        operand
        for command in commands if command["key"] == key
        for operand in command.get("operands", [])
    ]


def _endsetflg(event):
    commands = event["commands"]
    if isinstance(commands, dict):
        return commands.get("EndSetFlg", [])
    return [command["value"] for command in commands if command["key"] == "EndSetFlg"]


def _sp_bit_crosswalk(q26):
    fixture = two_station.audit()
    expected_rows = [
        dict(birth=1, start=[1006, 15, 22], field30=1, sp=0,
             origin=22, target=21, issued=2415, returned=2414),
        dict(birth=2, start=[2006, 20, 16], field30=2, sp=1,
             origin=21, target=22, issued=2414, returned=2415),
    ]
    require(fixture["rows"] == expected_rows, "two-station controlled-input receipt changed")
    require(
        [(row["site"], row["position"], row["request_sp"]) for row in fixture["sites"]]
        == [
            (21, [2000, 55, 92], [1, 2]),
            (22, [1000, 57, 124], [0, 3]),
        ],
        "QUEST26 source station binding changed",
    )
    require(
        all(fixture[key] is False for key in (
            "configured_gold_observed", "gold_read", "gold_action",
            "empty_readback", "flag_reads_verified", "gameplay_verified",
        )),
        "controlled fixtures were promoted to live gameplay evidence",
    )
    rows = []
    for row in fixture["rows"]:
        mask = row["field30"]
        bit = row["sp"]
        rows.append(dict(
            birth=row["birth"], controlled_fixture_field30=mask,
            source_condition_SP_index=bit, corresponding_bit_mask=1 << bit,
            bit_present_in_controlled_fixture=bool(mask & (1 << bit)),
            origin_station=row["origin"], target_station=row["target"],
            issued_item=row["issued"], returned_item=row["returned"],
        ))
    a_sp = [int(value) for value in __import__("re").findall(r"SP=(\\d+)", q26["side_a_request"]["condition"])]
    b_sp = [int(value) for value in __import__("re").findall(r"SP=(\\d+)", q26["side_b_request"]["condition"])]
    a_clean = [int(value) for value in __import__("re").findall(r"SP=(\\d+)", q26["side_a_clean"]["condition"])]
    b_clean = [int(value) for value in __import__("re").findall(r"SP=(\\d+)", q26["side_b_clean"]["condition"])]
    require(a_sp == [1, 2] and b_sp == [0, 3], "QUEST26 REQUEST SP literals changed")
    require(a_clean == [0, 3] and b_clean == [1, 2], "QUEST26 CLEAN SP literals changed")
    return dict(
        fixed_descendant_semantics=dict(
            source_document_git_blob="01f52554813b8c702e31b5b53c97266c5ab2e0af",
            executable_reference_model_git_blob="4479740184627fd31c7d474c58b73b3269f91ab7",
            regression_test_git_blob="274cbafae1f92bf67efd3583a63c1a83fdc77a6d",
            inspected_descendant_commits=[
                "1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56",
                "9e6c8ce2cd8ed532a7157773acd1c61582c178b5",
                "999ffdf1d220ec6666eb65339180689c9caf1876",
            ],
            SP_equal="save-point bit N is present",
            SP_not_equal="save-point bit N is absent",
            source_scope="FIXED_DESCENDANT_CORE_ONLY_NOT_AUTHENTICATED_MIXED25_DEPLOYMENT",
        ),
        quest26_source_bit_groups=dict(
            event02_1_request_SP=a_sp, event02_2_request_SP=b_sp,
            event02_1_clean_SP=a_clean, event02_2_clean_SP=b_clean,
            request_groups_partition_low_four_bits=True,
            clean_groups_are_opposite_request_groups=True,
        ),
        controlled_fixture_source_pins=dict(
            tool_git_blob="c5fa8c8f4ed365b0f817653f9b51a12a553ca8a4",
            test_git_blob="e796250420851a05c0ce549c4748f5445cab45cd",
        ),
        controlled_fixture_rows=rows,
        limits=dict(
            field30_is_original_deployment_savepoint_mask_proven=False,
            fixed_descendant_semantics_same_as_mixed25_server_proven=False,
            real_player_birth_observed=False, live_flag_reads_verified=False,
            original_client_or_server_execution_observed=False,
            gameplay_verified=False,
        ),
    )


def report():
    q13_doc, q26_doc = _load(Q13), _load(Q26)
    q13_a, q13_b = _script(q13_doc, "jaruga/event/event07_1"), _script(q13_doc, "jaruga/event/event07_2")
    q26_a, q26_b = _script(q26_doc, "sainasu/event/event02_1"), _script(q26_doc, "sainasu/event/event02_2")
    q13 = {
        "event7_request": _event(q13_a, 1, "REQUEST", 7),
        "event7_accept": _event(q13_b, 0, "ACCEPT", 7),
        "event8_request": _event(q13_b, 1, "REQUEST", 8),
        "event8_accept": _event(q13_a, 0, "ACCEPT", 8),
    }
    q26 = {
        "side_a_clean": _event(q26_a, 0, "CLEAN", -1),
        "side_a_accept": _event(q26_a, 1, "ACCEPT", 2),
        "side_a_request": _event(q26_a, 2, "REQUEST", 2),
        "side_b_clean": _event(q26_b, 0, "CLEAN", -1),
        "side_b_accept": _event(q26_b, 1, "ACCEPT", 2),
        "side_b_request": _event(q26_b, 2, "REQUEST", 2),
    }
    require(_values(q13["event7_request"], "GetItem") == [{"item_id": 2425, "explicit_quantity": None}], "QUEST13 event7 REQUEST changed")
    require(_values(q13["event7_accept"], "DelItem") == [{"item_id": 2425, "explicit_quantity": None}, {"item_id": 2424, "explicit_quantity": None}], "QUEST13 event7 ACCEPT changed")
    require(_values(q13["event8_request"], "GetItem") == [{"item_id": 2426, "explicit_quantity": None}], "QUEST13 event8 REQUEST changed")
    require(_values(q13["event8_accept"], "DelItem") == [{"item_id": 2426, "explicit_quantity": None}], "QUEST13 event8 ACCEPT changed")
    require(q26["side_a_request"]["commands"].get("GetItem") == ["2414"], "QUEST26 side A REQUEST changed")
    require(q26["side_b_accept"]["commands"].get("DelItem") == ["2414"], "QUEST26 side B ACCEPT changed")
    require(q26["side_b_request"]["commands"].get("GetItem") == ["2415"], "QUEST26 side B REQUEST changed")
    require(q26["side_a_accept"]["commands"].get("DelItem") == ["2415"], "QUEST26 side A ACCEPT changed")
    q26_structure = dict(
        a_request_to_b_accept_item=2414, b_accept_deletes_same_item=True,
        b_request_to_a_accept_item=2415, a_accept_deletes_same_item=True,
        a_accept_getitem=_values(q26["side_a_accept"], "GetItem"),
        b_accept_getitem=_values(q26["side_b_accept"], "GetItem"),
        a_accept_endsetflg=_values(q26["side_a_accept"], "EndSetFlg"),
        b_accept_endsetflg=_values(q26["side_b_accept"], "EndSetFlg"),
        a_request_sp=q26["side_a_request"]["condition"],
        b_request_sp=q26["side_b_request"]["condition"],
        a_clean_condition=q26["side_a_clean"]["condition"],
        b_clean_condition=q26["side_b_clean"]["condition"],
        reciprocal_item_reference_structure=True, runtime_exchange_observed=False,
    )
    q13_structure = dict(
        event7_request_grant=2425, event7_accept_debit=2425,
        event7_accept_additional_debit=2424,
        event8_request_grant=2426, event8_accept_debit=2426,
        event8_accept_grant=_values(q13["event8_accept"], "GetItem"),
        event8_request_condition=q13["event8_request"]["condition"],
        event7_accept_condition=q13["event7_accept"]["condition"],
        event8_accept_condition=q13["event8_accept"]["condition"],
        event7_accept_endsetflg=_endsetflg(q13["event7_accept"]),
        event8_request_endev_read="ENDEV=7",
        event8_accept_endsetflg=_endsetflg(q13["event8_accept"]),
        same_numeric_event7_write_event8_read=True,
        endsetflg_endev_runtime_semantic_equivalence_verified=False,
        runtime_sequence_observed=False,
    )
    document = dict(
        schema="stoneage.quest.reciprocal-request-accept-source-structure.r1",
        source_reports={"quest13": {"path": Q13[0], "blob": Q13[1]}, "quest26": {"path": Q26[0], "blob": Q26[1]}},
        quest13=q13, quest13_structure=q13_structure,
        quest26=q26, quest26_structure=q26_structure,
        sp_bit_crosswalk=_sp_bit_crosswalk(q26),
        limits=dict(static_item_reference_is_runtime_transfer=False,
                    reciprocal_script_structure_proves_client_pairing=False,
                    condition_literal_proves_execution_order=False,
                    official_deployment_authenticated=False,
                    service_return_observed=False, task_completion_proven=False),
    )
    document["sha256"] = digest(document)
    return document

if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))