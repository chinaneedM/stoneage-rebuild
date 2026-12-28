"""Audit the five alternate EndSetFlg owners of requests with paired ACCEPTs.

The minus-one receipt ends at the opening. An adjacent section can declare
the same flag and items without supplying a callback for this selection.
"""
import argparse
from functools import cache
import json

from tools import stoneage_quest_request_batch_deliveries as batches
from tools import stoneage_quest_request_index as index
from tools import stoneage_quest_request_minus_openings as minus
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
ADDRESSES = {18: [432, 159, 162], 39: [871, 294, 299], 40: [872, 295, 300],
             42: [873, 296, 301], 46: [874, 297, 302]}


def _scope(groups, blocks):
    positions = {index._key(b): i for i, b in enumerate(blocks)}
    require(len(positions) == len(blocks) == 1349, "changed catalogue")
    candidates = {}
    for group in groups:
        if not group["accept_keys"]:
            continue
        for ref in group["other_flag_writers"]:
            flag = group["event_number"]
            key = ref["path"], ref["ordinal"]
            i = positions[key]
            block = blocks[i]
            require(key not in candidates and _same(ref, index._ref(block))
                    and ref["event_number"] == -1 and ref["type"] == "ACCEPT"
                    and _same(block["end_set_flags"], [flag]) and block["source_operations"]["EndSetFlg"] == 1,
                    "unbound alternate declaration")
            direct, = group["same_number_flag_writers"]
            owner = direct["path"], direct["ordinal"]
            require(list(owner) in group["accept_keys"] and direct["event_number"] == flag
                    and _same(index._ref(blocks[positions[owner]]), direct)
                    and direct["section_sha256"] != block[SECTION], "unrelated paired declaration")
            candidates[key] = dict(flag=flag, script=key[0], ordinal=key[1], section=block[SECTION],
                                   number=block["event_number"], catalogue_index=i, paired=direct,
                                   condition_sha256=block["condition_expression_decoded_cp950_UTF8_sha256"])
    require(len(candidates) == 5 and {r["flag"] for r in candidates.values()} == ADDRESSES.keys(),
            "alternate declaration scope")
    return candidates


def _openings(candidates, doc, targets):
    # Six contrast cases share inputs with the standard cases. Preserve both
    # positions even when the compact scans have exactly the same digest.
    keys = minus._keys(targets)
    positions = {key: i for i, key in enumerate(keys)}
    require(digest(keys) == doc["keys_sha256"], "changed input positions")
    entries = []
    cases = minus._cases(keys, doc["inputs"])
    for pos, ((key, tag, state, word), scan) in enumerate(zip(cases, doc["scans"], strict=True)):
        writer = candidates.get(key[:2])
        if writer is None:
            continue
        input_pos = positions[key]
        expected_checks = [0, 1, 2, 3] if writer["flag"] == 18 else [0]
        require(_same([writer["catalogue_index"], input_pos, pos], ADDRESSES[writer["flag"]])
                and tag == "standard" and not word and _same(key[2], 1)
                and _same([*key[:2], targets[key[:2]]["section"]],
                          [writer["script"], writer["ordinal"], writer["section"]])
                and _same(scan, [expected_checks, 1, [0, 12, 235], []]),
                "wrong opening address or selection")
        physical = [scan[0][-1], scan[1]]
        selected = minus.roster._logical(key[0], physical)
        require(_same(physical, selected) and _same(selected, [writer["ordinal"], 1]), "redirected opening")
        before = _post(state)
        expected = [[[5, 2465]], [], [], 1, 20] if writer["flag"] == 18 else [[], [], [], 140, 20]
        require(_same(before, expected), "different alternate input")
        entries.append(dict(writer, group=key[2], source=minus.NAME, input_position=["inputs", input_pos],
                            position=["scans", pos], trace=digest(scan), before=before,
                            selected=selected, header=scan[2], checks=scan[0],
                            status="opening_only", finish_observed=False, post_observed=False))
    require([r["flag"] for r in entries] == list(ADDRESSES) and len({r["section"] for r in entries}) == 5
            and len({r["trace"] for r in entries[1:]}) == 1
            and len({r["condition_sha256"] for r in entries[1:]}) == 1, "opening coverage")
    return entries


