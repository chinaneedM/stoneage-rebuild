"""Can the identified grants introduce the first item in the credit family?

Test only explicit positive operands. Ignore travel, level, priority, keyword,
deletion and all negative tests in the generous closure. An introduced item
is a possibility in this relaxation, never proof of simultaneous possession.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_request_income as income
from tools import stoneage_quest_request_credit as credit
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest

FAMILY = frozenset(range(2708, 2719))


def _expression(row):
    refs = row["item_numeric_refs"]
    operands = refs["predicate_ITEM"]
    require(operands == sorted(set(operands)) and set(operands) <= FAMILY and operands,
            "invalid operand set")
    if row["script_path"] == credit.probe.SINK:
        require(set(operands) == FAMILY, "credit item coverage")
        if row["script_block_ordinal"] == 0:
            clauses = tuple(((2708, x), ()) for x in operands[1:])
        else:
            clauses = (((2708,), tuple(operands[1:])),)
    else:
        clauses = tuple(((n,), ()) for n in operands)
    # The public condition digest distinguishes ITEM= from ITEM!=.
    expr = ",".join("LV>0" + "".join(f"&ITEM={n}" for n in yes) +
                    "".join(f"&ITEM!={n}" for n in no) for yes, no in clauses)
    require(sha256(expr.encode("ascii")).hexdigest() == row["condition_expression_decoded_cp950_UTF8_sha256"],
            "unverified comparisons")
    return expr, clauses


def _closure(rules, initial):
    have = set(initial)
    while True:
        added = {item for choices, item in rules if any(set(needs) <= have for needs in choices)} - have
        if not added:
            return sorted(have & FAMILY)
        have.update(added)


def _rules(blocks, originals=None):
    rules, payments = [], []
    for b in blocks:
        refs = b["item_numeric_refs"]
        credit_row = b["script_path"] == credit.probe.SINK and b["script_block_ordinal"] == 0
        outputs = (set(refs.get("GetItem", [])) | set(refs.get("GetRandItem", []))) & FAMILY
        if not (credit_row or outputs):
            continue
        expression, clauses = _expression(b)
        if originals is not None:
            require(originals[b["script_path"]][b["script_block_ordinal"]] == expression.encode("ascii"),
                    "private condition mismatch")
        positive = tuple(yes for yes, _ in clauses)
        require(all(set(needs) & FAMILY for needs in positive), "unconditional source")
        if credit_row:
            require(refs["GetStone"] == [1149] and not outputs, "credit operands")
            payments.extend(positive)
        else:
            output, = outputs
            require(refs["GetItem"] == [output] and not refs.get("GetRandItem"), "unknown grant form")
            rules.append((positive, output))
    require(len(rules) == 39 and len(payments) == 10 and {v for _, v in rules} == FAMILY
            and sum(v == 2708 for _, v in rules) == 6, "item producer coverage")
    return rules, payments


def report(root=None):
    owners, blocks = income._catalogue()
    floor_sets = income.floor_sets()
    possible = floor_sets[155]
    candidates = [b for b in blocks if owners[b["script_path"]] & possible]
    require(len(candidates) == 327 and not any(set(b["has_noninteger_operation_arguments"])
            & {"GetItem", "GetRandItem"} for b in candidates), "ambiguous item source")
    paths = {b["script_path"] for b in candidates if
             FAMILY.intersection(b["item_numeric_refs"].get("GetItem", []))}
    require(len(paths) == 7, "unexpected script count")
    actual = None
    if root is not None:
        root, actual = Path(root).resolve(), {}
        for f in frozen_catalogue()["source_scripts"]:
            name = f["path"]
            if name in paths:
                data = checked(root, "data/npc/" + name, (f["original_size"], f["original_sha256"]))
                actual[name] = [v[6:] for v in data.splitlines() if v.startswith(b"EVENT:")]
        require(set(actual) == paths, "private grant coverage")
    rules, payment = _rules(candidates, actual)
    direct = [r for r in rules if r[1] == 2708]
    initial = income.income_report(possible)["inputs"]["after_origin"]
    require(initial == [2414] and not _closure(rules, initial), "first credit item reachable")
    reachable = _closure(rules, initial + [2708])
    require(set(reachable) == FAMILY and all(len(need) == 2 and 2708 in need for need in payment),
            "relaxed positive control")
    return dict(schema="stoneage.quest.request-materials.r1", credit_blob=credit.BLOB,
                floor_set_sha256=digest(sorted(possible)), sections=len(candidates),
                scripts=len(paths), grant_sections=len(rules), grant_choices=sum(len(r[0]) for r in rules),
                grants_2708=len(direct), payment_choices=len(payment), rules_sha256=digest([rules, payment]),
                initial=initial, introduced=[], with_artificial_2708=reachable,
                limits=dict(all_item_sources=False, simultaneous_possession=False, item_debit_verified=False,
                            original_execution=False, natural_funding=False, production_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))
