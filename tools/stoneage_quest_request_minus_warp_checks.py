"""Index NpcWarp declarations among selected ordinary MINUS openings.

Prior SINK addresses and additional RURI/PORU records are disjoint.
The two recorded selections precede the unsupported service. A returned
capacity notice also has no final state or recorded service outcome.
"""
import argparse
from collections import Counter
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_minus_adjacent as adjacent
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_sink_stops as stops
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_ruri as ruri
from tools.stoneage_quest_exchange_audit import REPORTS, frozen_catalogue, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_probe import digest


def _targets(parent, catalogue):
    require(digest([parent["entries"], parent["controls"]]) == parent["sha256"] == positions.report()["sha256"],
            "different MINUS positions")
    targets = {}
    for row in parent["entries"]:
        b = catalogue[row["catalogue_index"]]
        if row["category"] != "other" or "NpcWarp" not in b["source_operations"]:
            continue
        index = row["index"]
        items = b["item_numeric_refs"].get("GetItem", [])
        require(index not in targets and row["case"] == "standard" and row["status"] == "selected"
                and row["keyword"] is False and not row["display"] and _same(row["header"], [0, 12, 235])
                and _same(row["selected"], [row["ordinal"], row["group"]])
                and _same(row["selected"], row["physical_selected"]) and len(items) == 1
                and _same([b["script_path"], b["script_block_ordinal"], b[positions.SECTION],
                           b["raw_type"], b["event_number"], b["source_operations"]["NpcWarp"]],
                          [row["script"], row["ordinal"], row["section"], "ACCEPT", -1, 1]),
                "different section, group or operation")
        targets[index] = dict(**row, declared_items=items, fixture_gold=positions.openings.OpeningProbe.fixture_gold,
                              prior=[], witnesses=[])
    require(len(targets) == 69 and len({r["catalogue_index"] for r in targets.values()}) == 45,
            "different warp declaration coverage")
    return targets


def _link(targets, source, earlier):
    require(earlier["sha256"] == digest(earlier["entries"]) == source.report()["sha256"],
            "changed SINK comparison")
    for entry in earlier["entries"]:
        if entry["index"] not in targets:
            continue
        op = targets[entry["index"]]
        require(all(_same(entry[k], v) for k, v in op.items()
                    if k not in ("declared_items", "prior", "witnesses", "fixture_gold")),
                "different prior opening")
        for w in entry["witnesses"]:
            require("post" not in w and _same(w["selected"], [op["selected"]]*2)
                    and w["stop"] in (ruri.SERVICE, "return")
                    and (w["stop"] == "return") == (w.get("next_header") == [0, 1, 231]),
                    "unverified prior continuation")
            op["prior"].append(dict(**{k: w[k] for k in ("source", "blob", "position", "trace", "tag",
                "before", "differences", "same_input", "fault", "stop")}, closed=False,
                status="open_notice" if w["stop"] == "return" else "service_stop"))


def _owner(op, block, code, report):
    (i, script), = [(i, s) for i, s in enumerate(report["source_scripts"]) if s["path"] == op["script"]]
    j = op["ordinal"]
    event = script["events"][j]
    require(script["sha256"] == block["source_file_sha"] and event["section_sha256"] == op["section"]
            and _same([event["ordinal"], event["type"], event["event_no"]], [j, "ACCEPT", -1])
            and "NpcWarp" in event["commands"], "different auxiliary owner or event")
    return dict(report=code, blob=REPORTS[code], position=["source_scripts", i, "events", j], trace=digest(event))


def _witness(op, source, data, path, tag, before, fault=None, previous=None):
    raw = data["observations"]
    for key in path:
        raw = raw[key]
    ref = adjacent._reference(op, source, ["observations", *path], raw, before, data["balance"])
    require(not ref["same_input"] and not ref["unknown"] and not raw["cleared"]
            and _same(raw["selected"], [op["selected"]]*2) and raw["decline"] is True
            and _same(raw["headers"], [op["header"], [0, 1, 430]]) and _same(raw["replies"], [4, 1])
            and "post" not in raw and "post_slots" not in raw, "different inputs, pages or invented post")
    full = tag == "full"
    calls = [] if full else [["create"]] if fault == "factory" else [["create"], ["insert"]]
    require(_same(raw["calls"], calls) and _same(raw["requested"], [] if full else op["declared_items"])
            and _same(raw["inserted"], [] if full or fault else [5+len(before[0])])
            and raw["stop"] == ("return" if full else ruri.SERVICE)
            and _same(raw.get("next_header"), [0, 1, 231] if full else None), "changed stop or calls")
    predecessor = None
    if previous is not None:
        pos, record = previous
        require(_same(record["post"], before) and record["stop"] == "return", "wrong prior state")
        predecessor = dict(position=["observations", *pos], trace=digest(record))
    return dict(**ref, **raw, tag=tag, fault=fault, predecessor=predecessor, closed=False,
                status="open_notice" if full else "service_stop")


