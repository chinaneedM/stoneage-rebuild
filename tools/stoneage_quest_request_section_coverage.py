"""Reconcile each of the 81 indexed request sections by script and ordinal.

This checks selection in isolated numeric trials. It says nothing about
whether every predicate group, physical approach or delivery was executed.
"""
from collections import Counter
import json
import re

from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_pair_coverage as paired
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_unnumbered as anon
from tools import stoneage_quest_request_unpaired as lone
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, request_index


ROWS_SHA256 = "163faa8b160614bbaa2c46c834d719cc16fe942680023f61144821766b01d627"


def _multiple():
    def observed(n, path, parent, row):
        require(row["stop"] == "return" and n in row["post"][1] and n not in row["post"][2]
                and any(["take", n] in actions for _,actions in row["changes"]), "missing activity")
        return path, row["selected"][0][0], n, parent.BLOB, "active"

    data = branches.load_report()["observations"]
    for field in (1,2):
        ask = branches.ORDERS[field][0]
        yield observed(2, branches.PATHS[ask], branches, data["2"]["routes"][str(field)][0])
    yield observed(6, branches.PATHS[61], branches, data["6"]["route"][0])
    yield observed(17, branches.PATHS[174], branches, data["17"]["request"])

    doc = sequence.load_report()
    sequence.verify(doc)
    yield observed(4, sequence.entrance.FIRST, sequence,
                   doc["observation"]["entrance"]["chains"]["full_relay"][0])
    args = routes.replay_steps("transfer")[0]
    yield observed(7, args["path"], routes, routes.load_report()["observation"]["transfer"]["main"][0])
    for first, rows in quartet.load_report()["observations"]["routes"].items():
        for i,n in enumerate(quartet.sequence(int(first))[1:3], 1):
            yield observed(n, quartet.PATHS[n], quartet, rows[i])

    data = split.load_report()["observations"]
    yield observed(20, split.PATHS[2], split, data["initial"][1])
    yield observed(21, split.PATHS[6], split, data["initial"][4])
    yield observed(27, split.PATHS[7], split, data["request27"][0])
    for n in (39,40,42):
        yield observed(46, split.PATHS[9], split, data[f"from{n}"][0])

    data = stations.load_report()["observations"]
    yield observed(28, stations.PATHS[0], stations, data["chain"][0])
    yield observed(31, stations.PATHS[24], stations, data["chain"][-1])
    yield observed(31, stations.PATHS[24], stations, data["controls"]["replace"])


def _witnesses(index):
    # The pair audit has already checked each selected ordinal against both
    # section owners, including the known overlap at the event 38 request.
    groups = {g["event_number"]:g for g in index["groups"]}
    for row in paired.report()["pairs"]:
        n = row["number"]
        (path, ordinal), = groups[n]["request_keys"]
        yield (path, ordinal, n, row["blob"], "conflict" if row["kind"]=="conflicting_flags" else "active")
    yield from _multiple()

    for tag, r in lone.load_report()["observations"]["requests"].items():
        n = int(tag)
        path, ordinal, *_ = lone.REQUESTS[n]
        require([ordinal,1] == r["selected"][0] and n in r["post"][1] and n not in r["post"][2]
                and any(["take", n] in acts for _,acts in r["changes"]), "unpaired request")
        yield path, ordinal, n, lone.BLOB, "active"

    negatives = anon.load_report()
    for s in negatives["sections"]:
        path, ordinal = s["key"].rsplit("#",1)
        outcome = "no_issue" if s["key"] in negatives["no_grant"] else "issued"
        yield path, int(ordinal), -1, anon.BLOB, outcome


def _groups(index, refs):
    require(index["catalogue_blob"] == CATALOGUE_BLOB and index["carrier_sha256"] == CARRIER,
            "wrong source")
    keys = {}
    for b in frozen_catalogue()["source_event_blocks"]:
        n, kind = b["event_number"], b["raw_type"]
        if kind not in ("REQUEST", "ACCEPT"):
            continue
        key = b["script_path"], b["script_block_ordinal"]
        if kind == "REQUEST":
            require(key in refs and refs[key]["script_sha256"] == b["source_file_sha"]
                    and refs[key]["event_number"] == n, "wrong script or event")
        if n is not None and n > 0:
            keys.setdefault((n,kind), []).append(list(key))
    classes = {}
    for g in index["groups"]:
        n = g["event_number"]
        require(type(n) is int and n > 0 and n not in classes, "duplicate or invalid group")
        req, acc = sorted(keys.get((n,"REQUEST"), ())), sorted(keys.get((n,"ACCEPT"), ()))
        require(req and all(type(k) is int for _,k in g["request_keys"] + g["accept_keys"])
                and g["request_keys"] == req and g["accept_keys"] == acc, "group membership")
        label = "one_each" if len(req) == len(acc) == 1 else ("multiple" if acc else "no_same_number_accept")
        require(g["status"] == label, "wrong group")
        classes[n] = label
    require(len(classes) == 52, "missing group")
    return classes


def _combine(index, witnesses):
    refs = {(r["path"],r["ordinal"]):r for r in index["requests"]}
    require(len(refs) == len(index["requests"]) == 81, "duplicate reference")
    classes = _groups(index, refs)
    open_key = ("poru/titan", 7)
    require({k for k,r in refs.items() if r["closed"] is False} == {open_key}, "source terminator")
    tally, results = Counter(), {}
    for path, ordinal, number, blob, outcome in witnesses:
        key = path, ordinal
        require(type(ordinal) is int and type(number) is int and key in refs and key not in results,
                "unexpected or duplicate case")
        require(isinstance(blob, str) and re.fullmatch("[a-f0-9]{40}", blob), "receipt identity")
        ref = refs[key]
        require(type(ref["event_number"]) is int and type(ref["ordinal"]) is int
                and ref["closed"] is (key != open_key)
                and ref["event_number"] == number and ref["type"] == "REQUEST", "request identity")
        if number == -1:
            require(outcome in ("issued", "no_issue"), "negative flag promotion")
            group = "minus_one"
        else:
            require(outcome == ("conflict" if number == 38 else "active"), "unsupported numbered state")
            group = classes[number]
        tally[group] += 1
        results[key] = [path, ordinal, number, group, outcome, ref["section_sha256"], blob]
    require(results.keys() == refs.keys() and tally == dict(one_each=28, multiple=19,
            no_same_number_accept=11, minus_one=23), "request partition")
    rows = [results[k] for k in sorted(results)]
    outcomes = Counter(row[4] for row in rows)
    require(outcomes == dict(active=57, conflict=1, issued=18, no_issue=5)
            and len(classes) == 52 and len({p for p,_ in results}) == 59, "observation scope")
    require(digest(rows) == ROWS_SHA256, "section or receipt changed")
    return dict(schema="stoneage.quest.request-section-coverage.r1", catalogue_blob=index["catalogue_blob"],
                columns=["script","ordinal","number","group","selection","source_digest","receipt_blob"],
                rows=rows, rows_sha256=digest(rows), groups=dict(tally), outcomes=dict(outcomes), numbers=52,
                nonstandard_end=[[*open_key, refs[open_key]["event_number"]]],
                limits=dict(all_predicates=False, completed=False, all_rewards=False, all_routes=False,
                            native_semantics=False, player_write=False, runtime_enabled=False, stage_frozen=False))


def report():
    index = request_index()
    return _combine(index, _witnesses(index))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
