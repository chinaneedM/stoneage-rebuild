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


def crosscheck(physical, catalogue, operands, decisions, variants):
    """A matching list cannot establish who accepts a voucher or gives a reward."""
    require(physical["parent_RAR_sha256"] == operands["carrier"] == decisions["carrier"]
            == variants["carrier"] and operands["catalogue"] == evidence.PINS["catalogue"][1]
            and operands["world09"] == EARLY[1], "different carrier")
    files = {r[0]:r for r in physical["files"]}
    lines = {(r[0],op[0]):op for r in physical["files"] for op in r[6] if op[1] == "GetRandItem"}
    require(len(lines) == 55 and len(operands["rows"]) == 50, "different random declaration scope")
    matched, hashes, empty = set(), set(), []
    for i,line,slots,digest in operands["rows"]:
        block = catalogue["source_event_blocks"][i]
        path = block["script_path"]
        op = lines[path,line]
        require((path,line) not in matched and files[path][2] == block["source_file_sha"]
                and positions(op, line, "GetRandItem", op[4]) == slots
                and sha256(op[2].encode("ascii")).hexdigest() == digest
                and sorted(set(slots)-{None}) == block["item_numeric_refs"]["GetRandItem"],
                "physical argument or source mismatch")
        matched.add((path,line))
        hashes.add(digest)
        empty.extend([path,line,j] for j,value in enumerate(slots,1) if value is None)
    require(len(hashes) == 34 and empty == [[SCRIPT,15,2]], "different physical arguments")
    # Use the physical context at the line, not the script block ordinal.
    other = "seimu/event/event01_2"
    matches = {n:sorted(k for k,v in lines.items() if v[2] == lines[SCRIPT,n][2]) for n in (15,25,35)}
    require(matches == {15:[(SCRIPT,15)],25:[(SCRIPT,25),(other,58)],35:[(SCRIPT,35)]},
            "different shared reward declarations")
    contacts = []
    for path, number, ordinal, context, item, floors in (
        (SCRIPT,25,1,1,2754,[810,850]), (other,58,4,3,2603,[41,42])
    ):
        block = evidence.one(catalogue["source_event_blocks"], script_path=path, script_block_ordinal=ordinal)
        owners, contexts, operations = files[path][4:]
        ctx = contexts[context]
        debit, = [r for r in operations if r[4] == context and r[1] == "DelItem"]
        condition, = [r[2] for r in ctx["ordered_other_control_fields"] if r[1] == "EVENT"]
        require(lines[path,number][4] == context and sorted(r[3] for r in owners) == floors
                and block["source_type_line"] == ctx["type_line"] and ctx["type"] == "ACCEPT"
                and sha256(condition.encode("ascii")).hexdigest() ==
                    block["condition_expression_decoded_cp950_UTF8_sha256"]
                and positions(debit,debit[0],"DelItem",context) == block["item_numeric_refs"]["DelItem"] == [item],
                "shared list with wrong obligation")
        contacts.append(dict(script=path, section=ordinal, line=number, debit=item, floors=floors))
    random_stops = sum(t[0][-1][4] == "_NPC_RandItemGet" for t in decisions["trials"])
    require(random_stops == 34 and decisions["summary"]["verified_returns"] == 0
            and variants["summary"]["inputs"] == 111 and variants["summary"]["verified_service_returns"] == 0
            and not any(d["limits"]["service_return"] for d in (decisions,variants))
            and not decisions["limits"]["award"] and not decisions["limits"]["rollback"]
            and not variants["limits"]["reward"] and not variants["limits"]["native_rollback"],
            "service evidence changed")
    return dict(physical_fields=len(lines), matched_declarations=len(matched), unique_arguments=len(hashes),
                shared_twenty_positions=contacts, random_stops=random_stops, variant_inputs=111,
                verified_returns=0, rollback_proven=False)


def service_scope(physical, catalogue):
    return crosscheck(physical, catalogue,
        evidence.pinned("STONEAGE-QUEST-REQUEST-RANDOM-OPERANDS-20261226.json",
                        "105b601ec0b800e923c608720fd09730533d1327"),
        evidence.pinned("STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json",
                        "dd110114ec810447b541d713a0fba389a13abc53"),
        evidence.pinned("STONEAGE-QUEST-REQUEST-SERVICE-VARIANTS-20261226.json",
                        "dd481eda6c1f2e6e6e869379361c1c2b21420b0d"))


def report():
    physical = evidence.pinned(*TRANSFER)
    catalogue = evidence.pinned(*evidence.PINS["catalogue"])
    result = compare(physical, evidence.pinned(*EARLY), catalogue, index(physical), evidence.voucher_visits())
    result["service_scope"] = service_scope(physical, catalogue)
    return result


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
