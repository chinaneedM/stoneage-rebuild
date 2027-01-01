"""Read-only audit of voucher 2754 source positions and item identities.

The early catalogue enumerates numeric IDs. Only the physical lines preserve
the empty position and source order. No reward generator or probability model.
"""
from collections import defaultdict
from hashlib import sha256
import json
from tools import stoneage_quest_event47_evidence as evidence

require = evidence.require
SCRIPT = "quiz/equiz_03"
TRANSFER = ("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-23-NPC-ITEM-TRANSFERS-R1.json",
            "6b31accf02b95c63faa88a6055d99a78341eb099")
EARLY = ("STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-09-GETRANDITEM-SOURCE-SLOTS-R1.json",
         "0c0841b43cfb6b3964b7f1f2753fc8405b004bfb")


def index(physical):
    pins = physical["input_git_blobs"]
    require(pins["research/recovered/"+EARLY[0]] == EARLY[1]
            and pins["research/recovered/"+evidence.PINS["catalogue"][0]] == evidence.PINS["catalogue"][1],
            "wrong source catalogues")
    items = {}
    for part in range(1,8):
        name = f"item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-{part:02d}-R1.json"
        doc = evidence.pinned(name, pins["research/recovered/"+name])
        require(doc["shard"] == part and doc["source_itemset_rows_sha256_provenance"] ==
                "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688"
                and doc["source_itemset0710_rows_sha256_provenance"] ==
                "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb",
                "different item table pair")
        for row in doc["rows"]:
            require(row[0] not in items, "duplicate item index")
            items[row[0]] = row
    require(len(items) == 13915, "incomplete item index")
    return items


def positions(op, line, name, section):
    number, field, value, digest, context, slots = op
    require((number,field,context) == (line,name,section)
            and sha256((field+":"+value).encode("ascii")).hexdigest() == digest,
            "different physical line")
    values = value.split(",")
    require(len(values) == len(slots), "shifted comma positions")
    result = []
    for number,(text,slot) in enumerate(zip(values,slots,strict=True),1):
        item = int(text) if text else None
        kind = "BARE_ITEM_INTEGER" if text else "EMPTY_COMPONENT"
        require(slot == [number,text,[[1,text,kind,item,None]]], "changed literal slot")
        result.append(item)
    return result


def compare(physical, early, catalogue, items, visits):
    require(physical["parent_RAR_sha256"] == catalogue["source"]["original_RAR_sha256"]
            == early["source_original_script_graph"]["original_archive_sha256"], "mixed sources")
    row, = [r for r in physical["files"] if r[0] == SCRIPT]
    owners, contexts, operations = row[4:]
    require([(r[0],r[1],r[3],r[5]) for r in owners] ==
            [("quiz/quiz.create",3,810,[27,16]*2),("quiz/quiz.create",6,850,[27,16]*2)]
            and len(contexts) == 3 and len(operations) == 6, "wrong physical script")
    joined = dict(physical["item01_joins"])
    ids, graphics, rows = set(), defaultdict(list), []
    for n, (level, count) in enumerate(((70,13),(50,20),(30,17))):
        trial = evidence.one(visits["rows"], comparison_section=n)
        expected = f"LV>{level-1}&ITEM=2754"
        block = evidence.one(catalogue["source_event_blocks"], script_path=SCRIPT, script_block_ordinal=n)
        prior = evidence.one(early["original_getranditem_blocks"], script_path=SCRIPT, block_ordinal=n)
        require(block["source_file_sha"] == prior["source_file_sha256"] == row[2]
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == prior["source_section_sha256"]
                and block["raw_type"] == contexts[n]["type"] == "ACCEPT" and block["event_number"] == -1
                and contexts[n]["ordered_other_control_fields"][-1][1:3] == ["EVENT",expected]
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(expected.encode()).hexdigest()
                and trial["level"] == level and any(r[:2] == trial["owner"] and r[3] == trial["stand"][0]
                                                   for r in owners), "different section or carried contact")
        ordered = positions(operations[2*n], 15+10*n, "GetRandItem", n)
        debit = positions(operations[2*n+1], 16+10*n, "DelItem", n)
        holes = [k for k,i in enumerate(ordered,1) if i is None]
        require(debit == block["item_numeric_refs"]["DelItem"] == [2754] and len(ordered) == count
                and holes == ([2] if n == 0 else []), "different voucher, length or empty field")
        values = [i for i in ordered if i is not None]
        old = prior["original_item_candidates_ordered"]
        require(sorted(values) == old == block["item_numeric_refs"]["GetRandItem"]
                and (old == values) == (n == 2), "different historical projection")
        for pos, item in enumerate(ordered,1):
            if item is None:
                continue
            require(item not in ids and item not in {2751,2752,2753,2754,2759}, "duplicate or ticket")
            ids.add(item)
            m = items[item]
            require(joined[item] == m and m[0] == item and m[1] and m[1] == m[2]
                    and m[3] == m[4] and m[3] is not None and m[10] == [], "different item identity")
            graphics[m[3]].append([item,n,pos])
        rows.append(dict(section=n, tested_level=level, fields=count, empty_positions=holes,
                         numeric_ids=len(values), distinct_graphics=len({items[i][3] for i in values}),
                         numeric_order_matches_early=old==values))
    shared = {str(k):v for k,v in sorted(graphics.items()) if len(v)>1}
    require(len(ids)==49 and len(graphics)==41 and len(shared)==6, "voucher coverage drift")
    return dict(sections=rows, item_ids=len(ids), graphics=len(graphics), shared_graphics=shared,
                empty_slot_meaning_known=False, probability_inferred=False, actual_reward_verified=False)


def report():
    physical = evidence.pinned(*TRANSFER)
    return compare(physical, evidence.pinned(*EARLY), evidence.pinned(*evidence.PINS["catalogue"]),
                   index(physical), evidence.voucher_visits())


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