def _ruri(op, data):
    route, = data["observations"]["route"]
    require(op["script"] == ruri.PATHS[3] and data["sources"]["sections"][1][-1] == op["section"]
            and _same(route["post"], _post(ruri.STATES[1])), "wrong RURI boundary")
    yield _witness(op, ruri, data, ["boundary"], "boundary", route["post"], previous=(["route", 0], route))
    # Mirror the archived _observe fixtures. Even the unpadded controls
    # hold 2699 in slot 5 and have completion 4.
    for tag, pad, fault in (("last", 13, None), ("full", 14, None), ("factory", 0, "factory"),
                            ("insert", 0, "insert")):
        before = _post(replace(ruri.STATES[1], ids=(2479,)*pad+(2699,)))
        yield _witness(op, ruri, data, ["service_controls", tag], tag, before, fault)


def _poru(op, data, tag):
    # The first input follows the active message. The second starts from
    # a separate fixture and cannot inherit anything from the first stop.
    active = data["observations"]["65"]["active"]
    first = tag == "first"
    before = data["service_inputs"][tag]
    state = poru.ACTIVE[65] if first else replace(poru.ACTIVE[65], ids=(18551,))
    require(op["script"] == poru.AUX and op["ordinal"] == (3 if first else 2)
            and _same(before, _post(state)) and _same(active["changes"], [[0, [["take", 65]]]]),
            "wrong PORU source or preloaded input")
    row = _witness(op, poru, data, ["65", "service_stops", tag], tag, before,
                   previous=(["65", "active"], active) if first else None)
    return dict(**row, input_position=["service_inputs", tag], input_trace=digest(before))


def _join(parent, catalogue, prior, sink, ruri_data, poru_data, q21, q23):
    targets = _targets(parent, catalogue)
    _link(targets, adjacent, prior)
    _link(targets, stops, sink)
    for source, data in ((ruri, ruri_data), (poru, poru_data)):
        require(git_blob((serialize(data)+"\n").encode()) == source.BLOB, "different boundary receipt")
    for index, code, report in ((266, "21", q21), (316, "23", q23), (317, "23", q23)):
        op = targets[index]
        op["owner"] = _owner(op, catalogue[op["catalogue_index"]], code, report)
        op["witnesses"] = (list(_ruri(op, ruri_data)) if index == 266 else
                           [_poru(op, poru_data, "first" if index == 317 else "second")])
    rows = list(targets.values())
    observations = [w for r in rows for w in r["prior"]+r["witnesses"]]
    require([r["index"] for r in rows if r["prior"]] == [73, 94, 104, 115, 126]
            and len(observations) == len({(w["source"], tuple(w["position"])) for w in observations}) == 34,
            "missing or repeated comparison")
    return rows


def _summary(entries):
    prior = [w for r in entries for w in r["prior"]]
    extra = [w for r in entries for w in r["witnesses"]]
    return dict(groups=len(entries), scripts=len({r["script"] for r in entries}),
                sections=len({r["catalogue_index"] for r in entries}),
                prior_groups=sum(bool(r["prior"]) for r in entries), prior_links=len(prior),
                additional_groups=[r["index"] for r in entries if r["witnesses"]], additional_records=len(extra),
                additional_differences=dict(Counter(k for w in extra for k in w["differences"])),
                additional_statuses=dict(Counter(w["status"] for w in extra)),
                opening_only=sum(not r["prior"] and not r["witnesses"] for r in entries),
                statuses=dict(Counter(w["status"] for w in prior+extra)),
                closed=sum(w["closed"] for w in prior+extra))


@cache
def _public():
    parent, prior, sink = positions.report(), adjacent.report(), stops.report()
    entries = _join(parent, frozen_catalogue()["source_event_blocks"], prior, sink, ruri.load_report(),
                    poru.load_report(), _report("21"), _report("23"))
    return serialize(dict(schema="stoneage.quest.request-minus-warp-checks.r1", entries=entries,
                          sources=dict(positions=parent["sha256"], adjacent=prior["sha256"], stops=sink["sha256"],
                                       ruri=ruri.BLOB, poru=poru.BLOB, q21=REPORTS["21"], q23=REPORTS["23"]),
                          summary=_summary(entries), sha256=digest(entries),
                          limits=dict(final_selection=False, service_return=False, post_service_state=False,
                                      target_selected=False, movement=False, player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
