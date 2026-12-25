"""Bind the 21 debit conflicts to existing original window observations.

Each chosen bag preserves the observed input order, one handle per slot.
Selection is restricted to unchanged, uninjected inputs. An AcceptDel return
of one can coexist with an incomplete grant. No modified script, emulated
routine, character, save or original parameter file is needed here.
"""
from collections import Counter, defaultdict
from dataclasses import asdict
import json

from tools import stoneage_quest_exchange_handoff as handoff
from tools import stoneage_quest_exchange_remaining as remaining
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_comparison import PATHS
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_quest_exchange_reconcile import CONFLICT
from tools.stoneage_quest_exchange_remaining_sources import HANDOFF_BLOB
from tools.stoneage_quest_exchange_sites import BOUNDARIES, PINS, WINDOWS, _load, audit_sites


def _key(row):
    return row["path"], row["ordinal"]


def _targets(catalogue):
    rows = {_key(r): r for r in catalogue["rows"]}
    require(len(rows) == len(catalogue["rows"]) == 51 and catalogue["counts"] ==
            Counter(r["decision"] for r in rows.values()), "current section catalogue")
    chosen = {k: r for k, r in sorted(rows.items()) if r["decision"] == CONFLICT}
    require(Counter(r["evidence"] for r in chosen.values()) ==
            {"site_checks": 13, "handoff": 5, "remaining": 3}, "debit evidence coverage")
    return chosen


def _observation(ids, branch, tag, row, trace):
    require(row["outer"] == 1 and row["grant"] in (0, 1) and not row["cleared"]
            and row["requested"], "missing accepted debit conflict")
    return dict(ids=list(ids), branch=branch, tag=tag, accepted=True, trace_sha256=trace,
                cleared=list(row["cleared"]), requested=list(row["requested"]),
                inserted=list(row["inserted"]), grant=row["grant"], outer=row["outer"])


def _outcomes(targets):
    windows = _load(WINDOWS)
    digests = {PATHS[o["group"]][o["script_index"]]: o["trace_sha256"] for o in windows["observations"]}
    groups = defaultdict(list)
    for (path, ids), outcome in load_outcomes().items():
        key = path, outcome.ordinal
        if key not in targets:
            continue
        require(targets[key]["evidence"] == "site_checks" and outcome.kind == "accepted",
                "non-accepting original window")
        groups[key].append((ids, outcome))
    observations = {}
    for key, group in groups.items():
        ids, row = min(group, key=lambda pair: len(pair[0]))
        observations[key] = _observation(ids, row.branch, None, asdict(row), digests[key[0]])
    return observations


def _handoff(report, targets):
    require(report["sources"]["prior_blob"] == SITE_BLOB and report["columns"] == handoff.COLUMNS,
            "handoff source identity")
    records = {_key(r): r for r in report["windows"]}
    result = {}
    for case in handoff.cases():
        key = case.path, case.ordinal
        record = records[key]
        require(targets[key]["evidence"] == "handoff" and record["section_sha256"] ==
                targets[key]["section_sha256"] == case.section_sha, "handoff section")
        # Preserve the input permutation in the original baseline. In Q11
        # and Q28 this is different from the order of the predicate terms.
        tag, ids, change, failure = next(handoff.vectors(case))
        raw, = [r for r in record["original"] if r[0] == tag]
        row = handoff._fields(raw)
        require(tag == "baseline" and change is failure is None
                and raw == handoff._row(tag, record["baseline"])
                and row["scans"][0] == row["scans"][-1] == case.ordinal
                and row["deletion_flags"] == [0] and row["stop"] == "return"
                and record["original_sha256"] != record["control_sha256"], "handoff baseline")
        check = handoff.check_scans(record["baseline"]["phases"][-1], 2)
        require(check == [case.ordinal, 1], "handoff branch")
        result[key] = _observation(ids, check[1], tag, row, record["original_sha256"])
    return result


def _remaining(report, targets):
    require(report["previous_blob"] == HANDOFF_BLOB and report["carrier_sha256"] == CARRIER
            and report["columns"] == remaining.COLUMNS, "remaining source identity")
    window, = [w for w in report["windows"] if w["path"] == remaining.MULTI]
    result = {}
    for vector, raw in zip(remaining.vectors(window["path"]), window["rows"], strict=True):
        row = remaining._fields(raw)
        require(vector.tag == row["tag"], "remaining input order")
        if vector.failure or vector.changed is not None or len(vector.ids) != 1:
            continue
        ordinal, branch = row["selection"][0]
        key = window["path"], ordinal
        require(key not in result and targets[key]["evidence"] == "remaining"
                and row["selection"] == [[ordinal, branch]] * 3 and row["masks"] == [12, 1]
                and row["stop"] == "return" and row["check"] == 1, "multi-reward selection")
        result[key] = _observation(vector.ids, branch, vector.tag, row, window["trace_sha256"])
    return result


