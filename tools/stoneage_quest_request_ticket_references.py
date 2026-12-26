"""Classify literal decimal references to 2422 in a fixed PC corpus.

This checks a finite set of bytes, not computed rewards, ranges, alternate
encodings, loot semantics, runtime services or reachability.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_two_crossing as crossing
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

NPC_PIN = "a0580549e9ed9d8f931257fb05102999929b8f787755c67b28df56a7a9b3329c"
TABLES = {
    "bmitem.txt": (4281, "16bbcdf8da99e720744a94b4524b89f7ac137c1950fd52cb8a32467a4392f9d7"),
    "enemy.txt": (222463, "cc7418d3b6726f1c458fef9e44a24696d05f076b67c62a56ed2293e26ae63bb6"),
    "enemy2.txt": (153425, "507f173136b7f070e4a09bff4e067b3aada9ae8e49cfc99605dd67a57d6c1ba5"),
    "enemybase.txt": (147750, "1be7d5226798f7abaabe1f1e74aa1533fcd10e3eaf43f6497d63afa91df3e8b7"),
    "enemybase2.txt": (94248, "8ecb23231ae1aeb21fe943c7b459f0c0d10ef3599aedfeaeccca783b077f5fd4"),
    "gambleitems.txt": (577, "5a1a4b38e78c04b9d6f1986521e810202ea48ee2f18f3fbf36c5aed7bf4064bf"),
    "itematom.txt": (775, "daa13fe6d218e09e36f00a06202b6ed089e13d9acc09ffac7769835925899cfa"),
    "itemquitparty.txt": (4, "c324b7cb65686a3faf89719932b8cdc7090c5b3c63f5a40d97bd7dd3a34b37a7"),
    "itemset.txt": (3392473, "a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688"),
    "itemset0710.txt": (3668487, "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb"),
    "question.txt": (10821, "b6486de2e11a10fa4e1562864a3f5547999dfd817084506941ad0bd0737a4073"),
}
TOKEN = re.compile(rb"(?<![0-9])0*2422(?![0-9])")
BIND = ((1100, crossing.SHOPS[1100], 17), (4000, crossing.SHOPS[4000], 16),
        (28, ("genout/10200npc.create", 0), 2), (32, ("genout/10200npc.create", 1), 2))
OBS = "057a9bb3d7f5c693fa8d5f2d09a6f59157df71ad23e99c8dc3a8ee37b0c1ad41"


def _sources():
    files = [r[:3] for r in read(NPC)["source_files"]]
    require(len(files) == len({r[0] for r in files}) == 2205 and digest(files) == NPC_PIN, "changed NPC files")
    rows, _, _, facts = crossing._sources()
    stock = facts["stock"]
    require(stock["numeric_task_grants"] == 0 and stock["item"] == 2422 and crossing.stock.INDEX["id"] == 16,
            "changed ticket catalogue")
    owners = {}
    for site, key, line in BIND:
        (path, match, pin), = rows[key][15]
        index, = [j for j, (p, _, h) in enumerate(files) if (p, h) == (path, pin)]
        require(match == "EXACT_SAME_NPC_SUBTREE_PATH" and index not in owners, "different owner")
        owners[index] = (site, line)
    return files, owners, stock["row_sha256"]


def _hits(data):
    for n, line in enumerate(data.splitlines(), 1):
        for token in TOKEN.finditer(line):
            yield n, line, token.start()


def _measure(root, files, owners, pin):
    npc, tables = [], []
    for index, (path, size, sha) in enumerate(files):
        for n, line, _ in _hits(checked(root, "data/npc/"+path, (size, sha))):
            require(index in owners, "new reference outside bound files")
            site, first = owners[index]
            key, sep, _ = line.strip().partition(b":")
            require(sep and key.lower() in (b"itemlist", b"limititemno", b"free"), "new ticket role")
            kind = {b"itemlist": "stock", b"limititemno": "limit", b"free": "condition"}[key.lower()]
            require(n in (first, first+2), "different line")
            npc.append([site, n, kind])
    for name, marker in TABLES.items():
        data = checked(root, "data/"+name, marker)
        for n, line, start in _hits(data):
            cells = line.split(b",")
            column = line[:start].count(b",")+1
            require(cells[column-1] == b"2422", "other numeric field")
            if name == "enemy.txt":
                # Test uniqueness only. Do not infer an item reward from an
                # equal number on a different table.
                values = [int(c[3]) for r in data.splitlines() if not r.startswith(b"#")
                          and len(c := r.split(b",")) == 34 and c[3].isdigit()]
                require(len(values) == len(set(values)) == 2087 and 2422 in values, "changed numeric column")
                role = "distinct_numeric_column"
            else:
                require(name in ("itemset.txt", "itemset0710.txt") and column == 17 and len(cells) == 94
                        and sha256(line).hexdigest() == pin, "unbound definition")
                role = "definition"
            tables.append([name, n, column, role])
    return dict(npc=npc, tables=tables)


def _expected():
    return dict(npc=[[1100, 17, "stock"], [1100, 19, "limit"], [4000, 16, "stock"],
                     [4000, 18, "limit"], [28, 2, "condition"], [32, 2, "condition"]],
                tables=[["enemy.txt", 1886, 4, "distinct_numeric_column"],
                        ["itemset.txt", 2005, 17, "definition"], ["itemset0710.txt", 2400, 17, "definition"]])


def report(root=None):
    files, owners, pin = _sources()
    rows = _expected() if root is None else _measure(Path(root).resolve(), files, owners, pin)
    require(digest(rows) == OBS and serialize(rows) == serialize(_expected()), "different 2422 reference")
    return dict(schema="stoneage.quest.request-ticket-references.r1", observations_sha256=OBS,
                npc_sha256=NPC_PIN, table_inputs_sha256=digest(TABLES), item_sha256=pin,
                npc_files=len(files), table_files=list(TABLES), numeric_task_grants=0,
                npc_columns=["shop_floor_or_gate_y", "line", "kind"],
                table_columns=["table", "line", "column", "kind"], **rows,
                limits=dict(all_sources_exhausted=False, computed_rewards=False, enemy_drop_inferred=False,
                            actual_purchase=False, services=False, battle=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
