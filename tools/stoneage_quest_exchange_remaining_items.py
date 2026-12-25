"""Numeric initialization of items referenced by the 24 pending PC sections.

The original table reader, constructor and registry run against short private
row sets. Conditions requiring absence are recorded separately. No real actor,
item function, player inventory, save or game process participates.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, require
from tools.stoneage_quest_exchange_factory_probe import FIELDS, PRIOR, ROLLS, ItemProbe
from tools.stoneage_quest_exchange_handoff_sources import SITE_BLOB, SITE_RECEIPT
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, digest
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest as trace_digest, symbols
from tools.stoneage_quest_exchange_sites import BOUNDARIES, _load

# Compare the two array sizes with the same low-ID inputs, one per flag value.
CONTROLS = (2414, 11863)


def selected():
    old = _load(SITE_RECEIPT, SITE_BLOB)
    inputs = _load(BOUNDARIES, PRIOR)["inputs"]
    require(old["carrier_sha256"] == inputs["carrier_sha256"] == CARRIER
            and inputs["itemset_sha256"] == EXPECTED["data/itemset.txt"][1], "item carrier")
    names = {s["original_sha256"]: s["path"] for s in frozen_catalogue()["source_scripts"]}
    source = {(names[f["sha256"]], s["ordinal"]): s for f in inputs["files"] for s in f["sections"]}
    matrix = old["matrix"]["rows"]
    by_key = {(r["path"], r["ordinal"]): r for r in matrix}
    require(len(by_key) == len(matrix) == 51 and by_key.keys() == source.keys(), "section set")
    roles = dict(positive=set(), negative=set(), deletion=set(), reward=set())
    other, priors = set(), Counter()
    for key, r in by_key.items():
        s = source[key]
        require(s["section_sha256"] == r["section_sha256"] and s["prior"] == r["prior"], "section identity")
        needed = r["decision"] == "no_window_evidence" and r["prior"] != "fixture"
        if needed:
            require(r["windows"] == 0, "already measured section")
            priors[r["prior"]] += 1
        for _, item, _, negated in s["predicate_ITEM"]:
            target = roles["negative" if negated else "positive"] if needed else other
            target.add(item)
        for field, role in (("DelItem", "deletion"), ("GetItem", "reward")):
            target = roles[role] if needed else other
            target.update(item for item, _ in s[field])
    require(priors == {"missing_detail": 21, "implicit_or_complex_deletion": 2, "mixed_alternatives": 1},
            "remaining decisions")
    ids = set.union(*roles.values())
    table = {r["id"]: r for r in inputs["table"]["items"]}
    require(len(ids) == 43 and len(table) == 63 and ids | other == table.keys() and ids & other == {2414},
            "remaining item coverage")
    rows = {i: table[i] for i in sorted(ids)}
    require(all(not r["initfunc_present"] and r["upinums"] is None and r["campile"] in (None, 1)
                for r in rows.values()), "unexpected template values")
    return rows, {k: sorted(v) for k, v in roles.items()}


def batches(rows):
    # Original allocation scales with the highest ID. Leave the existing
    # scratch bounds intact and keep 185xx in independent single-row arrays.
    regular = [i for i in sorted(rows) if i < 12000]
    for start in range(0, len(regular), 6):
        yield 24, regular[start:start+6]
    for item in sorted(rows):
        if item >= 12000:
            yield 4, [item]


def expected(item, row):
    values = [item, 1, row["campile"] or 0]
    return [item, values, [[values, values] for _ in ROLLS]]


def build(rows, roles, measure):
    data = []
    for size, ids in batches(rows):
        records, slots = measure(size, ids)
        require(slots == list(range(2, 2 + len(ids) * len(ROLLS))) and max(slots) < size, "array slots")
        require(records == [expected(i, rows[i]) for i in ids], "item readback")
        data.extend(records)
    by_item = {record[0]: record for record in data}
    require(len(data) == len(rows) and by_item.keys() == rows.keys(), "registration coverage")
    for i in CONTROLS:
        records, slots = measure(4, [i])
        require(slots == [2, 3] and records == [by_item[i]], "array control")
    return dict(schema="stoneage.quest.exchange.remaining.items.r1", site_blob=SITE_BLOB,
                previous_blob=PRIOR, exe_sha256=EXE_EXPECTED_SHA, itemset_sha256=EXPECTED["data/itemset.txt"][1],
                roles=roles, fields=list(FIELDS), random_stubs=list(ROLLS),
                batches=[[size, ids] for size, ids in batches(rows)], small_array_controls=list(CONTROLS),
                registrations=len(data) * len(ROLLS), control_registrations=len(CONTROLS) * len(ROLLS),
                records_sha256=trace_digest(data), row_sha256=trace_digest([[i, r["sha256"]] for i, r in rows.items()]),
                # All three stages and both fixed random returns were checked above.
                field8_one=[i for i, table, _ in data if table[1] == 1],
                field9_one=[i for i, table, _ in data if table[2] == 1],
                fresh_arrays=True, full_table_loaded=False, item_callbacks_bound=False,
                actor_inventory=False, stacking_verified=False, delivery_verified=False)


def verify(report):
    rows, roles = selected()

    def projection(size, ids):
        require(len(ids) * len(ROLLS) + 2 <= size, "projection array size")
        return [expected(i, rows[i]) for i in ids], list(range(2, 2 + len(ids) * len(ROLLS)))

    require(trace_digest(report) == trace_digest(build(rows, roles, projection)), "remaining item evidence")


def run(root):
    root = Path(root).resolve()
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    lines = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]).splitlines()
    rows, roles = selected()
    original = {i: lines[r["line"] - 1] for i, r in rows.items()}
    require(all(digest(original[i]) == r["sha256"] for i, r in rows.items()), "physical item identity")
    functions = symbols(raw)

    def measure(size, ids):
        probe = ItemProbe(raw, functions, {i: original[i] for i in ids})
        return probe.measure(ids, array_size=size), probe.registration_slots

    report = build(rows, roles, measure)
    verify(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    print(json.dumps(run(parser.parse_args().root), sort_keys=True, separators=(",", ":")))
