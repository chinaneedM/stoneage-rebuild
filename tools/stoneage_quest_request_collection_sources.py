"""Bound the seven missing material sources for requests 13 and 45.

The configured and alternate tables are compared by physical row and column.
Encounter field labels follow the existing project projection. No selection,
drop, encounter, purchase or player operation is executed.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools import stoneage_item05_shop_stock as stock
from tools import stoneage_quest_exchange_initialization as index
from tools import stoneage_quest_request_collections as events
from tools.stoneage_itemset_schema_probe import INDEX
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_jaruga_sources import ITEM_TABLES, STOCK, TABLE

MISSING = (2428, 2429, 2430, 2760, 2761, 2762, 2763)
FOCUS = tuple(sorted((*MISSING, 2431, 2450, 2764, 2765)))
TOKEN = re.compile(rb"(?<![0-9])(?:" + b"|".join(str(i).encode() for i in FOCUS) + rb")(?![0-9])")
TABLES = {
    "enemy.txt": (222463, "cc7418d3b6726f1c458fef9e44a24696d05f076b67c62a56ed2293e26ae63bb6"),
    "enemy2.txt": (153425, "507f173136b7f070e4a09bff4e067b3aada9ae8e49cfc99605dd67a57d6c1ba5"),
    "group1.txt": (70176, "4a02f2a3fa3d2dcf5589d8a2a560313c35d5a0a7e5e0589cc8df5f7df159ea8f"),
    "group.txt": (68201, "58f722822f5bd95070297092d106622f236f54a1cb1ee5865c91d90210295eac"),
}
NO_TOKENS = {
    "bmitem.txt": TABLE,
    "gambleitems.txt": (577, "5a1a4b38e78c04b9d6f1986521e810202ea48ee2f18f3fbf36c5aed7bf4064bf"),
    "itematom.txt": (775, "daa13fe6d218e09e36f00a06202b6ed089e13d9acc09ffac7769835925899cfa"),
    "jobdaily.txt": (7929, "5a1cb35c35b09ce78f83934a3ec5782918f2dc5cb5c9fa572618b2ecb36613bd"),
    "mission.txt": (273, "da94578048e1f464703479658807d00cf75d30ae003872d5abfb0823e4f08242"),
}
# Physical line, variant ID, first item reference. The last pair is reversed.
VARIANTS = ((352, 513, 2428), (353, 514, 2429), (354, 515, 2430), (937, 1305, 2760),
            (938, 1306, 2761), (939, 1307, 2763), (940, 1308, 2762))
# Physical line, group ID, two item operands, first variant reference.
GROUPS = ((588, 711, 2764, 2760, 1305), (589, 712, 2764, 2761, 1306),
          (590, 713, 2764, 2763, 1307), (591, 714, 2764, 2762, 1308))
OTHER_IDS = [(1892, 4, 2428), (1893, 4, 2429), (1894, 4, 2430), (1895, 4, 2431), (1913, 4, 2450)]
OTHER_REFS = [(985, 6, 2431), (986, 6, 2431), (989, 6, 2429), (991, 6, 2430),
              (1090, 9, 2428), (1109, 5, 2450)]


def _roles(data):
    result = []
    for n, issued, rest, reward in ((13, 2431, MISSING[:3], 2450), (45, 2764, MISSING[3:], 2765)):
        obs = data["observations"][str(n)]
        request = obs["request"]
        final = obs["matrix"][str(events.FULL[n])]
        require(data["mask_bits"][str(n)] == [issued, *rest] and request["requested"] == [issued]
                and request["post"][0] == [[5, issued]] and final["requested"] == [reward],
                "issued material or reward changed")
        if n == 13:
            require(obs["matrix"]["0"]["requested"] == [issued]
                    and obs["matrix"]["14"]["post"] == final["post"]
                    and final["post"][0] == [[5, reward]], "replacement or independent input")
        else:
            require(final["stop"] == events.SERVICE and "post" not in final, "unverified service result")
        result.append(dict(event=n, issued=issued, missing=list(rest), reward_reference=reward,
                           supplied_reward_post="post" in final))
    return result


def _scripts(cat):
    blocks = cat["source_event_blocks"]
    refs, unknown, grants = {}, [], Counter()
    for b in blocks:
        name, i = b["script_path"], b["script_block_ordinal"]
        for op in ("GetItem", "GetRandItem"):
            if op in b["source_operations"]:
                grants[op] += 1
            if op in b["has_noninteger_operation_arguments"]:
                unknown.append([name, i, op])
        for key, values in b["item_numeric_refs"].items():
            hits = [v for v in values if v in FOCUS]
            if hits:
                require(all(type(v) is int for v in hits) and (name, i, key) not in refs, "material ID")
                refs[name, i, key] = hits
    a, b = events.PATHS[13], events.PATHS[45]
    require(len(blocks) == 1349 and len(cat["source_scripts"]) == 295
            and grants == dict(GetItem=420, GetRandItem=50)
            and unknown == [["quiz/equiz_03", 0, "GetRandItem"]] and refs == {
                (a, 0, "predicate_ITEM"): [2428, 2429, 2430], (a, 0, "DelItem"): [2428, 2429, 2430, 2431],
                (a, 0, "GetItem"): [2450], (a, 1, "predicate_ITEM"): [2431],
                (a, 1, "GetItem"): [2431], (a, 2, "GetItem"): [2431],
                (b, 0, "predicate_ITEM"): [2760, 2761, 2762, 2763, 2764],
                (b, 0, "DelItem"): [2760, 2761, 2762, 2763, 2764],
                (b, 0, "GetItem"): [2765], (b, 1, "GetItem"): [2764],
            }, "different source or unresolved grant")
    return dict(scripts=295, blocks=len(blocks), grant_sections=dict(grants), unresolved=unknown,
                missing_grants=0, explicit=[[name, i, ids[0]] for (name, i, op), ids in sorted(refs.items())
                                            if op == "GetItem"])


def _inventory(doc):
    args = doc["ordered_argument_tokens"]
    linked = set(args) & {r["argument_path"] for r in doc["creations"]}
    require(doc["source_archive_sha256"] == CARRIER and len(args) == 224 and len(linked) == 184,
            "shop scope")
    count = 0
    for record in args.values():
        for _, item, _ in stock.occurrences(record["tokens"]):
            require(type(item) is int and item not in FOCUS, "possible stock source")
            count += 1
    require(count == 2385, "shop projection")
    return dict(lists=len(args), linked=len(linked), occurrences=count, hits=0)


def _definitions(shard):
    require(shard["source_itemset_rows_sha256_provenance"] == ITEM_TABLES["itemset.txt"][1]
            and shard["source_itemset0710_rows_sha256_provenance"] == ITEM_TABLES["itemset0710.txt"][1]
            and shard["column_labels"][:3] == ["item_id", "source_a_complete_row_sha256_if_present",
                                               "source_b_complete_row_sha256"]
            and (INDEX["id"], INDEX["cost"]) == (16, 18), "item table columns")
    rows = [r for r in shard["rows"] if r[0] in FOCUS]
    require(tuple(r[0] for r in rows) == FOCUS and all(type(r[0]) is int and r[1] == r[2]
            and re.fullmatch("[0-9a-f]{64}", r[1]) for r in rows), "item definitions")
    return [[r[0], r[1]] for r in rows]


def _cells(raw, width):
    """Keep column identity and reject unclassified whole-number hits."""
    hits = []
    for i, line in enumerate(raw.splitlines(), 1):
        if not line:
            continue
        fields = line.split(b",")
        require(len(fields) == width, "column shift")
        hits.extend((i, j, int(v)) for j, v in enumerate(fields, 1) if v.isdigit() and int(v) in FOCUS)
    require(Counter(v for _, _, v in hits) == Counter(map(int, TOKEN.findall(raw))), "unclassified token")
    return hits


def _check_numeric(name, raw):
    lines = raw.splitlines()
    if name in ("enemy.txt", "enemy2.txt"):
        prefix = 3 if name == "enemy.txt" else 2
        other = OTHER_IDS if prefix == 3 else []
        require(_cells(raw, prefix + 31) == [(i, prefix + 12, item) for i, _, item in VARIANTS] + other
                and all(int(lines[i-1].split(b",")[prefix]) == key for i, key, _ in VARIANTS),
                "variant item reference")
    else:
        require(name in ("group.txt", "group1.txt") and _cells(raw, 24) ==
                [(i, col, item) for i, _, a, b, _ in GROUPS for col, item in ((3, a), (4, b))] + OTHER_REFS
                and all(tuple(map(int, lines[row[0]-1].split(b",")[1:5])) == row[1:] for row in GROUPS),
                "group item or variant reference")
        _group_links(lines)


def _group_links(lines):
    # Only columns 5..14 of the group layout are variant references.
    keys = {key for _, key, _ in VARIANTS}
    links = [(i, j, int(v)) for i, line in enumerate(lines, 1)
             for j, v in enumerate(line.split(b",")[4:14], 5) if v.isdigit() and int(v) in keys]
    require(links == [(row[0], 5, row[-1]) for row in GROUPS], "variant linkage")


def _owners(npc):
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    result = []
    for i, floor in enumerate((10701, 10703, 10705)):
        name = f"100/sb_nusu{i+1}.arg"
        actor = rows["100/sb_nusu.create", i]
        template = ("100/sb_nusu.template", i)
        require(actor[5] == floor and actor[13] == [list(template)] and actor[15][0][0] == name
                and templates[template][3:5] == [actor[11], "NPCEnemy"], "indirect NPC source")
        result.append([name, floor, 2431])
    return result


def _originals(root, definitions, inventory, npc, owners):
    setup = checked(root, "setup.cf", EXPECTED["setup.cf"]).splitlines()
    for field, filename in ((b"enemyfile", b"enemy.txt"), (b"groupfile", b"group1.txt")):
        require([s for s in setup if s.startswith(field + b"=")] == [field + b"=./data/" + filename],
                "configured file")
    for name, pin in TABLES.items():
        _check_numeric(name, checked(root, "data/" + name, pin))
    for name, pin in NO_TOKENS.items():
        require(not TOKEN.search(checked(root, "data/" + name, pin)), "additional table reference")
    for name, pin in ITEM_TABLES.items():
        raw = checked(root, "data/" + name, pin)
        lines, cells = raw.splitlines(), _cells(raw, 94)
        require([[n, sha256(lines[i-1]).hexdigest()] for i, j, n in cells if j == 17] == definitions
                and [(i, j, n) for i, j, n in cells if j != 17] == [(i, 19, 2760) for i in (231, 531, 1131)],
                "item ID or cost collision")
    expected = {events.PATHS[13]: {2428: 2, 2429: 2, 2430: 2, 2431: 4, 2450: 1},
                events.PATHS[45]: {2760: 2, 2761: 2, 2762: 2, 2763: 2, 2764: 3, 2765: 1}}
    expected.update({name: {item: 1} for name, _, item in owners})
    hits, lists = {}, {}
    for name, size, pin, *_ in npc["source_files"]:
        raw = checked(root, "data/npc/" + name, (size, pin))
        if values := TOKEN.findall(raw):
            hits[name] = Counter(map(int, values))
        if name in expected and name not in events.PATHS.values():
            require(raw.splitlines().count(b"item:2431") == 1, "indirect item field")
        if (record := stock.parse_argument(raw)) is not None:
            lists[name] = record
    require(hits == expected and lists == inventory["ordered_argument_tokens"], "NPC references")


def report(root=None):
    npc = read(NPC)
    require(len(npc["source_files"]) == len({v[0] for v in npc["source_files"]}) == 2205, "NPC universe")
    definitions = _definitions(_load(index.SHARD, index.PINS[index.SHARD]))
    inventory = _load(stock.REPORT.name, STOCK)
    owners = _owners(npc)
    require(sorted(v[2] for v in VARIANTS) == list(MISSING)
            and [(v, item) for _, _, _, item, v in GROUPS] == [(v, item) for _, v, item in VARIANTS[3:]],
            "numeric cross-reference")
    if root is not None:
        _originals(Path(root).resolve(), definitions, inventory, npc, owners)
    return dict(schema="stoneage.quest.request-collection-sources.r1", event_blob=events.BLOB,
                index_blob=index.PINS[index.SHARD], stock_blob=STOCK, definitions=definitions,
                roles=_roles(events.load_report()), catalogue=_scripts(frozen_catalogue()),
                stock=_inventory(inventory), npc_files=2205, npc_enemy_item_fields=owners,
                private_scope=dict(setup_sha256=EXPECTED["setup.cf"][1],
                    configured=["enemy.txt", "group1.txt"], alternate=["enemy2.txt", "group.txt"],
                    table_sha256={k: v[1] for k, v in {**TABLES, **NO_TOKENS}.items()},
                    zero_token_tables=sorted(NO_TOKENS), labels_from="stoneage_encount_chain_probe",
                    variant_columns=["line", "id", "itemids[0]"], item_columns_one_based=[15, 14],
                    variants=[list(row) for row in VARIANTS],
                    group_columns=["line", "id", "appear_item", "notappear_item", "enemyids[0]"],
                    groups=[list(row) for row in GROUPS], unlinked_variants=[v[1] for v in VARIANTS[:3]],
                    excluded_variant_ids=len(OTHER_IDS),
                    excluded_group_enemy_refs_per_table=len(OTHER_REFS), excluded_costs_per_table=3),
                limits=dict(native_field_semantics=False, battle_executed=False, drop_verified=False,
                            purchase_verified=False, material_awarded=False, supply_exhaustive=False,
                            service_executed=False, continuous_delivery=False, player_write=False))


def source_scope():
    return report()


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))
