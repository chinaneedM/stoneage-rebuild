"""Read-only cross-references for the three unsupplied event 17 materials.

Use the existing encounter-table column model. Equal numbers in unrelated
columns are not item grants. This module never selects or resolves a fight.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_collection_sources as stock
from tools import stoneage_quest_request_first_followup_boundaries as events
from tools import stoneage_quest_request_flag_encounters as tables
from tools import stoneage_quest_request_flag_materials as columns
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

ITEMS = (*events.branch.MATERIALS, 2505)
GATE = "genout/wpm_20807_11_37"
# Event item, variant and template identities are not in file order.
LINKS = ((2457, 562, 527, 545), (2458, 560, 526, 543), (2459, 559, 525, 541))
FOREIGN = [(972, 9, 2459), (976, 8, 2457), (976, 9, 2458), (1111, 6, 2459),
           (1112, 5, 2458), (1113, 6, 2457), (1128, 5, 2505), (1156, 7, 2459)]


def _links():
    return [dict(item=item, variant=variant, template=template, companion=companion,
                 floor=20804+i, encounter=261+i, group=404+i, appearing_item=2505,
                 encounter_line=234+i, group_line=291+i, variant_line=386-i, template_line=349-i)
            for i, (item, variant, template, companion) in enumerate(LINKS)]


def _definitions():
    shard = stock._load(stock.index.SHARD, stock.index.PINS[stock.index.SHARD])
    result = [[item, a] for item, a, b, *_ in shard["rows"] if item in ITEMS and a == b]
    require([v[0] for v in result] == list(ITEMS) and all(len(v[1]) == 64 for v in result),
            "ambiguous definition")
    return result


def _gate(doc):
    entry = indexed(doc["create_rows"])["genout/20800npc.create", 0]
    owners = [r[:2] for r in doc["create_rows"] if any(p[0] == GATE for p in r[15])]
    require(owners == [entry[:2]] and entry[5] == 20807 and entry[7] == [11, 37, 11, 37]
            and entry[11] == "npcgen_warpman" and entry[15] == [[GATE, "EXACT_SAME_NPC_SUBTREE_PATH",
                "7310d1224f5680289943116121abd60bc48e86eb9affd6860a9ff2ade0192f98"]], "warp owner")
    return dict(source=[20807, 11, 37], target=[20807, 13, 35], free_operands=list(ITEMS[:3]),
                money_literal=-1, source_sha256=entry[15][0][2])


def _unique(rows, index, keys):
    subset = [int(row[index]) for row in rows if len(row) > index and row[index].isdigit()
              and int(row[index]) in keys]
    require(Counter(subset) == Counter(keys), "ambiguous numeric key")


def _numeric(payload, links):
    def data(name):
        return [s.split(b",") for s in payload[name].splitlines()]

    def match(rows, line, indexes, expected):
        require(tuple(int(rows[line-1][i-1]) for i in indexes) == expected, "different material link")

    enc = data("encount.txt")
    require(len(enc) == 660 and columns._cells(payload["encount.txt"], 33, (*ITEMS, 404, 405, 406))
            == [(169, 6, 406), (171, 6, 404), (172, 6, 406), (234, 15, 404), (235, 15, 405),
                (236, 15, 406), (304, 5, 406), (375, 1, 406)], "other encounter references")
    _unique(enc, 0, (261, 262, 263))
    templates = data("enemybase.txt")
    require([(i, int(row[6])) for i, row in enumerate(templates, 1)
             if len(row) == 56 and row[6] in (b"525", b"526", b"527")] ==
            [(347, 525), (348, 526), (349, 527)], "template ambiguity")
    for r in links:
        match(enc, r["encounter_line"], (1, 2, 3, 4, 5, 6, 15, 25),
              (r["encounter"], r["floor"], 0, 0, 49, 49, r["group"], 1))
        match(templates, r["template_line"], (7,), (r["template"],))
    for name in ("group1.txt", "group.txt"):
        groups = data(name)
        _unique(groups, 1, (404, 405, 406))
        require(columns._cells(payload[name], 24, ITEMS) == [(i, 3, 2505) for i in (291, 292, 293)] + FOREIGN,
                "different group item references")
        variants = [(i, j, int(v)) for i, row in enumerate(groups, 1) for j, v in enumerate(row[4:14], 5)
                    if v.isdigit() and int(v) in (559, 560, 562)]
        require(variants == [(291, 5, 562), (292, 5, 560), (293, 5, 559)], "additional group link")
        for r in links:
            match(groups, r["group_line"], (2, 3, 4, 5, 6),
                  (r["group"], r["appearing_item"], -1, r["variant"], r["companion"]))
    for name, skip, value in (("enemy.txt", 3, 800), ("enemy2.txt", 2, 80)):
        variants = data(name)
        _unique(variants, skip, (559, 560, 562))
        others = [(1920, 4, 2457), (1921, 4, 2458), (1922, 4, 2459), (1950, 4, 2505)] if skip == 3 else []
        require(columns._cells(payload[name], skip+31, ITEMS) ==
                [(384, skip+12, 2459), (385, skip+12, 2458), (386, skip+12, 2457)] + others,
                "different variant references")
        for r in links:
            match(variants, r["variant_line"], (skip+1, skip+2, skip+12, skip+22),
                  (r["variant"], r["template"], r["item"], value))


def _private(root, npc, definitions, inventory, links, gate):
    lines = checked(root, "setup.cf", EXPECTED["setup.cf"]).splitlines()
    for key, name in (("enemy", "enemy.txt"), ("enemybase", "enemybase.txt"),
                      ("group", "group1.txt"), ("encount", "encount.txt")):
        field = (key + "file=").encode()
        require([s for s in lines if s.startswith(field)] == [field + b"./data/" + name.encode()], "config")
    pins = {**stock.TABLES, "encount.txt": tables.ENCOUNTER, "enemybase.txt": tables.BASE}
    _numeric({n: checked(root, "data/" + n, pin) for n, pin in pins.items()}, links)
    pattern = columns._pattern(ITEMS)
    for name, pin in stock.NO_TOKENS.items():
        require(not pattern.search(checked(root, "data/" + name, pin)), "additional item references")
    for name, pin in stock.ITEM_TABLES.items():
        raw = checked(root, "data/" + name, pin)
        rows = raw.splitlines()
        hits = columns._cells(raw, 94, ITEMS)
        require(len(hits) == 4 and [[v, sha256(rows[i-1]).hexdigest()] for i, j, v in hits if j == 17]
                == definitions, "definition or field collision")
    hits, lists = {}, {}
    for name, size, pin, *_ in npc["source_files"]:
        raw = checked(root, "data/npc/" + name, (size, pin))
        if values := pattern.findall(raw):
            hits[name] = Counter(map(int, values))
        if (args := stock.stock.parse_argument(raw)) is not None:
            lists[name] = args
        if name == GATE:
            warp, free, fee = raw.splitlines()[:3]
            require(warp == b"WARP:20807,13,35" and free == b"FREE:ITEM=2457&ITEM=2458&ITEM=2459"
                    and fee == b"MONEY:-1" and sha256(raw).hexdigest() == gate["source_sha256"], "gate operands")
    expected = {events.PATHS[k]: dict.fromkeys(ITEMS, 2) for k in events.branch.REWARDS}
    expected.update({GATE: dict.fromkeys(ITEMS[:3], 1), events.PATHS[174]: {2505: 5}})
    require(hits == expected and lists == inventory["ordered_argument_tokens"], "NPC references or stock")


def report(root=None):
    tables._pins()
    npc = read(NPC)
    require(len({r[0] for r in npc["source_files"]}) == len(npc["source_files"]) == 2205, "NPC coverage")
    require(events._materials(frozen_catalogue()["source_event_blocks"]) == list(ITEMS[:3]), "task scope")
    gate, definitions, links = _gate(npc), _definitions(), _links()
    inventory = stock._load(stock.stock.REPORT.name, stock.STOCK)
    lists = inventory["ordered_argument_tokens"]
    items = [n for row in lists.values() for _, n, _ in stock.stock.occurrences(row["tokens"])]
    require(inventory["source_archive_sha256"] == stock.CARRIER and len(lists) == 224
            and len(items) == 2385 and set(items).isdisjoint(ITEMS), "possible shop source")
    if root is not None:
        _private(Path(root).resolve(), npc, definitions, inventory, links, gate)
    result = dict(schema="stoneage.quest.request-seventeen-sources.r1", carrier_sha256=stock.CARRIER,
                definitions=definitions, links=links, gate=gate, configured_value=800, alternate_value=80,
                stock_lists=len(lists), stock_occurrences=len(items), npc_sources=2205,
                limits=dict(drop_observed=False, battle=False, material_obtained=False, value_is_probability=False,
                            warp_executed=False, live_presence=False, delivered=False, player_write=False))
    require(digest(result) == "a602179dab80c363b7464e1d3028ebeadf8eea18015e911738b77d92b829af78",
            "changed material cross-references")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