def _adjacent(row, coverage):
    direct, alternate = (next(r for r in coverage["entries"] if r["index"] == i) for i in (187, 188))
    require(_same([direct["script"], direct["ordinal"], direct["section"], direct["number"]],
                  [row["script"], 2, row["paired"]["section_sha256"], 18])
            and _same([alternate["script"], alternate["ordinal"], alternate["section"], alternate["number"]],
                      [row["script"], 3, row["section"], -1])
            and _same(direct["terms"], alternate["terms"])
            and _same([direct["kind"], direct["conversations"], direct["comparable"]], ["actor", 10, 0])
            and _same([alternate["kind"], alternate["conversations"], alternate["inventory"]],
                      ["opening_only", 0, 0]), "adjacent observations cannot supply an alternate return")
    return dict(paired_grant=direct["index"], alternate_grant=alternate["index"],
                paired_conversations=direct["conversations"], alternate_conversations=alternate["conversations"],
                alternate_inventory_observations=alternate["inventory"])


def _crosscheck(entries):
    first = entries[0]
    script, = (s for s in index._report("16")["source_event_blocks"] if s["path"] == first["script"])
    left, right = script["events"][2:4]
    require(_same([left["section_sha256"], right["section_sha256"]],
                  [first["paired"]["section_sha256"], first["section"]])
            and left["predicate_sha256"] != right["predicate_sha256"] == first["condition_sha256"]
            and _same(left["controls"], right["controls"])
            and _same(right["controls"]["EndSetFlg"], ["18"]), "different adjacent declarations")
    # Q22 lists the prerequisite setters as catalogue references only.
    refs = index._report("22")["prerequisites"]["all_existing_catalog_flag_setter_occurrences"]
    for entry in entries[1:4]:
        records = refs[str(entry["flag"])]
        paired = entry["paired"]
        require(len(records) == 2 and all(r["catalog_only_cross_reference"] is True for r in records)
                and {(r["script"], r["ordinal"], r["section_sha256"]) for r in records} ==
                {(entry["script"], entry["ordinal"], entry["section"]),
                 (paired["path"], paired["ordinal"], paired["section_sha256"])}, "different Q22 references")


@cache
def _verified():
    catalogue = index.request_index()
    candidates = _scope(catalogue["groups"], frozen_catalogue()["source_event_blocks"])
    doc = minus.collect()
    entries = _openings(candidates, doc, minus._targets())
    _crosscheck(entries)
    coverage = batches.coverage()
    adjacent = _adjacent(entries[0], coverage)
    sources = dict(catalogue=catalogue["catalogue_blob"], minus_openings=minus.BLOB,
                   accept_index=doc["index_blob"], input_keys_sha256=doc["keys_sha256"],
                   reports={k: catalogue["report_blobs"][k] for k in ("16", "22")},
                   batch_sha256={k: coverage[k] for k in ("openings", "exchanges", "deliveries")})
    summary = dict(flags=[r["flag"] for r in entries], selected=len(entries),
                   distinct_inputs=len({digest(r["before"]) for r in entries}),
                   distinct_scans=len({r["trace"] for r in entries}),
                   finish_observed=sum(r["finish_observed"] for r in entries),
                   post_observed=sum(r["post_observed"] for r in entries))
    result = dict(schema="stoneage.quest.request-foreign-writers.r1", sources=sources, summary=summary,
                  entries=entries, adjacent=adjacent,
                  scope="Pinned minus-one openings, catalogue references and batch coverage only",
                  limits=dict(exhaustive=False, declaration_proves_call=False, paired_return_reused=False,
                              player_write=False, gameplay_enabled=False))
    result["sha256"] = digest(result)
    return serialize(result)


def report():
    return json.loads(_verified())


def verify(document=None):
    expected = report()
    require(document is None or _same(document, expected), "foreign writer report drift")
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = verify()
    print(serialize(result if parser.parse_args().details else
                    {k: result[k] for k in ("summary", "sources", "sha256")}))
