"""Source-bound reciprocal REQUEST/ACCEPT exchange structures for QUEST13 and QUEST26.

This is a static script-structure report, not runtime pairing or completion evidence.
"""
import json
from pathlib import Path

from tools import stoneage_exchangeman_mutation_model as mutation
from tools import stoneage_quest_request_cleanup as cleanup
from tools import stoneage_quest_two_station_evidence as two_station
from tools.stoneage_quest_exchange_audit import git_blob, require
from tools.stoneage_quest_request_probe import digest

ROOT = Path(__file__).resolve().parents[1] / "research" / "recovered"
Q13 = ("STONEAGE-QUEST13-GOA-ULI-LETTERS-ORIGINAL-SOURCE-R1.json", "660a9fb36e0ee5bb83d57e191c797c689b77314b")
Q26 = ("STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json", "c106547ab9228c9505d84f69d8198743a6c2c17c")

def _file_blob(path):
    return git_blob((ROOT.parent.parent / path).read_bytes())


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
    require(
        _file_blob("research/mechanics/STONEAGE-EXCHANGEMAN-CONDITION-CORE-R1.md")
        == "01f52554813b8c702e31b5b53c97266c5ab2e0af"
        and _file_blob("tools/stoneage_exchangeman_condition_model.py")
        == "4479740184627fd31c7d474c58b73b3269f91ab7"
        and _file_blob("tests/test_stoneage_exchangeman_condition_model.py")
        == "274cbafae1f92bf67efd3583a63c1a83fdc77a6d"
        and _file_blob("tools/stoneage_quest_two_station_evidence.py")
        == "c5fa8c8f4ed365b0f817653f9b51a12a553ca8a4"
        and _file_blob("tests/test_stoneage_quest_two_station_evidence.py")
        == "e796250420851a05c0ce549c4748f5445cab45cd"
        and _file_blob("tools/stoneage_world37_capture_required_table.py")
        == "3394df748ad12054548cedcc8e1c16238e5b1dcc"
        and _file_blob("tools/stoneage_quest_request_two_birth.py")
        == "fb88f284a6a00227102d23edabb1f17001f15cdc"
        and _file_blob("tests/test_stoneage_quest_request_two_birth.py")
        == "80d41e768005288f9616a3c6cd3a0cdd43b55209"
        and _file_blob("tools/stoneage_quest_exchange_probe.py")
        == "35a8b629b4b86ab694b71ced015434bc34fe5cc9"
        and _file_blob("tools/stoneage_quest_request_branching.py")
        == "fb6cb44455b633ffbb0cd5fd6677335010944393"
        and _file_blob("tests/test_stoneage_quest_request_branching.py")
        == "59849bc63ddd8b9c27903d5c4fc092a5de81d798"
        and _file_blob("research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json")
        == "121965f3fd5809768e6d864d2a801220d6ecf303"
        and _file_blob("tools/stoneage_quest_request_cleanup.py")
        == "c6434bd82b256e24e48a788e346ca16c42c5c362"
        and _file_blob("tests/test_stoneage_quest_request_cleanup.py")
        == "ea440b4b852e7e3a7215fd1f4377f254e5ecc9e3"
        and _file_blob("research/recovered/STONEAGE-QUEST-REQUEST-CLEANUP-20261226.json")
        == "c9bc6d5c2319f23aae750312a2abf44daec1d600",
        "fixed-descendant, preserved-carrier or controlled-fixture source blob changed",
    )
    fixture = two_station.audit()
    birth_receipt = two_station.birth.report()
    require(
        birth_receipt["carrier_sha256"]
        == "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00"
        and birth_receipt["carrier_sha256"] == two_station.birth.EXE_EXPECTED_SHA,
        "preserved GMSV carrier identity changed",
    )
    branch_receipt = two_station.branch.load_report()
    two_station._matrix(branch_receipt["observations"]["2"])
    require(
        branch_receipt["carrier_sha256"] == two_station.branch.CARRIER
        and branch_receipt["summary"]["field30_openings"] == 32,
        "same-carrier ExChangeMan branch receipt changed",
    )
    matrix_rows = [
        dict(field30_mask=value, side_a=branch_receipt["observations"]["2"]["matrix"][str(value)][0],
             side_b=branch_receipt["observations"]["2"]["matrix"][str(value)][1])
        for value in range(16)
    ]
    carrier_rows = []
    for index, draft in enumerate(birth_receipt["drafts"]):
        expected_mask = 1 << index
        expected_bits = [int(index == bit) for bit in range(4)]
        require(
            draft["birth"] == index + 1
            and draft["field30"] == expected_mask
            and draft["bits"] == expected_bits,
            "GMSV _NPC_SavePointCheck readback changed",
        )
        carrier_rows.append(dict(
            birth=draft["birth"], field30=draft["field30"],
            _NPC_SavePointCheck_indices=[i for i, value in enumerate(draft["bits"]) if value],
            _NPC_SavePointCheck_bits=draft["bits"],
        ))
    require(
        all(value is False for value in birth_receipt["limits"].values()),
        "isolated GMSV draft was promoted to live player/save evidence",
    )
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
    a_sp = [int(value) for value in __import__("re").findall(r"SP=(\d+)", q26["side_a_request"]["condition"])]
    b_sp = [int(value) for value in __import__("re").findall(r"SP=(\d+)", q26["side_b_request"]["condition"])]
    a_clean = [int(value) for value in __import__("re").findall(r"SP=(\d+)", q26["side_a_clean"]["condition"])]
    b_clean = [int(value) for value in __import__("re").findall(r"SP=(\d+)", q26["side_b_clean"]["condition"])]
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
        pinned_preserved_gmsv_condition_probe=dict(
            carrier_exe_sha256=birth_receipt["carrier_sha256"],
            archive_sha256=branch_receipt["carrier_sha256"],
            branch_report_git_blob="121965f3fd5809768e6d864d2a801220d6ecf303",
            branch_tool_git_blob="fb6cb44455b633ffbb0cd5fd6677335010944393",
            branch_test_git_blob="59849bc63ddd8b9c27903d5c4fc092a5de81d798",
            native_function="NPC_ExChangeManEventCheck",
            field30_masks_tested=list(range(16)),
            matrix_rows=matrix_rows,
            execution_scope="EXACT_PINNED_GMSV_BYTES_IN_ISOLATED_UNICORN_WITH_CONTROLLED_FIELD30_INPUTS",
        ),
        pinned_preserved_gmsv_field30_bitcheck=dict(
            carrier_sha256=birth_receipt["carrier_sha256"],
            carrier_bytes=1897867,
            carrier_identity_source_git_blob="3394df748ad12054548cedcc8e1c16238e5b1dcc",
            birth_probe_tool_git_blob="fb88f284a6a00227102d23edabb1f17001f15cdc",
            birth_probe_test_git_blob="80d41e768005288f9616a3c6cd3a0cdd43b55209",
            exchange_probe_tool_git_blob="35a8b629b4b86ab694b71ced015434bc34fe5cc9",
            native_function="_NPC_SavePointCheck",
            executed_for_indices=[0, 1, 2, 3],
            isolated_draft_rows=carrier_rows,
            execution_scope="EXACT_PINNED_GMSV_BYTES_IN_ISOLATED_UNICORN_UP_TO_ARRAY_INSERTION_BOUNDARY",
        ),
        controlled_fixture_rows=rows,
        limits=dict(
            official_early_release_deployment_identity_authenticated=False,
            same_archive_actual_server_deployment_authenticated=False,
            pinned_GMSV_live_server_started=False,
            real_player_birth_observed=False, actual_player_save_observed=False,
            live_flag_reads_verified=False,
            original_client_or_server_process_started=False,
            gameplay_verified=False,
        ),
    )


