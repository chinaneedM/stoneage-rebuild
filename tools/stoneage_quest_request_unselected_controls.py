"""Compare unselected REQUEST contrasts with independent numeric observations.

An unchanged snapshot at _rand is a stop. Only the empty return supplies a
returned actor. Keep different roster and field-30 controls separate.
"""
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_cleanup_revisit as revisit
from tools import stoneage_quest_request_condition_inversions as controls
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_opening_outcomes as samples
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_uncertain as mail
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize


def _starts():
    """Resolve input from the trial declaration, never from a stop snapshot."""
    for src in (samples.first, jaruga, samples.sink, samples.station.stations, ruri, quartet):
        for tag, site, state, *_ in src.controls():
            yield src, ["observations", "controls", tag], src.PATHS[site], state, None
    for src in (quiz, mail):
        for tag, path, state, *_ in src.controls():
            yield src, ["observations", "controls", tag], path, state, None
    branch = samples.branches
    for n in (2, 6, 17):
        for tag, site, state, bits, _ in branch.controls(n):
            if n == 2 and not tag.startswith("low_"):
                continue
            yield branch, ["observations", str(n), "controls", tag], branch.PATHS[site], state, bits
    for tag, state, order, *_ in samples.divergent.cases():
        yield samples.divergent, ["observations", tag, 0], samples.divergent.PATHS[order[0]], state, None
    for tag, path, state, *_ in samples.poru.controls(63):
        yield samples.poru, ["observations", "63", "controls", tag], path, state, None
    for tag, state, _ in samples.materials.controls(13):
        yield samples.materials, ["observations", "13", "controls", tag], samples.materials.PATHS[13], state, None
    for n, level, end, *_ in roster.CASES:
        yield roster, ["observations", str(n), "low"], roster.MAIN, Start(end=end, level=level-1), None
    for n in (23, 24):
        for case in samples.sequence.origin.checks(n):
            pos = ["observation", "origin", "results", str(n), "controls", case.tag]
            yield samples.sequence, pos, case.path, case.start, None
    singles = (run[0] for run in samples.routes.interlock.checks() if len(run) == 1)
    for src, prefix, cases in ((samples.chain, [], samples.probe.checks()),
                               (samples.routes, ["transfer"], samples.routes.transfer.checks()),
                               (samples.routes, ["interlock"], singles),
                               (samples.sequence, ["entrance"], samples.entrance.controls())):
        for case in cases:
            yield src, ["observation", *prefix, "controls", case.tag], case.path, case.start, None


def _ref(src, position, raw, kind, script, before, stop, field=None, **detail):
    return dict(source=src.NAME, blob=src.BLOB, position=position, trace=digest(raw), kind=kind,
                script=script, before=before, field30=field, stop=stop, **detail)


def _direct(wanted, load):
    for src, pos, path, state, field in _starts():
        before = _post(state)
        if (path, serialize(before)) not in wanted:
            continue
        raw = _at(load(src.NAME, src.BLOB), pos)
        require(_same(raw["selected"], [[-1, -1]]) and _same(raw["post"], before)
                and all(_same(raw[k], []) for k in ("headers", "replies", "changes", "requested",
                                                   "inserted", "cleared"))
                and raw["stop"] == ("return" if src is ruri else "_rand"), "changed compact control")
        yield _ref(src, pos, raw, "compact", path, before, raw["stop"], field)
    branch = samples.branches
    matrix = load(branch.NAME, branch.BLOB)["observations"]["2"]["matrix"]
    for i, site in enumerate((21, 22)):
        for bits in branch.FIELD30:
            pos = ["observations", "2", "matrix", str(bits), i]
            raw = matrix[str(bits)][i]
            selected, header, stop, read = raw
            require(read is True and (_same(raw, [[-1, -1], None, "_rand", True])
                    or (_same(header, [0, 12, 234]) and stop == "return" and
                        any(_same(selected, [2, g]) for g in (1, 2)))), "different field-30 scan")
            yield _ref(branch, pos, raw, "matrix", branch.PATHS[site], _post(Start()), stop,
                       bits, field30_read=read, selected=selected, header=header)


def _scan(script, checks, results, ordinals):
    require(_same(checks, ordinals[script]) and _same(results, [-1]*len(checks)) and checks,
            "different checked sections or selected group")


def _flags(wanted, ordinals):
    doc, refs = flags.collect(), flags._targets()
    require(digest(list(refs)) == doc["keys_sha256"], "different message control order")
    trials = flags._cases(refs, doc["inputs"])
    for i, (((path, ordinal), case, actor, party), raw) in enumerate(zip(trials, doc["observations"], strict=True)):
        before = _post(actor)
        if (path, serialize(before)) not in wanted:
            continue
        _scan(path, raw["checks"], raw["groups"], ordinals)
        require(case == "inactive" and _same(raw["selected"], [-1, -1]) and raw["stop"] == "_rand"
                and raw["header"] is None and _same(raw["post"], before) and _same(raw["roster_reads"], 0)
                and all(_same(raw[k], []) for k in ("ops", "requested", "inserted")), "changed flag control")
        for kind, number, value in raw["reads"]:
            require(kind in ("now", "end") and type(number) is int
                    and _same(value, int(number in before[1 if kind == "now" else 2])), "wrong flag read")
        yield _ref(flags, ["observations", i], raw, "flag_scan", path, before, "_rand",
                   control_ordinal=ordinal, roster=party, roster_reads=raw["roster_reads"],
                   checks=raw["checks"], groups=raw["groups"], reads=raw["reads"])


