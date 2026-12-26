"""Read-only numeric cross-references for the eight preloaded 71 items.

The public report binds the reviewed positions to pinned files. With --root,
recheck the original files. Columns and physical lines are one-based. Field
names follow the encounter probe and imply no observed runtime behavior.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_collection_sources as source
from tools import stoneage_quest_request_flag_71 as flags
from tools import stoneage_quest_request_material_origins as origins
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, check_setup, checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_relay import serialize

MATERIALS = tuple(range(19633, 19641))
GATE = 19645
FOCUS = (*MATERIALS, GATE)
VARIANTS = tuple(range(1669, 1677))
GROUPS = tuple(range(838, 846))
# First definition line in each item table, followed by the separate gate line.
ITEM_LINES = {"itemset.txt": (*range(12441, 12449), 12453),
              "itemset0710.txt": (*range(12923, 12931), 12935)}
# First physical line, ID column, first item column, total column count.
ENEMY = {"enemy.txt": (1246, 4, 15, 34), "enemy2.txt": (1285, 3, 14, 33)}
# Numbers matching variant IDs but occupying item columns.
EXCLUDED = {
    "enemy2.txt": [(852, 14, 1671), (856, 14, 1671), (860, 14, 1671), (863, 14, 1672),
                   (1085, 14, 1670), (1085, 15, 1671), (1086, 14, 1676)],
    "groups": [(i, 3, 1674) for i in range(1086, 1090)] + [(1090, 3, 1672)],
}


def _pattern(keys):
    return re.compile(rb"(?<![0-9])(?:" + b"|".join(str(i).encode() for i in keys) + rb")(?![0-9])")


TOKEN = _pattern(FOCUS)


def _cells(raw, width, keys=FOCUS):
    """Refuse to discard a token merely because its cell did not parse."""
    hits = []
    for i, line in enumerate(raw.splitlines(), 1):
        if line:
            fields = line.split(b",")
            require(len(fields) == width, "column shift")
            hits.extend((i, j, int(v)) for j, v in enumerate(fields, 1) if v.isdigit() and int(v) in keys)
    require(Counter(v for _, _, v in hits) == Counter(map(int, _pattern(keys).findall(raw))),
            "unclassified token")
    return hits


def _links():
    return [dict(item=item, variant=variant, group=group, gate_column=4 if i < 4 else 3,
                 gate_item=GATE, group_line=675+i)
            for i, (item, variant, group) in enumerate(zip(MATERIALS, VARIANTS, GROUPS, strict=True))]


def _check_numeric(name, raw, links):
    if name in ENEMY:
        first, key, item, width = ENEMY[name]
        expected = [(first+i, col, value) for i, link in enumerate(links)
                    for col, value in ((key, link["variant"]), (item, link["item"]))]
        require(_cells(raw, width, FOCUS + VARIANTS) == EXCLUDED.get(name, []) + expected,
                "variant key or item reference")
        return
    require(name in ("group1.txt", "group.txt"), "unknown group table")
    expected = [(link["group_line"], col, value) for link in links
                for col, value in ((2, link["group"]), (link["gate_column"], link["gate_item"]),
                                   (5, link["variant"]))]
    require(_cells(raw, 24, FOCUS + VARIANTS + GROUPS) == expected + EXCLUDED["groups"],
            "group key, gate or variant reference")
    lines = raw.splitlines()
    for link in links:
        fields = lines[link["group_line"]-1].split(b",")
        # Only columns 5 through 14 are variant slots.
        other_column = 3 if link["gate_column"] == 4 else 4
        require(fields[other_column-1] == b"-1" and not any(fields[5:14]),
                "other group operand")


def _definitions(shard):
    rows = [row for row in shard["rows"] if row[0] in FOCUS]
    require(source.INDEX["id"] == 16 and [r[0] for r in rows] == list(FOCUS)
            and all(type(r[0]) is int and r[1] == r[2] and re.fullmatch("[0-9a-f]{64}", r[1])
                    for r in rows), "item definitions")
    return [[row[0], row[1], a, b] for row, a, b in
            zip(rows, ITEM_LINES["itemset.txt"], ITEM_LINES["itemset0710.txt"], strict=True)]


def _originals(root, definitions, links, files):
    setup = checked(root, "setup.cf", EXPECTED["setup.cf"])
    check_setup(setup)
    for key, name in ((b"enemyfile", b"enemy.txt"), (b"groupfile", b"group1.txt")):
        require([s for s in setup.splitlines() if s.startswith(key+b"=")] == [key+b"=./data/"+name],
                "configured file")
    for name, pin in source.ITEM_TABLES.items():
        raw = checked(root, "data/"+name, pin)
        lines = raw.splitlines()
        require(_cells(raw, 94) == [(i, 17, n) for i, n in zip(ITEM_LINES[name], FOCUS, strict=True)]
                and [sha256(lines[i-1]).hexdigest() for i in ITEM_LINES[name]] == [d[1] for d in definitions],
                "item ID or row digest")
    for name, pin in source.TABLES.items():
        _check_numeric(name, checked(root, "data/"+name, pin), links)
    for name, pin in source.NO_TOKENS.items():
        require(not TOKEN.search(checked(root, "data/"+name, pin)), "additional table reference")
    hits, lists = {}, {}
    for name, size, pin, *_ in files:
        raw = checked(root, "data/npc/"+name, (size, pin))
        if values := TOKEN.findall(raw):
            hits[name] = Counter(map(int, values))
        if (record := source.stock.parse_argument(raw)) is not None:
            lists[name] = record
    expected = {item: 4 if i < 4 else 3 for i, item in enumerate(MATERIALS)}
    expected[GATE] = 7
    require(hits == {flags.A: expected, flags.B: {GATE: 1}}, "NPC material references")
    require(lists == _load(source.stock.REPORT.name, source.STOCK)["ordered_argument_tokens"],
            "stock projection")


def report(root=None):
    inputs = flags.input_sources()
    definitions = _definitions(_load(origins.SHARD7, origins.PIN7))
    links = _links()
    files = read(NPC)["source_files"]
    require(len(files) == len({v[0] for v in files}) == 2205, "NPC universe")
    require(inputs["preloaded"] == list(MATERIALS) and inputs["defined_here"] == list(FOCUS)
            and flags.READY == (*MATERIALS[4:], GATE), "preloaded 71 scope")
    if root is not None:
        _originals(Path(root).resolve(), definitions, links, files)
    return dict(schema="stoneage.quest.request-flag-materials.r1", index_blob=origins.PIN7,
                definition_columns=["item", "sha256", "itemset_line", "itemset0710_line"],
                definitions=definitions, links=links, npc_files=len(files), stock_blob=source.STOCK,
                stock_hits=0, material_numeric_grants=0,
                gate_numeric_grants=[g for g in inputs["numeric_grants"] if g[2] == GATE],
                unresolved_awards=[list(row) for row in inputs["unresolved_awards"]],
                private_scope=dict(setup_sha256=EXPECTED["setup.cf"][1],
                    configured=["itemset.txt", "enemy.txt", "group1.txt"],
                    alternate=["itemset0710.txt", "enemy2.txt", "group.txt"],
                    table_sha256={k: v[1] for k, v in
                                  {**source.ITEM_TABLES, **source.TABLES, **source.NO_TOKENS}.items()},
                    zero_token_tables=sorted(source.NO_TOKENS), labels_from="stoneage_encount_chain_probe",
                    enemy_layout=["first_line", "id_column", "item_column", "width"],
                    enemy={name: list(values) for name, values in ENEMY.items()},
                    group_columns=["id", "appear_item", "notappear_item", "enemyids[0]"],
                    group_columns_one_based=[2, 3, 4, 5], item_id_column=17,
                    excluded_variant_matches={name: [list(row) for row in rows]
                                              for name, rows in EXCLUDED.items()}),
                limits=dict(native_field_semantics=False, group_selected=False, battle_executed=False,
                            drop_verified=False, material_awarded=False, supply_exhaustive=False,
                            service_executed=False, continuous_delivery=False, player_write=False))


def source_scope():
    return report()


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
