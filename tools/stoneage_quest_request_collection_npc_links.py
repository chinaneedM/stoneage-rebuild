"""NPC field positions for the seven preloaded materials in requests 13 and 45.

Bind the three explicit variant references to creation and template blocks.
The item field in those arguments is a separate operand. No combat, item
acquisition, or interpretation of a condition is attempted.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_collection_sources as source
from tools.stoneage_quest_exchange_audit import NPC, indexed, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_flag_materials import _pattern
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

CREATE, TEMPLATE = "100/sb_nusu.create", "100/sb_nusu.template"
VARIANTS = (513, 514, 515, 1305, 1306, 1307, 1308)
GROUPS = (711, 712, 713, 714)
FIELDS = {"variants": {"floorid": 11, "ItemList": 10, "enemy": 8, "routeto1": 5,
                       "enemyno": 3, "itemfull_msg": 1},
          "groups": {"enemypetno": 400, "borncorner": 2, "enemy": 1, "ItemList": 1, "WARP": 1}}
PINS = {"variants": "b20849b7ad66e3a251c51d08b640936a70aa88ace35ef2df0efcd0ee73d13a24",
        "groups": "5700772669dafc937997ee865c8cbdc68f6e5d65414a483093a66fcc3fdf2ea1"}


def _owners(npc):
    rows, templates = indexed(npc["create_rows"]), indexed(npc["template_rows"])
    pins = {p: h for p, _, h, *_ in npc["source_files"]}
    require(len(npc["source_files"]) == len(pins) == 2205 and
            all([i for p, i in table if p == path] == [0, 1, 2]
                for table, path in ((rows, CREATE), (templates, TEMPLATE))), "NPC block scope")
    links = []
    for i, (arg, floor, operand) in enumerate(source._owners(npc)):
        row, template = rows[CREATE, i], templates[TEMPLATE, i]
        require(row[12] == "SAME_DIRECTORY_EXACT_TOKEN" and row[13] == [[TEMPLATE, i]]
                and template[3:5] == [row[11], "NPCEnemy"]
                and row[15] == [[arg, "EXACT_SAME_NPC_SUBTREE_PATH", pins[arg]]], "indirect owner")
        enemy_line, variant, item = source.VARIANTS[i]
        links.append(dict(ordinal=i, floor=floor, floor_line=4+11*i, create_line=11+11*i,
                          template_line=4+12*i, function_line=8+12*i, argument=arg,
                          item_operand=operand, item_line=(7, 6, 7)[i], enemy_line=(9, 8, 9)[i],
                          variant=variant, second_variant=(516, 518, 519)[i],
                          variant_table_line=enemy_line, item=item,
                          create_sha256=row[4], template_sha256=template[2], argument_sha256=pins[arg]))
    return links


def _blocks(raw):
    blocks = list(re.finditer(rb"\{[^{}]+?\}\r?\n", raw))
    require(len(blocks) == 3, "NPC block count")
    return blocks


def _check_links(data, rows, links):
    creates, templates = _blocks(data[CREATE]), _blocks(data[TEMPLATE])
    c, t = data[CREATE].splitlines(), data[TEMPLATE].splitlines()
    for link in links:
        i, path = link["ordinal"], link["argument"]
        row = rows[CREATE, i]
        token = row[11].encode("ascii")
        require(creates[i].span() == tuple(row[2:4]) and sha256(creates[i][0]).hexdigest() == row[4]
                and sha256(templates[i][0]).hexdigest() == link["template_sha256"]
                and c[link["floor_line"]-1] == b"floorid="+str(link["floor"]).encode()
                and c[link["create_line"]-1] == b"enemy="+token+b"|file:"+path.encode()
                and t[link["template_line"]-1] == b"templatename="+token
                and t[link["function_line"]-1] == b"functionset=NPCEnemy", "NPC source linkage")
        _arguments(data[path], link)


def _arguments(raw, link):
    fields = [(i, key, value) for i, line in enumerate(raw.splitlines(), 1)
              for key, _, value in [line.partition(b":")] if key in (b"item", b"enemyno")]
    expected = f'{link["variant"]},{link["second_variant"]}'.encode()
    require(fields == [(link["item_line"], b"item", str(link["item_operand"]).encode()),
                       (link["enemy_line"], b"enemyno", expected)], "NPC argument positions")


def _references(records, links):
    require(records.keys() == PINS.keys(), "missing NPC reference scope")
    for scope, hits in records.items():
        counts = Counter(key for _, _, key, values in hits for _ in values)
        direct = sorted((path, line, values) for path, line, key, values in hits if key == "enemyno")
        expected = [(r["argument"], r["enemy_line"], [r["variant"]]) for r in links]
        require(direct == (expected if scope == "variants" else []) and counts == FIELDS[scope]
                and digest(sorted(hits)) == PINS[scope], "NPC field collision")


def _originals(root, npc, links):
    paths = {CREATE, TEMPLATE, *(r["argument"] for r in links)}
    data, records = {}, {"variants": [], "groups": []}
    patterns = {"variants": _pattern(VARIANTS), "groups": _pattern(GROUPS)}
    for path, size, pin, *_ in npc["source_files"]:
        raw = checked(root, "data/npc/"+path, (size, pin))
        if path in paths:
            data[path] = raw
        for i, line in enumerate(raw.splitlines(), 1):
            for scope, pattern in patterns.items():
                if tokens := pattern.findall(line):
                    field = re.match(rb"[A-Za-z0-9_]+", line)
                    require(field is not None, "unclassified number")
                    records[scope].append([path, i, field[0].decode(), list(map(int, tokens))])
    _check_links(data, indexed(npc["create_rows"]), links)
    _references(records, links)


def report(root=None):
    npc = read(NPC)
    links = _owners(npc)
    require(tuple(row[1] for row in source.VARIANTS) == VARIANTS and
            tuple(row[1] for row in source.GROUPS) == GROUPS and
            tuple(row[2] for row in source.VARIANTS) == (2428, 2429, 2430, 2760, 2761, 2763, 2762),
            "collection source keys")
    if root is not None:
        _originals(Path(root).resolve(), npc, links)
    return dict(schema="stoneage.quest.request-collection-npc-links.r1", npc_files=2205,
                create=CREATE, template=TEMPLATE, links=links, without_direct_variant=list(VARIANTS[3:]),
                group_ids=list(GROUPS), fields={k: dict(v) for k, v in FIELDS.items()}, pins=dict(PINS),
                limits=dict(item_field_semantics=False, group_selected=False, battle_executed=False,
                            acquisition_verified=False, service_executed=False, player_write=False))


def source_scope():
    return report()


def private_check(root):
    return report(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