def _reopened(ordinals):
    # The fresh observation belongs only to the last step of its own trial.
    doc, entries = revisit.collect()
    for i, (entry, runs) in enumerate(zip(entries, doc["trials"], strict=True)):
        if entry["flag"] != 19 or entry["guarded"]:
            continue
        path = entry["script"]
        for j, (mode, run) in enumerate(zip(doc["modes"], runs, strict=True)):
            outcome = entry["outcomes"][mode]
            if not outcome["stored"]:
                continue
            before, raw = run[2][-1], run[3]
            _scan(path, raw[1], raw[2], ordinals)
            require(outcome["sequence_sha256"] == digest(run) and entry["field30"] is None
                    and _same(run[2], [1, [], [], None, "return", [], before])
                    and _same(before, outcome["after"])
                    and _same(raw, [None, raw[1], raw[2], None, "_rand", [], before]),
                    "different reopened control")
            yield _ref(revisit, ["trials", i, j, 3], raw, "reopened", path, before, "_rand",
                       mode=mode, previous=["trials", i, j, 2], sequence_sha256=digest(run),
                       checks=raw[1], groups=raw[2])


def _repeat():
    src = controls.conditions
    path = src.BAIT.rsplit("#", 1)[0]
    doc = src.load_report()
    inputs = [_post(state) for state in src.visits()]
    require(digest(inputs) == doc["repeat_inputs"], "different repeat inputs")
    raw = doc["repeat_openings"][0]
    require(_same(raw, [[-1, -1], "_rand", None, False, None]), "different repeat stop")
    return _ref(src, ["repeat_openings", 0], raw, "repeat", path, inputs[0], "_rand", field30_read=False)


def _category(row, witness):
    require(row["script"] == witness["script"] and _same(row["before"], witness["before"])
            and _same(row["selected"], [-1, -1])
            and row["header"] is row["target"] is row["early_change"] is None, "wrong stop or actor")
    require(type(row["field30"]) is int and
            (row["field30"] in samples.branches.FIELD30 if row["number"] == 2 else row["field30"] == 0),
            "invalid field input")
    if "field30_read" in witness:
        require(witness["field30_read"] is row["field30_read"], "different field read")
    # The CONDITIONS generator stores zero bits even for scripts with no field control.
    field = row["field30"] if row["number"] == 2 else None
    if not _same(field, witness["field30"]):
        require(row["number"] == 2 and type(witness["field30"]) is int and witness["field30"] in samples.branches.FIELD30
                and witness["kind"] in ("matrix", "compact"), "foreign field control")
        return "different_field30"
    require(row["stop"] == witness["stop"], "different outcome at identical field values")
    if witness["source"] == row["source"]:
        require(witness["kind"] == "repeat" and witness["position"] != row["position"]
                and witness["trace"] == row["trace"], "not a separate repeat scan")
        return "same_receipt"
    if witness.get("roster"):
        return "different_roster"
    return "matches"


def _join(rows, witnesses):
    by_actor = defaultdict(list)
    seen = set()
    for w in witnesses:
        address = w["source"], serialize(w["position"])
        require(address not in seen, "duplicate control address")
        seen.add(address)
        by_actor[w["script"], serialize(w["before"])].append(w)
    for row in rows:
        result = dict(row, matches=[], different_roster=[], different_field30=[], same_receipt=[])
        for w in by_actor[row["script"], serialize(row["before"])]:
            result[_category(row, w)].append(w)
        yield result


def _summary(rows):
    def inputs(scope):
        return len({(r["script"], serialize(r["before"]), r["field30"]) for r in scope})
    matched = [r for r in rows if r["matches"]]
    addresses = {(w["source"], serialize(w["position"])): w["kind"] for r in matched for w in r["matches"]}
    return dict(trials=len(rows), inputs=inputs(rows), statuses=dict(Counter(r["status"] for r in rows)),
                matched_trials=len(matched), matched_inputs=inputs(matched), unmatched_trials=len(rows)-len(matched),
                matched_addresses=len(addresses), kinds=dict(Counter(addresses.values())),
                match_links=sum(len(r["matches"]) for r in rows),
                different_roster=sum(bool(r["different_roster"]) for r in rows),
                different_field30=sum(bool(r["different_field30"]) for r in rows),
                same_receipt=sum(bool(r["same_receipt"]) for r in rows))


@cache
def _public():
    parent = controls.report()
    rows = [r for r in parent["entries"] if r["target"] is None]
    require(len(rows) == 115 and len({r["index"] for r in rows}) == 115, "different unselected scope")
    wanted = {(r["script"], serialize(r["before"])) for r in rows}
    ordinals = defaultdict(list)
    for b in frozen_catalogue()["source_event_blocks"]:
        ordinals[b["script_path"]].append(b["script_block_ordinal"])
    witnesses = [*_direct(wanted, cache(_load)), *_flags(wanted, ordinals), *_reopened(ordinals), _repeat()]
    result = list(_join(rows, witnesses))
    return serialize(dict(schema="stoneage.quest.request-unselected-controls.r1", entries=result,
                          sources=dict(inversions=parent["sha256"], receipts={w["source"]: w["blob"] for w in witnesses}),
                          summary=_summary(result), sha256=digest(result),
                          limits=dict(random_return=False, inferred_reply=False, exhaustive_search=False,
                                      trials_joined=False, player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
