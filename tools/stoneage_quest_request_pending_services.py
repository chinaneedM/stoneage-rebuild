"""Compare unresolved ACCEPT openings with the archived service trials.

Keep the complete opening and trial indexes. The script join below is a
lossless first filter for identity. A stopped call never supplies a return.
"""
import argparse
from collections import defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_service_decisions as decisions
from tools import stoneage_quest_request_service_variants as variants
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

OPERATIONS = {"GetPet", "GetRandItem", "DelPet"}
SHARED = "seimu/event/event01_2"


def _owner(blocks, row):
    key = row["script"], row["ordinal"]
    block = blocks.get(key)
    require(block is not None and block["raw_type"] == "ACCEPT"
            and type(row["ordinal"]) is int and type(row["group"]) is int
            and _same(row["section"], block[decisions.SECTION]), "different ACCEPT owner")
    return block


def _catalogue(rows, blocks):
    declared = defaultdict(list)
    for (script, ordinal), block in sorted(blocks.items()):
        ops = sorted(OPERATIONS.intersection(block["source_operations"]))
        if ops:
            declared[script].append(dict(ordinal=ordinal, number=block["event_number"],
                                         kind=block["raw_type"], section=block[decisions.SECTION],
                                         operations=ops))
    targets = []
    for row in rows:
        block = _owner(blocks, row)
        require(row["status"] == "opening_only" and not row["witnesses"]
                and _same(block["event_number"], row["number"]), "unexpected pending opening")
        keys = ("index", "number", "script", "ordinal", "group", "section", "header",
                "before", "field30", "status")
        targets.append(dict(**{k: row[k] for k in keys}, station="site" in row,
                            operations=sorted(OPERATIONS.intersection(block["source_operations"]))))
    scripts = {t["script"] for t in targets}
    owners = {(t["script"], t["ordinal"]) for t in targets}
    overlap = {(t["script"], t["ordinal"]) for t in targets if t["operations"]}
    shared = scripts.intersection(declared)
    require(len(targets) == len({t["index"] for t in targets}) == 72
            and sum(t["station"] for t in targets) == 45
            and len(scripts) == 45 and len(owners) == 49, "pending opening scope")
    require(not overlap and shared == {SHARED}
            and [(b["ordinal"], b["number"], b["operations"]) for b in declared[SHARED]]
            == [(4, -1, ["GetRandItem"])], "review service declarations at pending openings")
    summary = dict(pending_inputs=len(targets), station_inputs=sum(t["station"] for t in targets),
                   pending_scripts=len(scripts), pending_sections=len(owners),
                   catalogue_sections=len(blocks), declared_sections=sum(map(len, declared.values())),
                   shared_scripts=len(shared), shared_sections=len(overlap))
    return targets, dict(declared), summary


def _trial(blocks, base, row, origin, raw, source, position, pattern=None):
    block = _owner(blocks, row)
    scans, reads = raw
    first, last = scans[0], scans[-1]
    selected = [row["ordinal"], row["group"]]
    require("post" not in row and base["service"] in block["source_operations"]
            and last[4] == base["stop"] and reads == base["reads_sha256"]
            and _same(first[3], base["header"]) and _same(last[2]["EventFile"], [row["group"]])
            and all(_same([s[1][-1], s[2]["ExChangeManEventCheck"][-1]], selected)
                    for s in (first, last)), "service selection changed")
    if pattern is not None:
        require(base["stop"] == decisions.RANDOM and not base["roster"]
                and row["scan_sha256"] == digest(raw) and _same(row["selection"], selected)
                and _same(row["cleared"], last[6]), "different variant pattern")
    # Neither service measurement supplies a field-30 override. Team inputs
    # retain the additional roster even when the five state fields coincide.
    return dict(source=source, position=position, pattern=pattern, decision_position=origin,
                script=row["script"], ordinal=row["ordinal"], group=row["group"],
                section=row["section"], number=block["event_number"], header=first[3],
                before=row["before"], field30=None, roster=base["roster"],
                control=row.get("control"), stop=last[4], cleared=last[6], trace_sha256=digest(raw))


