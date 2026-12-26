"""Trace eight supplied task materials across pinned table columns, without combat."""
import argparse
from pathlib import Path

from tools import stoneage_quest_request_flag_materials as materials
from tools import stoneage_quest_request_random_operands as random_args
from tools.stoneage_quest_exchange_audit import REC, ROOT, git_blob, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked
from tools.stoneage_quest_request_relay import serialize

ENCOUNTER = (43420, "70bbd997d98508a0587df183b5bdd48222ff42db91bf21bea632e0ed6f2fea87")
BASE = (147750, "1be7d5226798f7abaabe1f1e74aa1533fcd10e3eaf43f6497d63afa91df3e8b7")
REPORTS = {"ENCOUNT-CHAIN": "06eac4aae62f72e372d5ca9feda3fa76a47db538",
           "ENCOUNTER-CHAIN-PROBE": "e7ca4c091265f18aba5b6b1721e4887f8783df28",
           "ENEMYBASE-PROBE": "c1ea9f239b7377e630b2fc09d0c470d44fc6f786"}
# One-based physical lines and columns. These eight numbers lie outside group positions.
UNRELATED = [(116, 4, 844), (154, 6, 841)] + [(512+i, 2, 840+i) for i in range(6)]
ADDITIONAL = (13084, 13085, 13087, 13083)


def _pins():
    reports = {}
    for name, blob in REPORTS.items():
        raw = (ROOT / REC / ("STONEAGE-25-"+name+"-R1.txt")).read_bytes()
        require(git_blob(raw) == blob, "changed historical encounter report")
        reports[name] = raw.decode().splitlines()
    chain = reports["ENCOUNT-CHAIN"]
    for key, name in (("encount", "encount.txt"), ("enemy", "enemy.txt"), ("group", "group1.txt")):
        pin = ENCOUNTER if key == "encount" else materials.source.TABLES[name]
        require(f"ACTIVE_FILE|{key}|{name}|sha256={pin[1]}" in chain, "changed table choice")
    require(f"ENCOUNT_FILE|encount.txt|bytes={ENCOUNTER[0]}|sha256={ENCOUNTER[1]}|valid_rows=660|malformed=0"
            in reports["ENCOUNTER-CHAIN-PROBE"] and
            f"FILE|enemybase.txt|bytes={BASE[0]}|sha256={BASE[1]}|rows=988|descendant_prefix_compatible=988|active=1"
            in reports["ENEMYBASE-PROBE"], "changed source bounds")


def _links(links):
    rows = []
    for i, link in enumerate(links):
        half, offset = divmod(i, 4)
        require((link["item"], link["variant"], link["group"], link["gate_column"], link["gate_item"])
                == (19633+i, 1669+i, 838+i, 4-half, 19645), "wrong side of item reference")
        rows.append(dict(**link, template=833+i, template_line=632+i,
                         encounter=678+offset, other_group=834+offset, floor=30611+offset, encounter_line=640+offset,
                         group_column=12+half, companion_column=22+half, companion_value=2+half,
                         additional_item=ADDITIONAL[offset] if half else None))
    require(len(rows) == 8, "incomplete supply references")
    return rows


def _encounters(raw, links):
    lines = raw.splitlines()
    cells = [(r["encounter_line"], r["group_column"], r["group"]) for r in links]
    require(len(lines) == 660 and materials._cells(raw, 33, materials.GROUPS) == UNRELATED + sorted(cells),
            "unknown group position")
    for r in links:
        fields = lines[r["encounter_line"]-1].split(b",")
        nums = [int(v) if v else None for v in fields]
        require(nums[0:2] == [r["encounter"], r["floor"]] and nums[10] == r["other_group"]
                and nums[13:20] == [None]*7 and nums[20] == 1 and nums[23:] == [None]*10
                and nums[r["companion_column"]-1] == r["companion_value"], "encounter row shifted")


def _variants(raw, name, links):
    first, key, item, width = materials.ENEMY[name]
    active = name == "enemy.txt"
    lines = raw.splitlines()
    for i, link in enumerate(links):
        fields = lines[first+i-1].split(b",")
        second = link["additional_item"] if active else None
        actual = [int(v) if v else None for v in fields[item-1:]]
        require(len(fields) == width and int(fields[key-1]) == link["variant"]
                and int(fields[key]) == link["template"] and
                actual == [link["item"], second] + [None]*8 +
                [100 if active else 10, 2 if second else None] + [None]*8, "variant operands")


def _originals(root, links):
    setup = checked(root, "setup.cf", EXPECTED["setup.cf"])
    for field in (b"encount", b"enemybase"):
        key = field + b"file="
        require([s for s in setup.splitlines() if s.startswith(key)] == [key+b"./data/"+field+b".txt"],
                "different configured source")
    _encounters(checked(root, "data/encount.txt", ENCOUNTER), links)
    base = checked(root, "data/enemybase.txt", BASE)
    require(sum(bool(row) for row in base.splitlines()) == 988 and
            materials._cells(base, 56, tuple(range(833, 841))) ==
            [(r["template_line"], 7, r["template"]) for r in links], "template identity")
    for name in materials.ENEMY:
        _variants(checked(root, "data/"+name, materials.source.TABLES[name]), name, links)
    for name in ("group1.txt", "group.txt"):
        rows = checked(root, "data/"+name, materials.source.TABLES[name]).splitlines()
        require(all(rows[r["group_line"]-1].split(b",")[14:] == [b"1"]+[b""]*9 for r in links),
                "different group companion columns")


def report(root=None):
    _pins()
    prior = materials.report(root)
    links = _links(prior["links"])
    if root is not None:
        _originals(Path(root).resolve(), links)
    args = random_args.by_section(root)
    empty = [[*key, i] for key, r in args.items() for i in r["empty_positions"]]
    require(empty == [["quiz/equiz_03", 0, 2]]
            and prior["unresolved_awards"] == [[*empty[0][:2], "GetRandItem"]]
            and not any(v in (*materials.FOCUS, 1292) for r in args.values() for v in r["slots"]),
            "unresolved award or numeric candidate changed")
    return dict(schema="stoneage.quest.request-flag-encounters.r1", pins=REPORTS,
                encounter_sha256=ENCOUNTER[1], template_sha256=BASE[1], links=links,
                unrelated=[list(r) for r in UNRELATED], random_empty=empty, random_numeric_hits=0,
                first_item_companion={"enemy.txt": 100, "enemy2.txt": 10},
                limits=dict(runtime_gate=False, probability=False, battle=False, item_received=False,
                            empty_field_semantics=False, activation=False, movement=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
