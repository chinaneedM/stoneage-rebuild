"""Make the site/transaction receipt using only the pinned private CREATE files.

The public half reconstructs the joins and the isolated transaction results
without inferring any absent time value or needing a private source directory.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, indexed, read, require
from tools.stoneage_quest_exchange_lab import replay
from tools.stoneage_quest_exchange_reconcile import report, sample_index


def numbers(entries, key, width, optional=False):
    fields = [v for name, v in entries if name == key]
    if not fields and optional:
        return None
    require(len(fields) == 1, "missing or duplicate field")
    parts = [part.strip() for part in fields[0].split(b",")]
    require(len(parts) == width and all(re.fullmatch(rb"-?[0-9]+", p) for p in parts),
            "invalid numeric field")
    return list(map(int, parts))


def configurations(matrix):
    npc = read(NPC)
    files = {r[0]: r[1:3] for r in npc["source_files"]}
    keys = {tuple(r["key"]) for r in matrix["placements"] + matrix["site_scope"]["held"]}
    rows = indexed(npc["create_rows"])
    require(len(keys) == 31 and len({k[0] for k in keys}) == 13
            and npc["original_rar_sha256"] == CARRIER, "configuration scope")
    return [(key, rows[key], files[key[0]]) for key in sorted(keys)]


def measure(npc_root, matrix):
    npc_root = Path(npc_root).resolve()
    cache, observed = {}, []
    for (ref, ordinal), row, pin in configurations(matrix):
        if ref not in cache:
            path = (npc_root / ref).resolve()
            require(path.is_relative_to(npc_root), "outside private NPC tree")
            raw = path.read_bytes()
            require([len(raw), sha256(raw).hexdigest()] == list(pin), "CREATE identity")
            cache[ref] = raw, list(iter_blocks(path))
        raw, blocks = cache[ref]
        require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "CREATE block range")
        entries = blocks[ordinal]
        cap, = numbers(entries, b"createnum", 1)
        direction, = numbers(entries, b"dir", 1)
        floor, = numbers(entries, b"floorid", 1)
        corner = numbers(entries, b"borncorner", 4, optional=True)
        center = numbers(entries, b"borncenter", 4, optional=True)
        require([floor, corner, center, cap, direction] == [row[5], *row[7:11]],
                "CREATE placement drift")
        time = numbers(entries, b"time", 1, optional=True)
        observed.append(dict(key=[ref, ordinal], file_sha256=pin[1], block_sha256=row[4],
                             population_cap=cap, direction=direction,
                             time=None if time is None else time[0]))
    return observed


def verify_fields(rows, matrix):
    configs = configurations(matrix)
    require(len(rows) == len(configs), "incomplete source fields")
    for measured, (key, row, pin) in zip(rows, configs, strict=True):
        require(measured["key"] == list(key) and measured["file_sha256"] == pin[1]
                and measured["block_sha256"] == row[4] and measured["population_cap"] == row[9] == 1
                and measured["direction"] == row[10], "field identity")
        value = measured["time"]
        if row[7] is not None:
            require(type(value) is int and value == 0, "fixed time changed")
        else:
            require(row[8] is not None and value is None, "missing time replaced")


def assemble(matrix, fields):
    verify_fields(fields, matrix)
    cases = Counter(replay(s) for s in sample_index().values())
    expected = Counter(matrix["site_cases"])
    expected["replayed"] = expected.pop("observed_bag_only")
    require(cases == expected, "site trial mismatch")
    return dict(schema="stoneage.quest.exchange.site-checks.r1", carrier_sha256=CARRIER,
                matrix=matrix, create_fields=fields, disposable_save_results=dict(cases))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--npc-root", type=Path, required=True)
    args = parser.parse_args()
    evidence = report()
    print(json.dumps(assemble(evidence, measure(args.npc_root, evidence)), sort_keys=True, indent=1))