def _check_operands(section, observed):
    # Every alternative in this subset is positive. Preserve the original
    # branch order, including Q08's unsorted thresholds and Q17's conjunction.
    groups = defaultdict(dict)
    for branch, item, quantity, negated in section["predicate_ITEM"]:
        require(not negated and item not in groups[branch], "unexpected predicate")
        groups[branch][item] = quantity or 1
    bag = Counter(observed["ids"])
    hits = [i for i, needs in groups.items() if Counter(needs) <= bag]
    require(hits and hits[0] == observed["branch"] and bag == groups[hits[0]]
            and len(observed["ids"]) == min(sum(g.values()) for g in groups.values()),
            "nonminimal or different condition branch")
    debit = dict(section["DelItem"])
    require(len(debit) == len(section["DelItem"]) and all(n and bag[k] == n for k, n in debit.items()),
            "explicit debit mismatch")
    # Check the recorded prefix only. Three Q08 bags leave room for one
    # award. Their second request failed and the remaining two never ran.
    award = [n for n, q in section["GetItem"] for _ in range(q or 1)]
    inserted = observed["inserted"]
    count = len(inserted)
    failed = observed["grant"] == 0
    start = 5 + len(observed["ids"])
    require(observed["accepted"] and observed["outer"] == 1 and not observed["cleared"]
            and count == min(20 - start, len(award)) and failed == (count < len(award))
            and inserted == list(range(start, start + count))
            and observed["requested"] == award[:count + int(failed)], "recorded award prefix")
    return sorted(bag.keys() - debit.keys())


def source_report():
    targets = _targets(remaining.catalogue())
    first = _load(SITE_RECEIPT, SITE_BLOB)
    before = {_key(r): r for r in first["matrix"]["rows"]}
    fields = {tuple(r["key"]): r for r in first["create_fields"]}
    sites = audit_sites()
    inputs = _load(BOUNDARIES)["inputs"]
    require(inputs["carrier_sha256"] == first["carrier_sha256"] == CARRIER, "source carrier")
    sources = {(f["sha256"], s["ordinal"]): s for f in inputs["files"] for s in f["sections"]}
    catalogue = frozen_catalogue()
    scripts = {r["path"]: r["original_sha256"] for r in catalogue["source_scripts"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue["source_event_blocks"]}
    observations = _outcomes(targets)
    observations.update(_handoff(handoff.load_report(), targets))
    observations.update(_remaining(remaining.load_report(), targets))
    require(observations.keys() == targets.keys(), "original window coverage")
    records = []
    for key, target in targets.items():
        path, ordinal = key
        old, block = before[key], blocks[key]
        section = sources[scripts[path], ordinal]
        require(block["source_file_sha"] == scripts[path] and target["section_sha256"] ==
                old["section_sha256"] == section["section_sha256"] ==
                block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                and old["prior"] == section["prior"]
                and not section["extra_fields"] and not section["extra_condition_keys"],
                "source section identity")
        require(target["sites"] == old["sites"] == [list(s.key) for s in sites[key]] and sites[key],
                "configuration identity")
        positions = []
        for site in sites[key]:
            ref = fields[site.key]
            require(ref["file_sha256"] == site.file_sha and ref["block_sha256"] == site.block_sha
                    and ref["population_cap"] == 1 and ref["time"] == 0, "fixed configuration")
            positions.append(dict(ref, floor=site.floor, x=site.x, y=site.y, graphic=site.graphic))
        baseline = observations[key]
        only = _check_operands(section, baseline)
        records.append(dict(section, path=path, script_sha256=scripts[path],
                            condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"],
                            condition_keywords=block["condition_keywords"], condition_only=only,
                            evidence=target["evidence"], decision=target["decision"], sites=positions,
                            **baseline))
    summary = dict(sections=len(records), scripts=len({r["path"] for r in records}),
                   evidence=dict(Counter(r["evidence"] for r in records)),
                   fixed_sites=len({tuple(s["key"]) for r in records for s in r["sites"]}),
                   section_site_pairs=sum(len(r["sites"]) for r in records),
                   accepted=sum(r["accepted"] for r in records),
                   conditions_only=sum(bool(r["condition_only"]) for r in records),
                   partial_grants=sum(r["grant"] == 0 and bool(r["inserted"]) for r in records),
                   requested=sum(len(r["requested"]) for r in records),
                   inserted=sum(len(r["inserted"]) for r in records))
    return dict(schema="stoneage.quest.exchange.debit-sources.r1", carrier_sha256=CARRIER,
                prior_blob=remaining.BLOB, handoff_blob=HANDOFF_BLOB, site_blob=SITE_BLOB,
                windows_blob=PINS[WINDOWS], boundaries_blob=PINS[BOUNDARIES],
                operand_columns=inputs["operand_columns"], sections=records, summary=summary,
                limits=dict(modified_parameters_included=False, general_debit_rule=False,
                            native_inventory_verified=False, live_presence_verified=False,
                            condition_only_retention_rule=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(source_report(), sort_keys=True, indent=1))
