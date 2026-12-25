"""Check numeric item initialization for five handoffs and the Q28 precursor.

Reuse the isolated reader, constructor and array readback. This probe never
inserts items into a character or dispatches item functions.
"""
import argparse
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_factory_probe import FIELDS, PRIOR, ROLLS, ItemProbe
from tools.stoneage_quest_exchange_initialization import BOUNDARIES, read
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, digest
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest as trace_digest, symbols

SECTIONS = (
    ("giiru/event/garunaev3", 0), ("giiru/event/garunaev6", 0),
    ("jaruga/event/20501ev2", 1), ("jaruga/event/event01_2", 2),
    ("sainasu/event/nevent02_2", 0), ("sainasu/event/nevent02_3", 0),
)
# Fresh arrays keep the ten new templates separate from the two repeated
# Q28 controls. A single batch of 24 calls failed the final registration check.
BATCHES = ((1264, 1982, 1983, 1984, 2414, 2463, 2464, 2503, 2504, 2506), (2446, 2449))


def selected_rows():
    inputs = json.loads(read(BOUNDARIES))["inputs"]
    require(inputs["itemset_sha256"] == EXPECTED["data/itemset.txt"][1], "table binding")
    files = {s["original_sha256"]: s["path"] for s in frozen_catalogue()["source_scripts"]}
    index = {(files[f["sha256"]], s["ordinal"]): s for f in inputs["files"] for s in f["sections"]}
    need, debit, award = set(), set(), set()
    for key in SECTIONS:
        row = index[key]
        require(not any(term[3] for term in row["predicate_ITEM"]), "unexpected negation")
        need.update(term[1] for term in row["predicate_ITEM"])
        debit.update(item for item, _ in row["DelItem"])
        award.update(item for item, _ in row["GetItem"])
    ids = need | debit | award
    require(debit <= need and need - debit == {1982, 2414} and debit & award == {2449}
            and ids == set().union(*BATCHES), "handoff item roles")
    table = inputs["table"]["items"]
    rows = {r["id"]: r for r in table if r["id"] in ids}
    require(len(table) == 63 and len(rows) == 12 and all(
        not r["initfunc_present"] and r["upinums"] is None and r["campile"] is None
        for r in rows.values()), "handoff source rows")
    return rows


def receipt(records, arrays):
    return dict(schema="stoneage.quest.exchange.handoff.items.r1", previous_blob=PRIOR,
                itemset_sha256=EXPECTED["data/itemset.txt"][1], exe_sha256=EXE_EXPECTED_SHA,
                fields=list(FIELDS), random_stubs=list(ROLLS), batches=list(map(list, BATCHES)),
                row=["id", "table", "trials"], trial=["before_registration", "registered_readback"],
                originals=records, array_checks=arrays, fresh_array_per_batch=True, full_table_loaded=False,
                actor_inventory=False, item_callbacks_bound=False, legal_stack_limit_verified=False)


def verify(report):
    rows = selected_rows()
    expected = []
    for batch in BATCHES:
        for item in batch:
            require(item in rows, "missing template")
            values = [item, 1, 0]
            expected.append([item, values, [[values, values] for _ in ROLLS]])
    arrays = [dict(size=24, returned=list(range(2, 24)) + [1, 0xffffffff], complete=False),
              dict(size=25, returned=list(range(2, 25)) + [1], complete=True, records_sha256=trace_digest(expected))]
    require(json.dumps(report, sort_keys=True) == json.dumps(receipt(expected, arrays), sort_keys=True),
            "handoff initialization or scope changed")


def run(root):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    lines = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]).splitlines()
    rows = {}
    for item, ref in selected_rows().items():
        line = lines[ref["line"] - 1]
        require(digest(line) == ref["sha256"], "physical item row changed")
        rows[item] = line
    functions = symbols(raw)
    records = []
    for ids in BATCHES:
        subset = {item: rows[item] for item in ids}
        records.extend(ItemProbe(raw, functions, subset).measure(ids))
    # Hold IDs, order and random responses constant. Only the test array size changes.
    # Do not read an invalid slot or reinterpret the failed call as an inventory limit.
    ids = BATCHES[0] + BATCHES[1]
    combined = {item: rows[item] for item in ids}
    small = ItemProbe(raw, functions, combined)
    try:
        small.measure(ids)
    except ValueError as error:
        if str(error) != "registration" or small.registration_slots[-1:] != [0xffffffff]:
            raise
    else:
        raise ValueError("unexpected full registration")
    larger = ItemProbe(raw, functions, combined)
    together = larger.measure(ids, array_size=25)
    require(together == records, "batch-dependent values")
    arrays = [dict(size=24, returned=small.registration_slots, complete=False),
              dict(size=25, returned=larger.registration_slots, complete=True, records_sha256=trace_digest(together))]
    report = receipt(records, arrays)
    verify(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, indent=1))
