"""Check additional archived REQUEST inputs at six numbered first windows.

Match individual confirmations and their returned flags. A failure at a
later hand-in does not change the earlier take. No trials are joined.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_collections as collections
from tools import stoneage_quest_request_issue_openings as openings
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_parallel as parallel
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_supplied_handoffs as supplied
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

SITES = {13: (collections, collections.PATHS[13], 2), 17: (branches, branches.PATHS[174], 1),
         19: (jaruga, jaruga.PATHS[1], 4), 39: (ruri, ruri.PATHS[2], 1),
         40: (sink, sink.PATHS[7], 2), 65: (poru, poru.ASK[65], 7)}


@dataclass(frozen=True)
class Trial:
    module: object
    script: str
    position: list
    before: list
    kind: str
    fault: str | None = None
    previous: list | None = None


def _controls(n):
    """Use the pinned control inputs, including failures with unchanged flags."""
    if n == 13:
        for key, state, fault in collections.controls(n):
            if key in ("held", "high", "last", "without_flag", "full", "request_factory", "request_insert"):
                yield key, state, fault
    elif n == 17:
        for key, site, state, field, _ in branches.controls(n):
            if site == 174 and key == "full" and field is None:
                yield key, state, None
    elif n == 19:
        for key, site, state, fault, _ in jaruga.controls():
            if site == 1 and key.startswith("1_"):
                yield key, state, fault
    elif n in (39, 40):
        module, path, _ = SITES[n]
        for key, site, state, opts in module.controls():
            if module.PATHS[site] == path and key.startswith(("2_", "level_2", "occupied_", "request_")):
                yield key, state, opts.get("fault")
    else:
        for key, path, state, ordinal, mode in poru.controls(n):
            if path == poru.ASK[n] and ordinal == 7 and mode == "request":
                yield key, state, None


def _trials(n, docs):
    module, script, _ = SITES[n]
    base = ["observations"] + ([str(n)] if n in (13, 17, 65) else [])
    if n in (13, 17):
        initial = Start(level=collections.LEVELS[13]) if n == 13 else Start()
        yield Trial(module, script, [*base, "request"], _post(initial), "request")
    if n in (39, 40):
        yield Trial(module, script, [*base, "route", 0], _post(module.STATES[0]), "request")
        for i, run in enumerate(docs[parallel]["runs"]):
            j = run["order"].index(n) + 1
            prev = ["runs", i, "rows", j-1]
            yield Trial(parallel, parallel.PATHS[n], ["runs", i, "rows", j], run["rows"][j-1]["post"],
                        "parallel", previous=prev)
    if n == 65:
        prev = ["observations", "64", "missing"]
        yield Trial(module, script, [*base, "request"], _post(poru.INITIAL[65]), "carried", previous=prev)
    if n == 19:
        # At occupancy 15 the preceding trial stops before this REQUEST.
        for occupied in range(11, 15):
            prefix = [*base, "loaded", str(occupied)]
            initial = replace(jaruga.STATES[1], ids=(2479,)*occupied + jaruga.STATES[1].ids)
            yield Trial(module, script, [*prefix, 1], _post(initial), "loaded", previous=[*prefix, 0])
    for key, state, fault in _controls(n):
        yield Trial(module, script, [*base, "controls", key], _post(state), "control", fault)
    for name, number, state in supplied._cases():
        if number != n:
            continue
        # Both faults belong to contact 1. Contact 0 is a successful preloaded take.
        complete = docs[supplied]["trials"][name]["complete"][0]
        for mode in ("factory", "insert"):
            first = docs[supplied]["trials"][name][mode][0]
            require(_same(first, complete) and _same(first["before"], _post(state))
                    and module.PATHS[first["site"]] == script, "different supplied prefix")
            yield Trial(supplied, script, ["trials", name, mode, 0, "result"],
                        first["before"], "later_failure")


def _owner(row, block):
    n = row["number"]
    _, path, ordinal = SITES[n]
    require(row["script"] == path == block["script_path"] and block["raw_type"] == "REQUEST"
            and _same(row["ordinal"], ordinal) and _same(ordinal, block["script_block_ordinal"])
            and _same(n, block["event_number"]) and _same(row["group"], 1)
            and row["section"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
            and _same(row["selected"], [ordinal, 1]) and _same(row["header"], [0, 12, 234])
            and row["field30"] is None and not row["has_same_input"]
            and row["issues"] and all(v["same_input"] is False for v in row["issues"]),
            "wrong or previously covered opening")
    return block["item_numeric_refs"].get("GetItem", [])


def _check(row, trial, raw, items):
    n = row["number"]
    before = trial.before
    slots, now, end, level, field = before
    require(trial.script == row["script"] and n not in now + end
            and _same(raw["selected"][:2], [row["selected"]]*2)
            and raw["headers"] and _same([0, *raw["headers"][0]], row["header"])
            and _same(raw["replies"][:1], [4]) and raw["stop"] == "return"
            and raw["decline"] is (trial.kind != "control" or n == 65)
            and _same(raw["cleared"], []), "wrong selection, confirmation or branch")
    # A recorded decline is a separate control. Only the reply-4 path contributes a take.
    full = bool(items) and len(slots) == 15
    fault = trial.fault
    require(fault is None or (fault in ("factory", "insert") and items and not full),
            "invalid request failure")
    requested = [] if full else items
    actions = [["create"]] if requested else []
    if requested and fault != "factory":
        actions.append(["insert"])
    inserted, post, call = [], before, None
    if not full and fault is None:
        call = [1, len(actions), n]
        actions.append(["take", n])
        inserted = [5+len(slots)] if items else []
        post = [slots + [[i, v] for i, v in zip(inserted, items, strict=True)],
                sorted([*now, n]), end, level, field]
    require(_same(raw["requested"], requested) and _same(raw["inserted"], inserted)
            and _same(raw["changes"], [[1, actions]] if actions else [])
            and _same(raw["post"], post), "unexplained request outcome")
    diffs = [k for k, a, b in zip(openings.FIELDS, [*row["before"], row["field30"]], [*before, None],
                                  strict=True) if not _same(a, b)]
    return dict(source=trial.module.NAME, blob=trial.module.BLOB, position=trial.position, trace=digest(raw),
                kind=trial.kind, previous=trial.previous, before=before, field30=None, differences=diffs,
                same_input=not diffs, take_call=call, outcome=fault or ("full" if full else "take"), **raw)


def _entry(row, block, docs, used):
    items = _owner(row, block)
    result = dict(**row, matches=[], different=[], failed=[])
    for trial in _trials(row["number"], docs):
        address = trial.module.NAME, serialize(trial.position)
        require(address not in used, "reused issue address")
        used.add(address)
        doc = docs[trial.module]
        if trial.previous is not None:
            prior = _at(doc, trial.previous)
            require(prior["stop"] == "return" and _same(prior["post"], trial.before),
                    "different carried request input")
        detail = _check(row, trial, _at(doc, trial.position), items)
        if trial.kind == "later_failure":
            pos = [*trial.position[:2], "complete", 0, "result"]
            require(any(v["source"] == supplied.NAME and _same(v["position"], pos)
                        and v["trace"] == detail["trace"] and _same(v["before"], trial.before)
                        for v in row["issues"]), "unbound supplied prefix")
        status = "failed" if detail["take_call"] is None else "matches" if detail["same_input"] else "different"
        result[status].append(detail)
    return result


@cache
def _public():
    parent = openings.report()
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    docs = {m: m.load_report() for m in (collections, branches, jaruga, ruri, sink, poru, parallel)}
    docs[supplied] = _load(supplied.NAME, supplied.BLOB)
    supplied._verify(docs[supplied])
    used = {(v["source"], serialize(v["position"])) for r in parent["entries"] for v in r["issues"]}
    require(len(used) == 72, "incomplete original address set")
    rows = [_entry(r, blocks[r["script"], r["ordinal"]], docs, used)
            for r in parent["entries"] if r["number"] in SITES]
    require(len(rows) == len(SITES) and {r["number"] for r in rows} == SITES.keys(), "wrong group scope")
    def links(key):
        return [v for r in rows for v in r[key]]
    failures = links("failed")
    summary = dict(groups=len(rows), original_addresses=len(links("issues")),
                   matched_numbers=sorted(r["number"] for r in rows if r["matches"]),
                   remaining_numbers=sorted(r["number"] for r in rows if not r["matches"]),
                   matches=len(links("matches")), different=len(links("different")),
                   different_kinds=dict(Counter(v["kind"] for v in links("different"))),
                   failed=len(failures), failures=dict(Counter(v["outcome"] for v in failures)),
                   same_input_failures=sum(v["same_input"] for v in failures))
    return serialize(dict(schema="stoneage.quest.request-additional-issues.r1", entries=rows,
                          summary=summary, sha256=digest(rows), sources=dict(openings=parent["sha256"],
                          receipts={m.NAME: m.BLOB for m in docs}), limits=dict(intervals_extended=False,
                          controls_joined=False, all_archives=False, natural_inputs=False, player_write=False,
                          gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
