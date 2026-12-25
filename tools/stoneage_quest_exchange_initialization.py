"""Join public mixed25 item rows to the seven exchange probes.

The input table records template values. The old CPU experiment intercepted
creation and insertion, so it cannot supply a newly created item's fields.
This audit needs no private files and never constructs a game item.
"""
from collections import Counter, defaultdict
import json

from tools.stoneage_itemset_schema_probe import INDEX
from tools.stoneage_quest32_module_audit import REC, ROOT, git_blob
from tools.stoneage_quest_exchange_inputs import EXPECTED, FOCUS, focus_hashes, require

BOUNDARIES = "STONEAGE-QUEST-EXCHANGE-BOUNDARIES-20261225.json"
SCHEMA = "STONEAGE-25-ITEMSET-SCHEMA-R1.txt"
SHARD = "item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-02-R1.json"
PINS = {
    BOUNDARIES: "a6ff4eac7a46b3353953d50b690956581073e43a",
    SCHEMA: "a4ed02392719999fd56ba4adfffde68f0bde0622",
    SHARD: "b91bc8335db508998f4595144ce371979ea8c849",
}


def read(name):
    raw = (ROOT / REC / name).read_bytes()
    require(git_blob(raw) == PINS[name], "exchange evidence changed")
    return raw.decode("utf-8")


def check_columns(inputs, schema):
    table = inputs["table"]
    size, sha = EXPECTED["data/itemset.txt"]
    require(inputs["setup_sha256"] == EXPECTED["setup.cf"][1]
            and inputs["itemset_sha256"] == sha, "configured table changed")
    lines = set(schema.splitlines())
    require({f"ITEMSET_CONFIG|itemset{n}file|data/itemset.txt" for n in range(3, 7)} <= lines
            and f"FILE|itemset.txt|bytes={size}|sha256={sha}|rows=13252|active=1|wrong_width=0|id_duplicates=0"
            in lines, "different itemset configuration")
    require((table["physical"], table["unmarked"], table["marked_ids"]) ==
            (13254, 13252, [13031, 19549]), "item table populations")
    for key in ("initfunc", "upinums", "campile"):
        column = table["columns_one_based"][key]
        prefix = f"COLUMN_STAT|itemset.txt|{column}|{key}|"
        matches = [s.split("|") for s in lines if s.startswith(prefix)]
        require(column == INDEX[key] + 1 and len(matches) == 1, "column identity")
        stats = dict(v.split("=", 1) for v in matches[0][5:])
        physical = table["physical_counts"][key]
        # The independently parsed active rows omit the two marked rows.
        require(physical["blank"] == int(stats["empty"]) + 2
                and physical.get("1", 0) == int(stats["integer"])
                and stats["text"] == stats["invalid"] == "0"
                and (key != "campile" or stats["min"] == stats["max"] == "1"),
                "physical and active column counts disagree")


def reconcile(receipt, shard):
    inputs = receipt["inputs"]
    require(not any(receipt["limits"].values()) and not inputs["limits"]["item_initialization_verified"]
            and not inputs["limits"]["stacking_verified"], "unsupported runtime inference")
    require(shard["source_itemset_rows_sha256_provenance"] == inputs["itemset_sha256"]
            and shard["column_labels"][1:4:2] ==
            ["source_a_complete_row_sha256_if_present", "source_a_image_no_if_present"],
            "wrong source table or column order")
    # The cost/type/level columns in this separate shard belong to the
    # alternate table. Never use them to fill the configured table.
    primary = {r[0]: (r[1], r[3]) for r in shard["rows"]}
    rows = {r["id"]: r for r in inputs["table"]["items"]}
    files = {s["sha256"]: s for s in inputs["files"] if s["focus"]}
    observations = {r["script_sha256"]: r for r in receipt["observations"]}
    require(len(primary) == len(shard["rows"]) and len(rows) == len(inputs["table"]["items"])
            and files.keys() == observations.keys() and len(files) == len(receipt["observations"]) == 7,
            "ambiguous source identities")
    roles = defaultdict(set)
    totals = defaultdict(Counter)
    for sha, script in files.items():
        observation = observations[sha]
        q = script["focus"]
        require(observation["group"] == q, "script group mismatch")
        required, debited, awarded = set(), set(), set()
        for section in script["sections"]:
            required.update(t[1] for t in section["predicate_ITEM"])
            debited.update(t[0] for t in section["DelItem"])
            awarded.update(t[0] for t in section["GetItem"])
        require(required == debited and len(awarded) == 1, "ambiguous exchange roles")
        roles[q, "input"].update(required)
        roles[q, "output"].update(awarded)
        # Attribution is possible only because every measured acceptance in
        # this script refers to the same output ID. Count one field-8 pass.
        counts = observation["counts"]
        require(counts["direct"] == sum(n for i, _, n in observation["selected_branch_states"]
                                        if i in {s["ordinal"] for s in script["sections"]}),
                "unattributed acceptance")
        totals[next(iter(awarded))].update(requests=counts["factory_requests"],
                                          stub_insertions=counts["inserted_by_stub"])
    by_id = {}
    for q in FOCUS:
        wanted, rewards = roles[q, "input"], roles[q, "output"]
        require(wanted.isdisjoint(rewards) and sorted(wanted | rewards) == inputs["focus_item_ids"][q],
                "focus roles drift")
        prior = focus_hashes(q)
        for i in sorted(wanted | rewards):
            r = rows[i]
            require(i not in by_id and primary.get(i) == (r["sha256"], r["imagenumber"])
                    and r["sha256"] == prior.get(i), "item identity mismatch")
            require(r["type"] == 16 and r["level"] == 0 and r["initfunc_present"] is False
                    and r["upinums"] is None and r["campile"] is None, "template evidence changed")
            by_id[i] = dict(group=q, role="output" if i in rewards else "input",
                            configured_line=r["line"], **totals.get(i, {}))
    require(len(by_id) == 11 and len(totals) == 5
            and sum(t["requests"] for t in totals.values()) == receipt["base_counts"]["factory_requests"]
            and sum(t["stub_insertions"] for t in totals.values()) == receipt["base_counts"]["inserted_by_stub"],
            "item request totals")
    return dict(items=by_id, raw_type=16, raw_level=0, blank_columns_one_based=[7, 25, 26],
                descriptor_labels="descendant_94_column_projection",
                synthetic_fields=receipt["protocol"]["read_counts_fields"],
                unresolved=["native_factory_defaults", "field_8_table_mapping", "stack_limit",
                            "legal_equipment_slots", "historical_type_label"])


def audit():
    receipt = json.loads(read(BOUNDARIES))
    check_columns(receipt["inputs"], read(SCHEMA))
    return reconcile(receipt, json.loads(read(SHARD)))


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, sort_keys=True))
