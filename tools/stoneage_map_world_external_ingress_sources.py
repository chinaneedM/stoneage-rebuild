"""Read-only PC source audit for the isolated cave entrances and ticket 2422.

Numeric references are leads only. Do not run game programs, assign items,
add transport or infer a map destination from a matching number.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_map_world_gate_facing_replay import ROOT, pinned, require
from tools.stoneage_map_world_gate_item_sources import active_tables, positive_sources
from tools.stoneage_map_world_mapwarp_frontier import preserved

INVENTORY = ROOT / "STONEAGE-MIXED25-SERVER-FULL-SOURCE-R18.json"
# Keep adjacent digits out, including 15580 / 25582. Include zero-padded decimal IDs.
TOKEN = re.compile(rb"(?<![0-9])0*(5580|5582|2422)(?![0-9])")
TABLES = frozenset("""
    appear.txt autopk/autopkaward.txt bmitem.txt contract.txt effect.txt encount.txt
    enemy.txt enemy2.txt enemybase.txt enemybase2.txt exp.txt gambleitems.txt group.txt
    group1.txt inv.txt itematom.txt itemquitparty.txt itemset.txt itemset0710.txt
    jobdaily.txt magic.txt malayfia.txt mission.txt petskill.txt petskill1.txt
    profession.txt question.txt raceman.txt racequiz.txt ride.txt skillcode.txt
    titleconfig.txt titlename.txt
""".split())


def checked(root, row):
    name = row["path"]
    path = root / name
    require(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), "outside data")
    data = path.read_bytes()
    require((len(data), sha256(data).hexdigest()) == (row["size"], row["sha256"]),
            "source table drift: " + name)
    return data


def inventory():
    rows = pinned(INVENTORY, "f4ac9b805724bcd847c9632cad3c35bc4309a526")["all_server_occurrences"]
    table = {row["path"]: row for row in rows}
    require(len(rows) == len(table) == 2245 and len(TABLES) == 33 and TABLES <= table.keys(),
            "unexpected R18 scope")
    return table


def scan_scripts(npc, index):
    paths = {r for r in index if r.startswith("npc/")}
    actual = {"npc/" + p.relative_to(npc).as_posix() for p in npc.rglob("*") if p.is_file()}
    require(len(paths) == 2205 and paths == actual, "incomplete NPC tree")
    hits = []
    for path in sorted(paths):
        data = checked(npc.parent, index[path])
        for match in TOKEN.finditer(data):
            n = match.start()
            line = data[data.rfind(b"\n", 0, n)+1:n]
            field = re.match(rb"\s*(Free|ItemList|LimitItemNo)\s*[:=]", line, re.I)
            key = field[1].upper().decode() if field else "other"
            hits.append([int(match[1]), path, data.count(b"\n", 0, n)+1, key])
    return dict(files=len(paths), hits=hits)


def scan_table(data):
    """Group hits by decimal ID and zero-based comma field. No raw text."""
    hits = Counter()
    for line in data.splitlines():
        for match in TOKEN.finditer(line):
            hits[int(match[1]), line.count(b",", 0, match.start())] += 1
    return [[key, column, count] for (key, column), count in sorted(hits.items())]


def directions(table):
    rows = {}
    for floor in (5580, 5582, 817):
        rows[str(floor)] = dict(
            inbound=[r["line"] for r in table if r["destination"][0] == floor],
            outbound=[r["line"] for r in table if r["origin"][0] == floor])
    return rows


def inspect(npc, setup):
    index = inventory()
    npc_hits = scan_scripts(npc, index)
    matches = {}
    for name in sorted(TABLES):
        found = scan_table(checked(npc.parent, index[name]))
        if found:
            matches[name] = found
    records, identity = active_tables(npc, setup)
    enemy = records["enemy"]
    chain, = positive_sources(enemy, records["group"], records["encount"], items=(2422,))
    # Keep all rows as well as the existing first-ID convention.
    all_slots = [(e["id"], i, w) for e in enemy
                 for i, (item, w) in enumerate(zip(e["itemids"], e["itemprobs"], strict=True))
                 if item == 2422]
    map_rows = preserved(npc.parent / "map" / "mapwarp.txt")
    return dict(schema="stoneage.map-world.external-ingress-inputs.r1",
                map_rows=len(map_rows), directions=directions(map_rows),
                npc=npc_hits, scanned_tables=len(TABLES), table_hits=matches,
                active=identity, all_enemy_slot_hits=len(all_slots),
                all_positive_slot_hits=sum(w > 0 for _, _, w in all_slots),
                first_record_chain=chain,
                encounter_area_counts={str(floor): sum(r["floor"] == floor for r in records["encount"])
                                       for floor in (5580, 5582, 817)},
                dynamic_ingress_excluded=False, grants_executed=False, new_active_edges=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--npc-dir", type=Path, required=True)
    p.add_argument("--setup", type=Path, required=True)
    options = p.parse_args()
    print(json.dumps(inspect(options.npc_dir, options.setup), sort_keys=True))
