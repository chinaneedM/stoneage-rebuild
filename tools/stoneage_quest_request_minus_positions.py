"""Locate the 411 ordinary unnumbered ACCEPT vectors and six controls.

An input address can have two scans. A scan's physical ordinal can differ
from the catalogue ordinal. Categories identify comparison sets only.
No response, service result or inventory effect is inferred here.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_keyword_competing as competing
from tools import stoneage_quest_request_minus_openings as openings
from tools.stoneage_quest_exchange_audit import classify_block, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"


def _category(row, block, key, keyword_keys):
    if row["case"] != "standard":
        return "control"
    if row["status"] == "redirected":
        return "redirected"
    # The competing set includes both debit-only and random-item sections.
    if key in keyword_keys:
        return "keyword_competing"
    if {"GetPet", "GetRandItem"}.intersection(block["source_operations"]):
        return "service_decisions"
    if classify_block(block) == "ITEM_ONLY_ACCEPT_REVIEW":
        return "prior_exchange"
    return "other"


def _positions(targets, catalogue, doc, competing_doc):
    # A repeated selection trace does not bind an inventory or its slot order.
    require(git_blob((serialize(doc)+"\n").encode()) == openings.BLOB, "changed opening vectors or scans")
    blocks = {(b["script_path"], b["script_block_ordinal"]): (i, b) for i, b in enumerate(catalogue)}
    keys = openings._keys(targets)
    offsets = {k: i for i, k in enumerate(keys)}
    require(len(blocks) == len(catalogue) == 1349 and len(offsets) == len(keys) == 411
            and digest(keys) == doc["keys_sha256"] and doc["index_blob"] == openings.index.BLOB,
            "wrong ACCEPT keys or catalogue")
    rows = list(openings._entries(targets, doc["inputs"], doc["scans"]))
    require(digest(rows) == doc["entries_sha256"], "unverified opening selection")
    keyword_keys = {tuple(k[:3]) for k in competing_doc["keys"]}
    require(competing_doc["opening_blob"] == openings.BLOB and len(keyword_keys) == 72,
            "wrong competing source")
    entries, controls = [], []
    cases = openings._cases(keys, doc["inputs"])
    for index, (case, row, scan) in enumerate(zip(cases, rows, doc["scans"], strict=True)):
        key, tag, state, word = case
        path, ordinal, group = key
        input_index = offsets[key]
        raw = doc["inputs"][input_index]
        target_index, block = blocks[path, ordinal]
        selected_index, selected = blocks[path, row["selected"][0]]
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == -1
                and block[SECTION] == row["section"]
                and _same([path, ordinal, group, tag, word],
                          [row["script"], row["ordinal"], row["group"], row["case"], row["keyword"]])
                and _same(row["physical_selected"], [scan[0][-1], scan[1]])
                and _same(row["header"], scan[2]), "wrong target or scan")
        category = _category(row, block, key, keyword_keys)
        record = dict(**row, category=category, index=index, input_index=input_index,
                      source=openings.NAME, blob=openings.BLOB, position=["scans", index],
                      trace=digest(scan), input_position=["inputs", input_index], input_trace=digest(raw),
                      before=_post(state), display=scan[3], catalogue_index=target_index,
                      selected_catalogue_index=selected_index, selected_section=selected[SECTION],
                      selected_type=selected["raw_type"], selected_number=selected["event_number"])
        (entries if tag == "standard" else controls).append(record)
    bound = [[r["script"], r["ordinal"], r["group"], r["section"]]
             for r in entries if r["category"] == "keyword_competing"]
    require(_same(bound, competing_doc["keys"]), "wrong competing group order or section")
    require(_same([r["input_index"] for r in entries], list(range(411)))
            and all(r["index"] == entries[r["input_index"]]["index"] + 1 for r in controls),
            "wrong input or control offset")
    return entries, controls


def _summary(entries, controls):
    counts = dict(Counter(r["category"] for r in entries))
    require(counts == dict(keyword_competing=72, service_decisions=35, prior_exchange=60,
                           other=228, redirected=16), "changed comparison sets")
    return dict(scripts=len({r["script"] for r in entries}),
                sections=len({r["catalogue_index"] for r in entries}),
                groups=len(entries), selected=sum(r["status"] == "selected" for r in entries),
                categories=counts, controls=len(controls), cases=dict(Counter(r["case"] for r in controls)),
                scans=len(entries)+len(controls), scan_traces=len({r["trace"] for r in entries+controls}),
                shifted=sum(r["index"] != r["input_index"] for r in entries),
                remapped=sum(r["selected"] != r["physical_selected"] for r in entries))


@cache
def _public():
    doc = openings.collect()
    prior = _load(competing.NAME, competing.BLOB)
    entries, controls = _positions(openings._targets(), frozen_catalogue()["source_event_blocks"], doc, prior)
    return serialize(dict(schema="stoneage.quest.request-minus-positions.r1",
                          sources=dict(openings=openings.BLOB, accept=doc["index_blob"],
                                       catalogue=openings.index.CATALOGUE_BLOB, competing=competing.BLOB,
                                       keys=doc["keys_sha256"], openings_sha256=doc["entries_sha256"]),
                          entries=entries, controls=controls, summary=_summary(entries, controls),
                          sha256=digest([entries, controls]),
                          limits=dict(replies=False, effects=False, all_unnumbered=False, player_write=False,
                                      gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(serialize(result if parser.parse_args().details else {k: result[k] for k in ("summary", "sha256")}))