def _flag_mutation_crosswalk(q13, q26):
    birth_receipt = two_station.birth.report()
    require(
        birth_receipt["carrier_sha256"]
        == "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00",
        "same-carrier flag helper probe identity changed",
    )
    require(
        _file_blob("research/mechanics/STONEAGE-EXCHANGEMAN-MUTATION-CORE-R1.md")
        == "2f00ed354c0dabb8492cc89369498d3144d45207"
        and _file_blob("tools/stoneage_exchangeman_mutation_model.py")
        == "205924bd24db6e642cc74abb1f68dfcb62e5f6e9"
        and _file_blob("tests/test_stoneage_exchangeman_mutation_model.py")
        == "99011d38d12a07093e269a33110e79666af2c6ea",
        "fixed-descendant mutation source blob changed",
    )
    # The source ACCEPT predicates themselves require NOWEV=N before EndSetFlg:N.
    # This synthetic transition checks the fixed-descendant mutation model only.
    cleanup_receipt = cleanup.report()
    cleanup_rows = []
    for script in ("sainasu/event/event02_1", "sainasu/event/event02_2"):
        row = next(
            item for item in cleanup_receipt["entries"]
            if item["script"] == script and item["ordinal"] == 0
        )
        target_field30 = 1 if script.endswith("event02_1") else 2
        case = next(
            item for item in row["cases"]
            if item["field30"] == target_field30 and item["guarded"] is False
        )
        confirm = case["phases"]["confirm"]
        require(
            row["status"] == "clear_call_stop"
            and confirm[4] == cleanup.CLEAR
            and confirm[5] == 2
            and confirm[6] == [],
            "QUEST26 CLEAN no longer stops at the same-carrier clear helper entry",
        )
        cleanup_rows.append(dict(
            script=script, ordinal=0, field30=target_field30,
            stop=confirm[4], operand=confirm[5], pre_stop_changes=confirm[6],
            callee_body_executed=False,
        ))
    route_rows = []
    for mask in (1, 2):
        route = two_station.branch.load_report()["observations"]["2"]["routes"][str(mask)]
        require(
            route[1]["changes"] == [[2, [["remove"], ["create"], ["insert"],
                                        ["clear", 2], ["finish", 2]]]],
            "QUEST26 ACCEPT callback trace changed",
        )
        route_rows.append(dict(
            field30=mask, issued_item=route[0]["requested"][0],
            accepted_item=route[1]["post"][0][0][1],
            accept_callback_sequence=route[1]["changes"][0][1],
            nowevent_toggle_helper="_NPC_NowEventSetFlgCls",
            endevent_set_helper="_NPC_EventSetFlg",
            raw_callback_clear_label_is_semantic_clear=False,
            helper_bodies_executed=False,
        ))
    require(
        cleanup_receipt["limits"] == cleanup.LIMITS,
        "CLEAN boundary limits changed",
    )
    q26_end = mutation.apply_flag_mutations(
        now_flags=(2,), end_flags=(), event_no=2, end_set=(2,)
    )
    q26_clean = mutation.apply_flag_mutations(
        now_flags=(2,), end_flags=(2,), event_no=-1, clean=(2,)
    )
    q13_event7_end = mutation.apply_flag_mutations(
        now_flags=(7,), end_flags=(), event_no=7, end_set=(7,)
    )
    q13_event8_end = mutation.apply_flag_mutations(
        now_flags=(8,), end_flags=(), event_no=8, end_set=(8,)
    )
    require(q26["side_a_accept"]["event_number"] == 2
            and q26["side_a_accept"]["condition"] == "NOWEV=2&ITEM=2415"
            and _values(q26["side_a_accept"], "EndSetFlg") == ["2"],
            "QUEST26 side A ACCEPT flag mutation source changed")
    require(q26["side_b_accept"]["event_number"] == 2
            and q26["side_b_accept"]["condition"] == "NOWEV=2&ITEM=2414"
            and _values(q26["side_b_accept"], "EndSetFlg") == ["2"],
            "QUEST26 side B ACCEPT flag mutation source changed")
    require(q26["side_a_clean"]["event_number"] == -1
            and q26["side_a_clean"]["condition"].startswith("ENDEV=2&")
            and _values(q26["side_a_clean"], "CleanFlg") == ["2"],
            "QUEST26 side A CLEAN flag mutation source changed")
    require(q26["side_b_clean"]["event_number"] == -1
            and q26["side_b_clean"]["condition"].startswith("ENDEV=2&")
            and _values(q26["side_b_clean"], "CleanFlg") == ["2"],
            "QUEST26 side B CLEAN flag mutation source changed")
    require(q13["event7_accept"]["event_number"] == 7
            and q13["event7_accept"]["condition"].startswith("NOWEV=7&")
            and _endsetflg(q13["event7_accept"]) == [7],
            "QUEST13 event7 ACCEPT flag mutation source changed")
    require(q13["event8_request"]["condition"].startswith("LV>0&ENDEV=7&")
            and q13["event8_accept"]["event_number"] == 8
            and q13["event8_accept"]["condition"].startswith("NOWEV=8&")
            and _endsetflg(q13["event8_accept"]) == [8],
            "QUEST13 event8 flag mutation source changed")
    require(
        q26_end == dict(
            now_flags=frozenset(), end_flags=frozenset({2}),
            trace=(("toggle_now", 2), ("set_end", 2)),
        ),
        "fixed-descendant EndSetFlg transition changed",
    )
    require(
        q26_clean == dict(
            now_flags=frozenset(), end_flags=frozenset(),
            trace=(("clear_now_and_end_if_present", 2),),
        ),
        "fixed-descendant CleanFlg transition changed",
    )
    require(
        q13_event7_end["now_flags"] == frozenset()
        and q13_event7_end["end_flags"] == frozenset({7})
        and q13_event8_end["now_flags"] == frozenset()
        and q13_event8_end["end_flags"] == frozenset({8}),
        "fixed-descendant QUEST13 flag transitions changed",
    )
    return dict(
        fixed_descendant_semantics=dict(
            source_document_git_blob="2f00ed354c0dabb8492cc89369498d3144d45207",
            executable_reference_model_git_blob="205924bd24db6e642cc74abb1f68dfcb62e5f6e9",
            regression_test_git_blob="99011d38d12a07093e269a33110e79666af2c6ea",
            inspected_descendant_commits=[
                "1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56",
                "9e6c8ce2cd8ed532a7157773acd1c61582c178b5",
                "999ffdf1d220ec6666eb65339180689c9caf1876",
            ],
            EndSetFlg="toggle NOWEVENT at EventNo when EventNo != -1, then set each ENDEVENT bit",
            CleanFlg="conditionally clear each requested bit from both NOWEVENT and ENDEVENT",
            scope="FIXED_DESCENDANT_MUTATION_CORE_NOT_AUTHENTICATED_MIXED25_DEPLOYMENT",
        ),
        same_GMSV_call_boundary=dict(
            carrier_exe_sha256=two_station.birth.report()["carrier_sha256"],
            branch_accept_routes=route_rows,
            clean_helper_entry_stops=cleanup_rows,
            cleanup_report_git_blob="c9bc6d5c2319f23aae750312a2abf44daec1d600",
            cleanup_tool_git_blob="c6434bd82b256e24e48a788e346ca16c42c5c362",
            cleanup_test_git_blob="ea440b4b852e7e3a7215fd1f4377f254e5ecc9e3",
            limits=dict(clean_helper_body_executed=False, accept_helper_bodies_executed=False,
                        flag_mutations_observed=False, state_persistence_verified=False),
            interpretation=dict(
                raw_callback_clear_label="instrumentation label only; maps to a NOWEVENT toggle helper",
                nowevent_toggle_semantics="FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY",
                endevent_set_semantics="FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY",
                clean_helper_semantics="FIXED_DESCENDANT_SOURCE_COMPARISON_ONLY",
            ),
        ),
        source_observations=dict(
            quest26_accept_conditions=["NOWEV=2&ITEM=2415", "NOWEV=2&ITEM=2414"],
            quest26_accept_EndSetFlg=[["2"], ["2"]],
            quest26_clean_conditions=[
                q26["side_a_clean"]["condition"], q26["side_b_clean"]["condition"]
            ],
            quest26_clean_CleanFlg=[["2"], ["2"]],
            quest13_event7_accept_condition=q13["event7_accept"]["condition"],
            quest13_event7_EndSetFlg=[7],
            quest13_event8_request_condition=q13["event8_request"]["condition"],
            quest13_event8_accept_condition=q13["event8_accept"]["condition"],
            quest13_event8_EndSetFlg=[8],
        ),
        fixed_descendant_synthetic_transitions=dict(
            quest26_EndSetFlg2=dict(
                before_now=[2], before_end=[],
                after_now=sorted(q26_end["now_flags"]), after_end=sorted(q26_end["end_flags"]),
                trace=list(q26_end["trace"]),
            ),
            quest26_CleanFlg2=dict(
                before_now=[2], before_end=[2],
                after_now=sorted(q26_clean["now_flags"]), after_end=sorted(q26_clean["end_flags"]),
                trace=list(q26_clean["trace"]),
            ),
            quest13_EndSetFlg7=dict(
                after_now=sorted(q13_event7_end["now_flags"]),
                after_end=sorted(q13_event7_end["end_flags"]),
                trace=list(q13_event7_end["trace"]),
            ),
            quest13_EndSetFlg8=dict(
                after_now=sorted(q13_event8_end["now_flags"]),
                after_end=sorted(q13_event8_end["end_flags"]),
                trace=list(q13_event8_end["trace"]),
            ),
        ),
        limits=dict(
            fixed_descendant_mutation_same_as_mixed25_server_proven=False,
            original_EndSetFlg_mutation_observed=False,
            original_CleanFlg_mutation_observed=False,
            actual_NOWEVENT_state_before_accept_observed=False,
            actual_ENDEVENT_state_after_accept_observed=False,
            actual_flag_persistence_verified=False,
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
        flag_mutation_crosswalk=_flag_mutation_crosswalk(q13, q26),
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