def _trials(blocks):
    doc, rows = decisions.collect()
    controls, extra = variants.collect()
    trials, origins = [], {}
    for i, row in enumerate(rows):
        decisions.check_observation(row, position=i)
        origins[decisions._key(row)] = i
        trials.append(_trial(blocks, row, row, i, doc["trials"][i], decisions.NAME, ["trials", i]))
    for i, (row, pattern) in enumerate(zip(extra, controls["indices"], strict=True)):
        origin = origins[decisions._key(row)]
        raw = controls["patterns"][pattern]
        trials.append(_trial(blocks, rows[origin], row, origin, raw, variants.NAME,
                             ["indices", i], ["patterns", pattern]))
    distinct = {(decisions._key(r), digest(r["before"])) for r in trials}
    require(len(rows) == len(origins) == 63 and len(extra) == 111
            and len(distinct) == 169, "service input scope")
    pins = dict(decisions_blob=decisions.BLOB, variants_blob=variants.BLOB,
                decisions_sha256=doc["entries_sha256"], variants_sha256=controls["entries_sha256"])
    return trials, pins, dict(decisions=len(rows), variants=len(extra), distinct_inputs=len(distinct))


def _compare(target, trial):
    checks = {k: _same(target[k], trial[k]) for k in ("script", "ordinal", "group", "section", "header")}
    fields = zip(openings.FIELDS, [*target["before"], target["field30"]],
                 [*trial["before"], trial["field30"]], strict=True)
    checks.update({k: _same(a, b) for k, a, b in fields})
    checks["empty_roster"] = _same(trial["roster"], [])
    return dict(target_index=target["index"], source=trial["source"], position=trial["position"],
                equal=checks, exact_input=all(checks.values()))


def _join(targets, trials):
    by_script = defaultdict(list)
    for trial in trials:
        by_script[trial["script"]].append(trial)
    matches = [_compare(t, trial) for t in targets for trial in by_script[t["script"]]]
    shared = {(r["source"], tuple(r["position"])) for r in matches}
    require(len(shared) == 8 and len(matches) == 16
            and {r["target_index"] for r in matches} == {59, 60}
            and all(r["equal"]["header"] and not r["equal"]["ordinal"]
                    and not r["equal"]["section"] for r in matches), "review same-script service pairs")
    summary = dict(input_trial_pairs=len(targets)*len(trials), same_script_trials=len(shared),
                   same_script_pairs=len(matches), cross_script_pairs=len(targets)*len(trials)-len(matches),
                   wrong_section_pairs=sum(not r["equal"]["section"] for r in matches),
                   exact_input_pairs=sum(r["exact_input"] for r in matches))
    return matches, summary


@cache
def _verified():
    pending = openings.report(status="opening_only")
    catalogue = frozen_catalogue()["source_event_blocks"]
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in catalogue}
    require(len(blocks) == len(catalogue) == 1349, "duplicate or missing catalogue owner")
    targets, declared, scope = _catalogue(pending["entries"], blocks)
    trials, pins, inputs = _trials(blocks)
    matches, counts = _join(targets, trials)
    doc = dict(schema="stoneage.quest.request-pending-services.r1",
               sources=dict(catalogue_blob=CATALOGUE_BLOB, openings_sha256=pending["scope_sha256"],
                            pending_sha256=pending["sha256"], **pins),
               summary=dict(**scope, **inputs, **counts), targets=targets, declarations=declared,
               trials=trials, same_script_pairs=matches,
               limits=dict(service_return=False, comparison_is_reply=False, reward=False,
                           continuous_session=False, player_write=False, gameplay_enabled=False))
    doc["sha256"] = digest(doc)
    return serialize(doc)


def report():
    return json.loads(_verified())


def verify(document=None):
    expected = report()
    require(document is None or _same(document, expected), "pending service report drift")
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = verify()
    print(serialize(result if args.details else {k: result[k] for k in ("summary", "sha256")}))
