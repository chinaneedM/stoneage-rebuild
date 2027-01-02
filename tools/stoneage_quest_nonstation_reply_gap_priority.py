"""Prioritize independent observations for the 27 still-unresolved non-station openings.

One-field differences are input-design hints from separate trials, not witnesses.
Expectations and nonmatching selections remain separate and are never promoted.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json

from tools import stoneage_quest_nonstation_opening_coverage as coverage
from tools import stoneage_quest_nonstation_request_accept_semantics_crosswalk as semantics
from tools import stoneage_quest_request_reply_sources as reply_sources
from tools import stoneage_quest_request_reply_gaps as reply_gaps
from tools import stoneage_quest_request_index as request_index
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_exchange_audit import git_blob, require

ROOT = Path(__file__).resolve().parents[1]
PENDING_PATH = ROOT / "research/recovered/STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json"
PENDING_BLOB = "37a1d5fa947515336e22eae2d602496103cd465e"
INTEGRATION112_PATH = ROOT / "research/recovered/STONEAGE-INTEGRATION112-FOOTPRINT-NPC-EVENT13-SOURCE-R1.json"
INTEGRATION112_BLOB = "a5c8096276bdd9b6c1a40a81f85684bc5458952d"

PREDICATE_TARGETS = {
    8: dict(script="giiru/event/garunaev3", ordinal=4, condition="NOWEV=23&ITEM=2414",
            source_sha256="538e5a28e4e5e72f9af133a0e60a8cacc4569db0f18601694b72d73ef06005c2",
            family_path="research/recovered/STONEAGE-QUEST11-TWO-TRIBES-ORIGINAL-SOURCE-R1.json",
            family_blob="d1248d3a1976332f57eab46d7a09d854075c3805",
            candidate_source="STONEAGE-QUEST-REQUEST-GARUNA-20261225.json",
            candidate_blob="a08fa4790fb7e53696fd090f49df26db59409972",
            positions=[["observations", "routes", "23-25", 1],
                       ["observations", "routes", "23-26", 1]],
            ignored_fields=["level"]),
    10: dict(script="giiru/event/garunaev6", ordinal=6, condition="NOWEV=24&ITEM=2414",
             source_sha256="7e65595abe618ab67d2d2d444b6f3aeeadbe79a7b015efdb40f1b3865e04a45f",
             family_path="research/recovered/STONEAGE-QUEST11-TWO-TRIBES-ORIGINAL-SOURCE-R1.json",
             family_blob="d1248d3a1976332f57eab46d7a09d854075c3805",
             candidate_source="STONEAGE-QUEST-REQUEST-GARUNA-20261225.json",
             candidate_blob="a08fa4790fb7e53696fd090f49df26db59409972",
             positions=[["observations", "routes", "24-25", 1],
                        ["observations", "routes", "24-26", 1]],
             ignored_fields=["level"]),
    11: dict(script="giiru/event/giruev2_1", ordinal=1, condition="ITEM=2533&ENDEV!=27",
             source_sha256="e18cbf24d2f067bdcf6d797756e14c4b24d11f19b9698b5fc75e0f9405a86557",
             family_path="research/recovered/STONEAGE-QUEST12-MINING-COMPETITION-ORIGINAL-SOURCE-R1.json",
             family_blob="95631cbaeea40260bfc14f7c37039950b495e000",
             candidate_source="STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json",
             candidate_blob="9b4dec5b3305d00cc4b00262cd0fdb0ae8475346",
             positions=[["observations", "finish27", 0]],
             ignored_fields=["level"]),
    12: dict(script="giiru/event/giruev2_2", ordinal=3, condition="NOWEV=27&ITEM=2534",
             source_sha256="1e476a4d62e216fd891c527e1564dd70ad4e846f11c54a308f6f04381daf746f",
             family_path="research/recovered/STONEAGE-QUEST12-MINING-COMPETITION-ORIGINAL-SOURCE-R1.json",
             family_blob="95631cbaeea40260bfc14f7c37039950b495e000",
             candidate_source="STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json",
             candidate_blob="9b4dec5b3305d00cc4b00262cd0fdb0ae8475346",
             positions=[["observations", "exchange27", 1]],
             ignored_fields=["level"]),
    47: dict(script="sainasu/event/event02_1", ordinal=1, condition="NOWEV=2&ITEM=2415",
             source_sha256="6f4d04e6be5c34ce989bb4cba8adb1e87ef7d852835583adeaf569cc8ec6c49c",
             family_path="research/recovered/STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json",
             family_blob="c106547ab9228c9505d84f69d8198743a6c2c17c",
             candidate_source="STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json",
             candidate_blob="121965f3fd5809768e6d864d2a801220d6ecf303",
             positions=[["observations", "2", "routes", "1", 1],
                        ["observations", "2", "routes", "8", 1],
                        ["observations", "cross", "1-2", "rows", 1]],
             ignored_fields=["field30"]),
    57: dict(script="sainasu/event/event13_1", ordinal=0,
             condition="NOWEV=13&ITEM=2428&ITEM=2429&ITEM=2430",
             source_sha256="b876eb2967a97eaf82e68570c36aee123161febe31a45d7e65c28be9d205dd6b",
             family_path="research/recovered/STONEAGE-INTEGRATION112-FOOTPRINT-NPC-EVENT13-SOURCE-R1.json",
             family_blob=INTEGRATION112_BLOB,
             candidate_source="STONEAGE-QUEST-REQUEST-COLLECTIONS-20261226.json",
             candidate_blob="252243245f39e07a74147cf7f4c25893dc1d11d5",
             positions=[["observations", "13", "matrix", "14"]],
             ignored_fields=["level"]),
    58: dict(script="sainasu/event/genou_1", ordinal=0,
             condition="LV>0&ENDEV=41&ENDEV=4&ITEM=2736&NOWEV=42",
             source_sha256="9b7c56bae69b7c4a4d6d000e838fa91e314ae00e0ce256acd37717b1cccb40d0",
             family_path="research/recovered/STONEAGE-INTEGRATION65-GENOU-THREE-SCRIPTS-25-ITEMS-18-TW1-CANDIDATES-R1.json",
             family_blob="6676bc788f897bfa42f6ad67220e700f4d106db5",
             candidate_source="STONEAGE-QUEST-REQUEST-ROUTES-20261225.json",
             candidate_blob="01aeb848b56b142939fc02d162d55a66425a5bf8",
             positions=[["observation", "interlock", "main", 3]],
             ignored_fields=["field17"]),
}

STATE_FIELD_BY_TOKEN = {
    "ITEM": "slots", "LV": "level", "ENDEV": "end",
    "NOWEV": "now", "SP": "field30", "PET": "pets",
}
STATE_INDEX = {"slots": 0, "now": 1, "end": 2, "level": 3, "field17": 4}


def _compact(row):
    keys = ("source", "position", "differences", "slot_changes", "replies",
            "stop", "same_header", "trace")
    return {key: row[key] for key in keys if key in row}


def _predicate_term_matches(term, state, field30):
    field, op, value, upper, quantity = term
    require(upper is None and quantity is None,
            "predicate-equivalence candidate has unsupported range or quantity syntax")
    if field == "LV":
        actual = state[3]
        operators = {
            "=": lambda a, b: a == b, "!=": lambda a, b: a != b,
            ">": lambda a, b: a > b, "<": lambda a, b: a < b,
            ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b,
        }
        require(op in operators, "unsupported LV predicate operator")
        return operators[op](actual, value)
    if field == "ITEM":
        present = any(len(row) >= 2 and row[1] == value for row in state[0])
    elif field == "NOWEV":
        present = value in state[1]
    elif field == "ENDEV":
        present = value in state[2]
    elif field == "SP":
        present = field30 is not None and bool(field30 & (1 << value))
    else:
        raise AssertionError("unsupported predicate field: " + str(field))
    require(op in ("=", "!="), "unsupported flag/item predicate operator")
    return present if op == "=" else not present


def _predicate_matches(group, state, field30):
    return all(_predicate_term_matches(term, state, field30) for term in group)


def _candidate_state(before, field30, differences):
    state = json.loads(json.dumps(before))
    candidate_field30 = field30
    for key, value in differences.items():
        if key == "field30":
            candidate_field30 = value
        elif key in STATE_INDEX:
            state[STATE_INDEX[key]] = value
        else:
            raise AssertionError("unsupported compared state field: " + str(key))
    return state, candidate_field30


def _predicate_equivalent_controlled_replays(base, crosswalk):
    pending_raw = PENDING_PATH.read_bytes()
    require(git_blob(pending_raw) == PENDING_BLOB,
            "active pending-target denominator or source states changed")
    pending_doc = json.loads(pending_raw.decode("utf-8"))
    active_indices = {row["index"] for row in pending_doc["targets"]}
    require(len(active_indices) == 23, "active source-target queue size changed")

    base_by_index = {row["index"]: row for row in base["entries"]}
    cross_by_index = {row["opening_index"]: row for row in crosswalk["entries"]}
    source_blobs = {
        module.NAME: module.BLOB
        for module in vars(reply_sources).values()
        if getattr(module, "NAME", None) and getattr(module, "BLOB", None)
    }
    family_cache = {}
    grouped_rows = []
    expected_indices = sorted(PREDICATE_TARGETS)

    for index in expected_indices:
        pin = PREDICATE_TARGETS[index]
        target = base_by_index[index]
        source = cross_by_index[index]
        require(target["script"] == pin["script"]
                and target["ordinal"] == pin["ordinal"]
                and source["script"] == pin["script"]
                and source["ordinal"] == pin["ordinal"]
                and source["section_sha256"] == target["section"],
                "predicate candidate source section binding changed")
        require(source["source_file_sha256"] == pin["source_sha256"],
                "predicate candidate source file SHA changed")

        family_raw = family_cache.get(pin["family_path"])
        if family_raw is None:
            family_raw = (ROOT / pin["family_path"]).read_bytes()
            require(git_blob(family_raw) == pin["family_blob"],
                    "predicate candidate family report blob changed")
            family_cache[pin["family_path"]] = family_raw
        family_text = family_raw.decode("utf-8")
        require(pin["script"] in family_text and pin["condition"] in family_text
                and pin["source_sha256"] in family_text,
                "pinned family report no longer contains the target script/condition/source")

        if index == 57:
            require(git_blob(INTEGRATION112_PATH.read_bytes()) == INTEGRATION112_BLOB,
                    "QUEST13 event13 family report changed")
            family_doc = json.loads(INTEGRATION112_PATH.read_text("utf-8"))
            event13 = family_doc["same_preserved_source_event13"]
            require(event13["original_event13_script"] == pin["script"]
                    and event13["original_event13_source_sha256"] == pin["source_sha256"]
                    and event13["original_ACCEPT_condition"] == pin["condition"],
                    "QUEST13 ACCEPT condition/source bridge changed")
            condition_status = "family_report_literal_hash_bound"
        elif index in (11, 58):
            # These two earlier source-family reports preserve the exact raw
            # condition literal and script SHA, while the broad condition ledger
            # does not carry an extracted expression for these sections.
            require(pin["condition"] in family_text
                    and pin["script"] in family_text
                    and pin["source_sha256"] in family_text,
                    "terminal/GENOU family report does not bind the raw ACCEPT condition")
            condition_status = "family_report_literal_hash_bound"
        else:
            require(source["accept_condition_source_status"] == "extracted_and_hash_bound",
                    "predicate candidate ACCEPT condition is not hash-bound for opening " + str(index))
            condition_status = source["accept_condition_source_status"]

        condition_hash = sha256(pin["condition"].encode("utf-8")).hexdigest()
        groups = request_index._terms(pin["condition"])
        require(groups and condition_hash == source.get("condition_sha256", condition_hash),
                "predicate candidate condition digest or parser result changed")
        group_index = target["group"] - 1
        require(0 <= group_index < len(groups), "predicate candidate OR group is unavailable")
        selected_group = groups[group_index]
        condition_tokens = sorted({term[0] for term in selected_group})
        predicate_state_fields = {
            STATE_FIELD_BY_TOKEN[token] for token in condition_tokens
        }

        expected_source_positions = {tuple(position) for position in pin["positions"]}
        matched = []
        samples = {}
        for sample in reply_sources.observations():
            sample_path, module, position, before, field30, observation, label = sample
            key = (sample_path, tuple(position))
            if key in samples:
                raise AssertionError("duplicate exact reply source position")
            samples[key] = sample
        for position in pin["positions"]:
            sample = samples.get((pin["script"], tuple(position)))
            require(sample is not None, "pinned controlled reply source position is absent for opening " + str(index) + ": " + repr(position))
            sample_path, module, source_position, before, field30, observation, label = sample
            require(observation.get("stop") == "return" and observation.get("replies"),
                    "predicate candidate is not a returned controlled response")
            require(observation.get("selected")
                    and observation["selected"][0] == [pin["ordinal"], target["group"]],
                    "predicate candidate selected a different ACCEPT branch")
            require(reply_gaps._header(observation) == target["header"],
                    "predicate candidate message header differs from the target opening")
            loaded = {}
            ref = reply_gaps._locate(loaded, module, source_position, observation)
            diff = reply_gaps._difference(target, before, field30)
            differences = diff["differences"]
            require(set(differences) == set(pin["ignored_fields"]),
                    "predicate candidate changed an unapproved input field")
            comparison_state, comparison_field30 = _candidate_state(
                target["before"], target["field30"], differences
            )
            target_true = _predicate_matches(selected_group, target["before"], target["field30"])
            comparison_true = _predicate_matches(selected_group, comparison_state, comparison_field30)
            require(target_true and comparison_true,
                    "target and controlled response do not both satisfy the selected ACCEPT predicate")
            matched.append(dict(
                source=ref["source"], source_blob=ref["blob"],
                position=source_position, trace=ref["trace"],
                differences=differences, replies=observation["replies"], stop=observation["stop"],
                target_predicate_true=target_true,
                comparison_predicate_true=comparison_true,
            ))

        require(len(matched) == len(expected_source_positions),
                "predicate-equivalent controlled response position count changed")
        actual_source_positions = {tuple(row["position"]) for row in matched}
        require(actual_source_positions == expected_source_positions,
                "predicate-equivalent response source positions changed")
        require(all(row["source"] == pin["candidate_source"]
                    and row["source_blob"] == pin["candidate_blob"]
                    for row in matched),
                "predicate-equivalent response source/blob changed")

        grouped = {}
        for row in matched:
            key = (row["source"], row["trace"])
            item = grouped.setdefault(key, dict(
                source=row["source"], source_blob=row["source_blob"],
                trace=row["trace"], observations=[]
            ))
            item["observations"].append(dict(
                position=row["position"], differences=row["differences"],
                replies=row["replies"], stop=row["stop"],
                target_predicate_true=row["target_predicate_true"],
                comparison_predicate_true=row["comparison_predicate_true"],
            ))
        require(len(grouped) == 1,
                "one opening unexpectedly spans multiple distinct controlled response traces")
        grouped_items = list(grouped.values())
        grouped_items[0]["observations"].sort(key=lambda row: json.dumps(row["position"]))
        grouped_rows.append(dict(
            index=index, number=target["number"], script=pin["script"],
            ordinal=pin["ordinal"], group=target["group"],
            active_source_target=index in active_indices,
            status=target["status"],
            source_status=target["status"],
            source_file_sha256=source["source_file_sha256"],
            section_sha256=source["section_sha256"],
            condition=pin["condition"], condition_sha256=condition_hash,
            condition_source_status=condition_status,
            condition_fields=condition_tokens,
            predicate_state_fields=sorted(predicate_state_fields),
            ignored_difference_fields=pin["ignored_fields"],
            target_predicate_true=_predicate_matches(selected_group, target["before"], target["field30"]),
            exact_full_state_match=False,
            controlled_response_traces=grouped_items,
            direct_reply_witnesses=target["witness_count"],
            task_completion_proven=False,
        ))

    active_count = sum(row["active_source_target"] for row in grouped_rows)
    terminal_count = len(grouped_rows) - active_count
    position_count = sum(
        len(trace["observations"])
        for row in grouped_rows for trace in row["controlled_response_traces"]
    )
    trace_count = sum(len(row["controlled_response_traces"]) for row in grouped_rows)
    require(expected_indices == [8, 10, 11, 12, 47, 57, 58]
            and active_count == 6 and terminal_count == 1
            and trace_count == 7 and position_count == 11,
            "predicate-equivalent controlled response census changed")
    return dict(
        summary=dict(
            predicate_equivalent_openings=len(grouped_rows),
            active_source_queue_openings=active_count,
            previously_terminal_audited_openings=terminal_count,
            unique_controlled_response_traces=trace_count,
            source_positions=position_count,
            direct_reply_witnesses=0,
        ),
        entries=grouped_rows,
        limits=dict(
            predicate_equivalent_controlled_response_is_direct_reply_witness=False,
            predicate_equivalent_controlled_response_is_historical_player_observation=False,
            predicate_equivalent_controlled_response_is_live_server_result=False,
            predicate_equivalent_controlled_response_proves_task_completion=False,
            opening_status_changed=False,
        ),
    )


def report():
    base = coverage.verify()
    pending = [row for row in base["entries"] if row["status"] == "opening_only"]
    require(len(pending) == 27 and all(row["witness_count"] == 0 for row in pending),
            "pending non-station denominator or witness boundary changed")
    predicate_crosswalk = semantics.report()
    predicate_equivalent = _predicate_equivalent_controlled_replays(base, predicate_crosswalk)
    rows = []
    for entry in pending:
        gap = entry["reply_gap_review"]
        require(gap is not None, "pending opening lost its reply-gap review")
        minimum = gap["min_ordinary_fields"]
        comparisons = gap["comparison_rows"]
        nearest = ([row for row in comparisons
                    if len(row.get("differences", {})) == minimum]
                   if minimum is not None else [])
        other = gap["other_selection_rows"]
        expectations = gap["expectation_rows"]
        if minimum == 1:
            priority = "one_top_level_input_field_difference"
        elif minimum is not None:
            priority = "multiple_top_level_input_field_differences"
        elif other:
            priority = "nonmatching_selections_only"
        elif comparisons:
            priority = "no_ordinary_comparison"
        else:
            priority = "no_comparison"
        rows.append(dict(
            index=entry["index"], number=entry["number"], script=entry["script"],
            ordinal=entry["ordinal"], group=entry["group"],
            section_sha256=entry["section"], priority=priority,
            min_ordinary_fields=minimum,
            comparison_count=len(comparisons),
            nearest_comparisons=[_compact(row) for row in nearest],
            expectation_count=len(expectations),
            expectations=[_compact(row) for row in expectations],
            other_selection_count=len(other),
            other_selections=[_compact(row) for row in other],
            direct_reply_witnesses=entry["witness_count"],
            status="opening_only",
        ))
    by_min = Counter(str(row["min_ordinary_fields"])
                     if row["min_ordinary_fields"] is not None else "none"
                     for row in rows)
    one_field = [row["index"] for row in rows if row["min_ordinary_fields"] == 1]
    other_only = [row["index"] for row in rows
                  if row["min_ordinary_fields"] is None and row["other_selection_count"]]
    expectation_inputs = [row["index"] for row in rows if row["expectation_count"]]
    require(by_min == {"1": 16, "2": 1, "3": 3, "4": 1, "5": 2, "none": 4}
            and one_field == [8, 10, 11, 12, 24, 32, 36, 38, 39, 40, 41, 47, 57, 58, 59, 60]
            and other_only == [31, 37, 53, 54]
            and expectation_inputs == [47],
            "reply-gap priority distribution changed")
    document = dict(
        schema="stoneage.quest.nonstation.reply-gap-priority.r1",
        source_coverage_sha256=base["sha256"],
        summary=dict(
            pending_openings=len(rows), min_ordinary_field_distribution=dict(sorted(by_min.items())),
            one_top_level_field_inputs=one_field,
            nonmatching_selection_only_inputs=other_only,
            expectation_inputs=expectation_inputs,
            total_expectations=sum(row["expectation_count"] for row in rows),
            direct_reply_witnesses=0,
            predicate_equivalent_openings=predicate_equivalent["summary"]["predicate_equivalent_openings"],
            active_predicate_equivalent_openings=predicate_equivalent["summary"]["active_source_queue_openings"],
            terminal_predicate_equivalent_openings=predicate_equivalent["summary"]["previously_terminal_audited_openings"],
            predicate_equivalent_controlled_response_traces=predicate_equivalent["summary"]["unique_controlled_response_traces"],
            predicate_equivalent_source_positions=predicate_equivalent["summary"]["source_positions"],
        ),
        entries=rows,
        predicate_equivalent_controlled_replays=predicate_equivalent,
        limits=dict(
            comparison_is_direct_witness=False,
            expectation_is_observation=False,
            nonmatching_selection_is_target_reply=False,
            one_top_level_field_difference_is_completion=False,
            cross_trial_state_match_is_continuous_session=False,
            native_runtime_execution_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
            predicate_equivalent_controlled_response_is_direct_reply_witness=False,
            predicate_equivalent_controlled_response_is_historical_player_observation=False,
            predicate_equivalent_controlled_response_is_live_server_result=False,
            predicate_equivalent_controlled_response_proves_task_completion=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, indent=2))
