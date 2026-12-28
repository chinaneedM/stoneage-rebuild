"""Compare 16 unnumbered redirects and six independent control scans.

The script, section, group and physical slots matter. No archived header or
target-group label supplies a confirmation. Quantity scans stop at selection.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_count_priority as counts
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_opening_outcomes as numbered
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FIELDS = ("slots", "now", "end", "level", "field17", "keyword")
REFERENCE = ("source", "blob", "position", "index", "trace", "before", "keyword", "input_index")


def _differences(a, b):
    return [k for k, x, y in zip(FIELDS, [*a["before"], a["keyword"]], [*b["before"], b["keyword"]],
                                    strict=True) if not _same(x, y)]


def _quantity(row, doc, samples):
    target = [row[k] for k in ("script", "ordinal", "group", "section")]
    # collect() rebuilds tuple keys. The pinned JSON stores the same keys
    # as arrays. Compare their members with JSON types kept strict.
    if not any(_same(target, list(key)) for key in doc["targets"]):
        return None
    n = len(row["before"][0])
    found = [(i, s) for i,s in enumerate(samples) if s["script"] == row["script"]
             and s["layout"] == "unit" and s["parameter"] == n]
    require(len(found) == 1, "missing or ambiguous unit control")
    i, s = found[0]
    expected = [[slot, item, 1] for slot, item in row["before"][0]]
    require(row["keyword"] is False and _same(row["before"][1:], [[], [], 1, 20])
            and _same(expected, s["slots"]) and _same(row["selected"], s["selected"])
            and _same(row["header"], s["header"]) and s["stop"] == "return",
            "different count layout, selection or actor")
    raw = doc["observations"][i]
    require(_same([raw[0][-1],raw[1][-1]], row["physical_selected"]) and _same(raw[2], s["header"])
            and _same(raw[4], s["read_id"]) and _same(raw[5], s["read_field8"]), "different count trace")
    return dict(source=counts.NAME, blob=counts.BLOB, position=["observations",i], trace=digest(raw),
                checks=raw[0], groups=raw[1], count=n, layout=s["layout"], read_id=raw[4], read_field8=raw[5])


def _actual(row, witness):
    require(row["category"] == "redirected" and row["selected_type"] == "ACCEPT"
            and witness["status"] == "selected" and witness["case"] == row["case"] == "standard"
            and row["script"] == witness["script"] and row["selected_section"] == witness["section"]
            and _same(row["selected"], [witness["ordinal"], witness["group"]])
            and all(_same(row[k], witness[k]) for k in ("source", "blob", "selected", "header",
                                                        "physical_selected", "trace"))
            and row["position"] != witness["position"], "different actual selected owner")
    diff = _differences(row, witness)
    return dict(**{k:witness[k] for k in REFERENCE}, differences=diff, same_input=not diff)


def _alternate(row, standard, ordinary, doc):
    changed = _differences(row, standard)
    require(row["category"] == "control" and standard["case"] == "standard"
            and all(_same(row[k], standard[k]) for k in
                    ("script","ordinal","group","section","input_index","input_trace","input_position"))
            and changed == [{"no_word":"keyword", "without160":"end", "with2769":"slots"}[row["case"]]]
            and row["keyword"] is False and row["position"] != standard["position"],
            "different supplementary input")
    other = None
    if row["case"] == "with2769":
        found = [r for r in ordinary if r["script"] == row["script"]
                 and r["section"] == row["selected_section"]
                 and _same([r["ordinal"],r["group"]], row["selected"])]
        require(len(found) == 1 and row["selected_type"] == "ACCEPT", "missing numbered opening")
        w = found[0]
        idx = w["index"]
        raw = doc["openings"][idx]
        require(_same([row["selected_number"], row["before"], row["header"]],
                      [w["number"], w["before"], w["header"]])
                and _same(raw[:2], [row["selected"],row["header"]]) and w["field30"] is None
                and _same(row["before"][0], [[5,2769]]), "different actor or numbered selection")
        other = dict(source=numbered.openings.NAME, blob=numbered.openings.BLOB, position=["openings",idx],
                     trace=digest(raw), before=w["before"], header=w["header"], number=w["number"])
    else:
        require(row["selected_type"] == "MESSAGE" and row["selected_number"] == -1,
                "wrong message control")
        if row["case"] == "without160":
            require(_same([*row["before"][2], 160], standard["before"][2])
                    and row["header"] is None, "wrong missing flag")
    return dict(**row, standard={k:standard[k] for k in REFERENCE}, differences=changed, numbered=other)


def _join(base, count_doc, samples, ordinary, doc):
    entries = base["entries"]
    index = {(r["script"],r["ordinal"],r["group"]):r for r in entries}
    inputs = {r["input_index"]:r for r in entries}
    require(len(index) == len(inputs) == len(entries) == 411 and count_doc["opening_blob"] == positions.openings.BLOB
            and digest(samples) == count_doc["entries_sha256"], "changed opening or quantity scope")
    rows = []
    for r in entries:
        if r["category"] != "redirected":
            continue
        key = r["script"], *r["selected"]
        require(key in index, "selected unnumbered group missing")
        rows.append(dict(r, actual=_actual(r,index[key]), quantity=_quantity(r,count_doc,samples)))
    controls = [_alternate(r, inputs[r["input_index"]], ordinary, doc) for r in base["controls"]]
    require(len(rows) == 16 and len(controls) == 6
            and len({tuple(r["quantity"]["position"]) for r in rows if r["quantity"]}) == 9,
            "different redirect or control count")
    return rows, controls


@cache
def _public():
    base = positions.report()
    rows, controls = _join(base, *counts.collect(), list(numbered._windows()), numbered.openings.collect())
    summary = dict(redirects=len(rows), actual_positions=len({r["actual"]["index"] for r in rows}),
                   same_input=[r["index"] for r in rows if r["actual"]["same_input"]],
                   differences=dict(Counter(k for r in rows for k in r["actual"]["differences"])),
                   unit_controls=sum(r["quantity"] is not None for r in rows),
                   alternate_types=dict(Counter(r["selected_type"] for r in controls)))
    return serialize(dict(schema="stoneage.quest.request-minus-redirects.r1", entries=rows, controls=controls,
                          summary=summary, sources=dict(positions=base["sha256"], counts=counts.BLOB,
                                                       numbered=numbered.openings.BLOB),
                          sha256=digest([rows,controls]), limits=dict(confirmed=False, assigned_reply=False,
                                                                    player_write=False, gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else {k: data[k] for k in ("summary","sha256")}))
