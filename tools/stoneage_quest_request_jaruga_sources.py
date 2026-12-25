"""Bound the evidence for item 2468. No inferred drop, sale or harvest."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools import stoneage_item05_shop_stock as stock
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report

ITEM = 2468
OWNER = "jaruga/event/20501ev5"
STOCK = "27f353ce83fe8b8c5f89da633f7456c666d448b4"
TABLE = (4281, "16bbcdf8da99e720744a94b4524b89f7ac137c1950fd52cb8a32467a4392f9d7")
ITEM_TABLES = {
    "itemset.txt": (3392473, "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688"),
    "itemset0710.txt": (3668487, "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb"),
}
TOKENS = re.compile(rb"(?<![0-9])2468(?![0-9])")
TRAILER = re.compile(rb"\s(\d+)\s+(?:\d+,\d+,\d+\s+){4}G(\d+)(?:I(\d+(?:,\d+)*))?\s*$")
HITS = [[n, 22276, 30000, 2] for n in (2, 14, 26)]


def _trailer(raw):
    # Only the trailing structural groups are compared. The numeric G and
    # I fields alone do not establish which party gives or receives anything.
    rows, hits = [], []
    for number, line in enumerate(raw.splitlines(), 1):
        m = TRAILER.search(line)
        require(m is not None, "unsupported table layout")
        key, amount = int(m[1]), int(m[2])
        items = tuple(map(int, m[3].split(b","))) if m[3] else ()
        rows.append((key, amount, items))
        if ITEM in items:
            hits.append([number, key, amount, items.count(ITEM)])
    require(len(rows) == 36 and len({r[0] for r in rows}) == 12
            and rows[:12] == rows[12:24] == rows[24:] and hits == HITS and len(TOKENS.findall(raw)) == 6,
            "unverified material tokens")
    return hits


def _inventory(doc):
    entries = doc["ordered_argument_tokens"]
    linked = set(entries) & {r["argument_path"] for r in doc["creations"]}
    require(doc["source_archive_sha256"] == CARRIER and len(entries) == 224 and len(linked) == 184
            and not doc["native_server_executed"], "shop scope")
    counts = Counter()
    for row in entries.values():
        for token in row["tokens"]:
            if type(token) is int:
                counts["explicit_tokens"] += 1
            else:
                require(type(token) is list and len(token) == 2 and all(type(n) is int for n in token)
                        and 0 <= token[0] <= token[1] < 100000, "invalid interval")
                counts["range_tokens"] += 1
        for _, value, _ in stock.occurrences(row["tokens"]):
            require(value != ITEM, "possible shop source")
            counts["expanded_occurrences"] += 1
    require(counts == dict(explicit_tokens=1588, range_tokens=136, expanded_occurrences=2385),
            "partial shop projection")
    return dict(counts, files=len(entries), linked=len(linked), unlinked=len(entries)-len(linked), hits=0)


def _grants(cat):
    rows = cat["source_event_blocks"]
    hits, unknown, grants = Counter(), [], Counter()
    require(len(rows) == 1349 and len(cat["source_scripts"]) == 295, "catalogue scope")
    for row in rows:
        for op in ("GetItem", "GetRandItem"):
            if op in row["source_operations"]:
                grants[op] += 1
            if op in row["has_noninteger_operation_arguments"]:
                unknown.append([row["script_path"], row["script_block_ordinal"], op])
        for key, ids in row["item_numeric_refs"].items():
            if ITEM in ids:
                require(row["script_path"] == OWNER and key in ("predicate_ITEM", "DelItem"),
                        "new material reference")
                hits[key] += 1
    require(hits == dict(predicate_ITEM=16, DelItem=14) and grants == dict(GetItem=420, GetRandItem=50)
            and unknown == [["quiz/equiz_03", 0, "GetRandItem"]], "unreviewed source coverage")
    return dict(scripts=len(cat["source_scripts"]), sections=len(rows), operations=dict(grants),
                references=dict(hits), numeric_grant_hits=0, unresolved=unknown)


def _originals(root, definitions, inventory):
    raw = checked(root, "data/bmitem.txt", TABLE)
    _trailer(raw)
    for r in definitions:
        table = checked(root, "data/" + r["table"], ITEM_TABLES[r["table"]])
        line = table.splitlines()[r["row"]-1]
        require(sha256(line).hexdigest() == r["sha256"] and len(line.split(b",")) == 94
                and int(line.split(b",")[16]) == ITEM, "not the item ID column")
    mentions, args = {}, {}
    files = read(NPC)["source_files"]
    require(len(files) == len({r[0] for r in files}) == 2205, "unverified NPC scope")
    for path, size, pin, *_ in files:
        data = checked(root, "data/npc/" + path, (size, pin))
        count = len(TOKENS.findall(data))
        if count:
            mentions[path] = count
        record = stock.parse_argument(data)
        if record is not None:
            args[path] = record
    require(mentions == {OWNER: 30} and args == inventory["ordered_argument_tokens"], "NPC material scope")


def report(root=None):
    inventory = _load(stock.REPORT.name, STOCK)
    item, = [r for r in _report("16")["items"] if r["item_id"] == ITEM]
    definitions = item["source_rows"]
    require([(r["table"], r["row"], r["columns"]) for r in definitions] ==
            [("itemset.txt", 2051, 94), ("itemset0710.txt", 2446, 94)]
            and len({r["sha256"] for r in definitions}) == 1, "item identity")
    if root is not None:
        _originals(Path(root).resolve(), definitions, inventory)
    return dict(schema="stoneage.quest.request-jaruga-sources.r1", item=ITEM, stock_blob=STOCK,
                definition_sha256=definitions[0]["sha256"], inventory=_inventory(inventory),
                scripts=_grants(frozen_catalogue()), private_scope=dict(npc_files=2205, numeric_hits=30,
                    sole_npc_argument=OWNER, other_table="bmitem.txt", sha256=TABLE[1],
                    columns=["row", "key", "G_value", "matching_I_tokens"], rows=HITS),
                limits=dict(source_exhaustive=False, transfer_direction=False, natural_supply=False,
                            commerce_enabled=False, material_awarded=False, production_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))
