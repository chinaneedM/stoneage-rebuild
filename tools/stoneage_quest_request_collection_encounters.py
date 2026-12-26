"""Resolve table roles for the seven collection items without running encounters."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_collection_npc_links as npc
from tools import stoneage_quest_request_collection_sources as prior
from tools import stoneage_quest_request_flag_encounters as tables
from tools import stoneage_quest_request_flag_materials as columns
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_request_relay import serialize

# Physical line, group column, group ID, encounter index, floor, paired value.
PLACEMENTS = ((34, 13, 711, 56, 100, 4), (90, 12, 712, 116, 200, 1),
              (355, 18, 713, 383, 400, 12), (288, 14, 714, 316, 300, 10))
COMPANIONS = ((1309, 1310), (1311,), (1314, 1315, 1316, 1317), (1312, 1313))
TEMPLATES = ((337, 515), (338, 516), (339, 517), (479, 678), (480, 679), (481, 680), (482, 681))
VALUES = (1000, 1000, 1000, 100, 500, 500, 100)
GROUP_KEYS = (513, 514, 515, 1305, 1306, 1307, 1308)
FOREIGN_GROUPS = ((339, 12, 515), (341, 12, 515), (344, 11, 513), (345, 11, 513),
                  (346, 12, 515), (352, 11, 513), (352, 13, 514))


def _links(scope):
    variants = scope["variants"]
    require([r[1] for r in variants] == list(GROUP_KEYS)
            and scope["unlinked_variants"] == list(GROUP_KEYS[:3]), "wrong variant domain")
    rows = []
    for n, ((line, key, item), (base_row, template)) in enumerate(zip(variants, TEMPLATES, strict=True)):
        row = dict(task=13 if n < 3 else 45, item=item, variant=key, variant_line=line,
                   template=template, template_line=base_row, configured_value=VALUES[n],
                   alternate_value=VALUES[n]//10, group=None, encounter=None, floor=None)
        if n >= 3:
            pos, col, group, encounter, floor, paired = PLACEMENTS[n-3]
            gl, code, gate, excluded, first = scope["groups"][n-3]
            require((code, gate, excluded, first) == (group, 2764, item, key),
                    "wrong group item or variant")
            row.update(group=group, group_line=gl, group_items=[gate, excluded],
                       additional_variants=list(COMPANIONS[n-3]), encounter=encounter,
                       encounter_line=pos, group_column=col, floor=floor, paired_value=paired)
        rows.append(row)
    require([r["item"] for r in rows] == [2428, 2429, 2430, 2760, 2761, 2763, 2762],
            "do not sort the final two item references")
    return rows


def _groups(raw):
    cells = columns._cells(raw, 24, GROUP_KEYS)
    expected = [(396+i, 2, 513+i) for i in range(3)]
    expected.extend((588+i, 5, 1305+i) for i in range(4))
    expected.extend((1123+i, 2, 1305+i) for i in range(4))
    require(cells == expected, "different group key or variant field")
    lines = raw.splitlines()
    for i in range(3):
        require(lines[395+i].split(b",")[4:14] == [str(1055+i).encode()] + [b""]*9,
                "foreign group mistaken for task 13 variant")
    for i, rest in enumerate(COMPANIONS):
        fields = lines[587+i].split(b",")[4:14]
        require(fields == [str(v).encode() for v in (1305+i, *rest)] + [b""]*(9-len(rest)),
                "changed companion variants")


def _encounters(raw):
    lines = raw.splitlines()
    cells = columns._cells(raw, 33, (*prior.MISSING, 711, 712, 713, 714))
    require(len(lines) == 660 and cells == sorted([r[:3] for r in PLACEMENTS] +
            [(123, 6, 713), (125, 6, 713)]), "different encounter column")
    collisions = columns._cells(raw, 33, GROUP_KEYS)
    require([r for r in collisions if 11 <= r[1] <= 20] == list(FOREIGN_GROUPS),
            "different same-number groups")
    for pos, col, group, index, floor, paired in PLACEMENTS:
        fields = lines[pos-1].split(b",")
        require(tuple(int(fields[j-1]) for j in (1, 2, col, col+10)) == (index, floor, group, paired),
                "encounter index, floor or paired value changed")


def _originals(root, rows):
    setup = checked(root, "setup.cf", EXPECTED["setup.cf"])
    for field in (b"encount", b"enemybase"):
        key = field + b"file="
        require([s for s in setup.splitlines() if s.startswith(key)] == [key+b"./data/"+field+b".txt"],
                "unbound encounter source")
    _encounters(checked(root, "data/encount.txt", tables.ENCOUNTER))
    base = checked(root, "data/enemybase.txt", tables.BASE)
    require(columns._cells(base, 56, (*prior.MISSING, *(v for _, v in TEMPLATES))) ==
            [(i, 7, v) for i, v in TEMPLATES], "template ID or item token")
    for name in ("group1.txt", "group.txt"):
        _groups(checked(root, "data/"+name, prior.TABLES[name]))
    for name, prefix, value in (("enemy.txt", 3, "configured_value"), ("enemy2.txt", 2, "alternate_value")):
        raw = checked(root, "data/"+name, prior.TABLES[name]).splitlines()
        for r in rows:
            cell = raw[r["variant_line"]-1].split(b",")[prefix:]
            require([int(cell[j]) for j in (0, 1, 11, 21)] ==
                    [r["variant"], r["template"], r["item"], r[value]], "different item placement")


def report(root=None):
    tables._pins()
    source = prior.report(root)
    rows = _links(source["private_scope"])
    direct = npc.report(root)
    require(direct["without_direct_variant"] == [r["variant"] for r in rows[3:]], "direct scope")
    for row, owner in zip(rows[:3], direct["links"], strict=True):
        require((row["item"], row["variant"], row["variant_line"]) ==
                (owner["item"], owner["variant"], owner["variant_table_line"])
                and owner["item_operand"] == 2431, "same-number NPC reference")
        row.update(npc_floor=owner["floor"], argument=owner["argument"], enemy_line=owner["enemy_line"])
    if root is not None:
        _originals(Path(root).resolve(), rows)
    return dict(schema="stoneage.quest.request-collection-encounters.r1", source=source["event_blob"],
                tables=tables.REPORTS, links=rows, unrelated_groups=list(FOREIGN_GROUPS),
                unrelated_coordinates=[[123, 6, 713], [125, 6, 713]],
                limits=dict(battle=False, group_selected=False, probability=False, reward=False,
                            earned_materials=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
