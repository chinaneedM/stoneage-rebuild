"""Consolidate coverage for the 57 ACCEPT opening inputs outside the 121 station cases.

This is a coverage ledger over existing derived receipts. Comparisons and
expectations remain distinct from direct witnesses; no new reply is inferred.
"""
from collections import Counter
import json

from tools import stoneage_quest_request_opening_outcomes as opening
from tools import stoneage_quest_request_station_outcomes as stations
from tools import stoneage_quest_request_reply_gaps as gaps
from tools import stoneage_quest_request_terminal_input_matches as terminal
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


EXPECTED_NONSTATION_INDICES = [0, 1, *range(7, 62)]
EXPECTED_STATION_INDICES = [*range(2, 7), *range(62, 178)]
TERMINAL_INDICES = (11, 32, 53, 54)


def _position_key(source, position):
    return serialize([source, position])


def _walk_source_refs(value, refs):
    if isinstance(value, dict):
        source = value.get("source")
        position = value.get("position", value.get("source_position"))
        if isinstance(source, str) and position is not None:
            refs.append(dict(source=source, position=position))
        for child in value.values():
            _walk_source_refs(child, refs)
    elif isinstance(value, list):
        for child in value:
            _walk_source_refs(child, refs)


def _witness_summary(row):
    fields = ("source", "position", "status", "replies", "stop", "debit",
              "requested", "inserted", "cleared", "trace", "trace_sha256")
    return {key: row[key] for key in fields if key in row}


def _comparison_summary(row):
    fields = ("source", "position", "source_kind", "same_script", "same_ordinal",
              "same_group", "same_header", "same_section", "same_field30",
              "reply_class", "replies", "stop", "differences", "slot_changes",
              "source_trace_sha256", "trace")
    return {key: row[key] for key in fields if key in row}


def _gap_summary(row):
    comparisons = row.get("comparisons", [])
    expectations = row.get("expectations", [])
    other = row.get("other_selections", [])
    return dict(
        comparisons=len(comparisons),
        expectations=len(expectations),
        other_selections=len(other),
        min_ordinary_fields=row.get("min_ordinary_fields"),
        comparison_rows=[_comparison_summary(item) for item in comparisons],
        expectation_rows=[_comparison_summary(item) for item in expectations],
        other_selection_rows=[_comparison_summary(item) for item in other],
    )


def report():
    all_report = opening.report()
    station_report = stations.report()
    gap_report = gaps.report()
    terminal_report = terminal.report()

    all_entries = all_report["entries"]
    station_entries = station_report["entries"]
    gap_entries = gap_report["entries"]
    require(len(all_entries) == 178, "ACCEPT opening denominator changed")
    require(len(station_entries) == 121, "station opening denominator changed")
    require([row["index"] for row in station_entries] == EXPECTED_STATION_INDICES,
            "station opening index set changed")
    station_indices = {row["index"] for row in station_entries}
    nonstation = [row for row in all_entries if row["index"] not in station_indices]
    require([row["index"] for row in nonstation] == EXPECTED_NONSTATION_INDICES
            and len(nonstation) == 57, "non-station opening complement changed")

    gaps_by_index = {row["index"]: row for row in gap_entries}
    require(len(gaps_by_index) == len(gap_entries) == 72, "reply-gap opening denominator changed")
    status_counts = Counter(row["status"] for row in nonstation)
    pending = [row for row in nonstation if row["status"] == "opening_only"]
    require(all(row["index"] in gaps_by_index for row in pending),
            "opening-only non-station input lacks reply-gap coverage")
    require(all(row["index"] not in gaps_by_index for row in nonstation if row not in pending),
            "non-pending input unexpectedly entered reply-gap opening set")
    require(set(TERMINAL_INDICES) <= {row["index"] for row in pending},
            "four terminal inputs no longer belong to the non-station pending set")
    require(terminal_report["summary"]["curated_reply_source_positions"] == 425
            and terminal_report["summary"]["direct_accept_responses"] == 0,
            "terminal source scan boundary changed")

    records = []
    all_refs = []
    ref_kinds = Counter()
    for row in nonstation:
        index = row["index"]
        witnesses = row.get("witnesses", [])
        gap = gaps_by_index.get(index)
        refs = []
        _walk_source_refs(witnesses, refs)
        if gap is not None:
            _walk_source_refs(gap, refs)
        all_refs.extend(refs)
        ref_kinds["witness"] += sum(1 for item in refs if item in [
            ref for witness in witnesses for ref in _refs_for(witness)
        ])
        record = dict(
            index=index,
            number=row["number"],
            script=row["script"],
            ordinal=row["ordinal"],
            group=row["group"],
            section=row["section"],
            header=row.get("header"),
            field30=row.get("field30"),
            before=row["before"],
            status=row["status"],
            witness_count=len(witnesses),
            witnesses=[_witness_summary(witness) for witness in witnesses],
            reply_gap_review=_gap_summary(gap) if gap is not None else None,
            source_reference_count=len(refs),
            source_references=refs,
        )
        records.append(record)

    unique_refs = {}
    for ref in all_refs:
        unique_refs.setdefault(_position_key(ref["source"], ref["position"]), ref)
    summary = dict(
        all_openings=len(all_entries),
        station_openings=len(station_entries),
        nonstation_openings=len(records),
        nonstation_indices=EXPECTED_NONSTATION_INDICES,
        nonstation_status_counts=dict(sorted(status_counts.items())),
        nonstation_opening_only=len(pending),
        nonstation_opening_only_with_reply_gap_review=sum(row["index"] in gaps_by_index for row in pending),
        nonstation_with_direct_witness=sum(bool(row.get("witnesses")) for row in nonstation),
        nonstation_without_direct_witness=sum(not row.get("witnesses") for row in nonstation),
        nonstation_service_stops=sum(row["status"] == "service_stop" for row in nonstation),
        nonstation_returned=sum(row["status"] == "returned" for row in nonstation),
        nonstation_declined=sum(row["status"] == "declined" for row in nonstation),
        reply_gap_openings_total=len(gap_entries),
        source_reference_occurrences=len(all_refs),
        unique_source_positions=len(unique_refs),
        repeated_source_position_occurrences=len(all_refs) - len(unique_refs),
        terminal_inputs_still_opening_only=list(TERMINAL_INDICES),
    )
    document = dict(
        schema="stoneage.quest.request.nonstation-opening-coverage.r1",
        sources=dict(
            opening_outcomes=all_report.get("sources"),
            station_outcomes=station_report.get("sources"),
            reply_gaps=gap_report.get("sources"),
            terminal_input_matches=terminal_report.get("sources"),
        ),
        summary=summary,
        entries=records,
        limits=dict(
            comparison_is_direct_witness=False,
            expectation_is_observation=False,
            service_stop_is_success=False,
            cross_trial_state_match_is_continuous_session=False,
            native_runtime_execution_proven=False,
            player_save_read_or_write=False,
            gameplay_enabled=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


def _refs_for(value):
    refs = []
    _walk_source_refs(value, refs)
    return refs


def verify(document=None):
    actual = report()
    if document is not None:
        require(serialize(actual) == serialize(document), "non-station coverage report drift")
    require(actual["sha256"] == digest({key: value for key, value in actual.items() if key != "sha256"}),
            "non-station coverage digest mismatch")
    return actual


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
