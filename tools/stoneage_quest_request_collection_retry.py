"""Independent controlled 13/45 delivery attempts with rotated physical slots.

The only variable between three attempts is reward failure injection. No
attempt inherits a previous partial debit. Missing service returns stay absent.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType

from tools import stoneage_quest_request_collections as events
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

TRACE = "85380593d7e33ad1bdf32ddc01a668a39e05d9b5a2a8f89f5811b3a25e008c3b"
FILLER = 2479
FAULTS = (None, "factory", "insert")
POINTS = ((4000, 53, 101), (2000, 44, 39), (5105, 14, 3), (6000, 58, 44))
ARGUMENT = "ccadf1b3b970129d004a961a0a656287935aa3d7cef92e9de32bc7c40bc22468"
SECTION = "9fdc5d49768ca941351c8aec32be2490c05e4f5562b8cdc8744c329092038f3a"


def _operands(root=None):
    """Check a literal argument. Neither location selection nor movement is assumed."""
    site, _ = events.paired_sites(45)
    block, = [b for b in events.frozen_catalogue()["source_event_blocks"]
              if b["script_path"] == events.PATHS[45] and b["script_block_ordinal"] == 0]
    require(block["source_section_decoded_cp950_normalized_UTF8_sha256"] == SECTION
            and block["source_file_sha"] == site["script_sha256"]
            and block["source_operations"]["NpcWarp"] == 1 and block["source_type_line"] == 9
            and POINTS[-1] == (site["floor"], site["x"], site["y"]), "unbound service reference")
    arg = ",".join(".".join(map(str, p)) for p in POINTS).encode("ascii")
    require(sha256(arg).hexdigest() == ARGUMENT, "changed service operands")
    if root is not None:
        raw = events.checked(Path(root).resolve(), "data/npc/" + site["path"], (1944, site["script_sha256"]))
        section = "\n".join(raw.decode("cp950").splitlines()[7:18]) + "\n"
        require(sha256(section.encode()).hexdigest() == SECTION
                and raw.splitlines()[13] == b"NpcWarp:" + arg, "changed service source")
    return dict(line=14, argument_sha256=ARGUMENT, section_sha256=SECTION, operands=POINTS,
                chosen=None, returned=False)


def layouts(n):
    items = events.ITEMS[n]
    yield "full", items
    yield "open", items
    if n == 13:
        yield "materials", items[1:]
        yield "materials-open", items[1:]
    for item in items:
        yield "double-" + str(item), (*items, item)


def seeds():
    for n in events.PATHS:
        for name, items in layouts(n):
            for shift in range(15):
                # Spread items around the inventory. A step of four visits
                # all fifteen positions before repeating a slot.
                bag = dict.fromkeys(range(5, 20), FILLER)
                for k, item in enumerate(items):
                    bag[5 + (shift + 4*k) % 15] = item
                if name.endswith("open"):
                    require(bag.pop(5 + (shift + 2) % 15) == FILLER, "occupied test hole")
                initial = Start(tuple(bag.values()), (n,), (), events.LEVELS[n])
                yield (n, name, shift), initial, tuple(bag.items())


def _observe(job):
    raw, scripts, cases = job
    probe = events.CollectionProbe(raw, symbols(raw))
    result = []
    for key, initial, slots in cases:
        n = key[0]
        script = scripts[events.PATHS[n]]
        rows = []
        for fault in FAULTS:
            _, work = probe.start(initial)
            bag = {k: (v, 1) for k, v in slots}
            if n == 45:
                row = events._service(probe, script, bag, work, fault)
            else:
                trace, _, _ = talk(probe, script, bag, work, fault=fault)
                row = compact(trace)
            rows.append(row)
        result.append([list(key), list(map(list, slots)), rows])
    return result


def _measure(root):
    root = Path(root).resolve()
    events._scope(root)
    raw, scripts = sources(root, events.PATHS.values())
    cases = list(seeds())
    jobs = [(raw, scripts, cases[i:i+15]) for i in range(0, len(cases), 15)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        return [entry for batch in pool.map(_observe, jobs) for entry in batch]


def _project(n, slots, fault):
    order = (2428, 2429, 2430, 2431) if n == 13 else (2764, 2760, 2761, 2762, 2763)
    cleared = [k for wanted in order for k, item in slots if item == wanted]
    keep = {k: item for k, item in slots if item == FILLER}
    require(len(cleared) + len(keep) == len(slots), "unrecognized collection input")
    calls = [["remove"] for _ in cleared] + [["create"]]
    if fault != "factory":
        calls.append(["insert"])
    calls.extend([["clear", n], ["finish", n]])
    inserted = []
    if fault is None:
        position = next(k for k in range(5, 20) if k not in keep)
        inserted.append(position)
        keep[position] = events.REWARDS[n]
    common = dict(cleared=cleared, requested=[events.REWARDS[n]], inserted=inserted, replies=[4, 1])
    if n == 45:
        # Only the prefix, including the attempted insert. Never a post-image.
        return dict(common, selected=[[0, 1], [0, 1]], headers=[[0, 12, 235], [0, 1, 430]],
                    decline=True, calls=calls, stop=events.SERVICE)
    post = [list(map(list, sorted(keep.items()))), [], [13], 16, 20]
    return dict(common, selected=[[0, 1], [0, 1], [0, 1]], headers=[[12, 235], [1, 430]],
                decline=False, changes=[[2, calls]], stop="return", post=post)


def _expand():
    return [[list(key), list(map(list, slots)), [_project(key[0], slots, f) for f in FAULTS]]
            for key, _, slots in seeds()]


def _scope():
    from tools import stoneage_quest_exchange_initialization as index
    from tools.stoneage_quest_exchange_sites import _load

    events.load_report()
    shard = _load(index.SHARD, index.PINS[index.SHARD])
    filler, = [row for row in shard["rows"] if row[0] == FILLER]
    require(filler[1] == filler[2] and len(filler[1]) == 64, "unbound filler")
    blocks = events.frozen_catalogue()["source_event_blocks"]
    require(not any(FILLER in ids for block in blocks if block["script_path"] in events.PATHS.values()
                    for ids in block["item_numeric_refs"].values()), "filler touches a task")


def _bind(observed):
    _scope()
    require(digest(observed) == TRACE, "changed collection delivery trace")
    bound = {}
    for (key, initial, slots), (actual, places, rows) in zip(seeds(), observed, strict=True):
        require(actual == list(key) and places == list(map(list, slots)) and key not in bound,
                "wrong collection start")
        for fault, row in zip(FAULTS, rows, strict=True):
            require(serialize(row) == serialize(_project(key[0], slots, fault)), "wrong delivery observation")
        bound[key] = initial, slots, tuple(rows)
    return MappingProxyType(bound)


@cache
def plans():
    return _bind(_expand())


def report(root=None):
    cases = plans() if root is None else _bind(_measure(root))
    counts = Counter()
    for (n, name, _), (initial, slots, rows) in cases.items():
        counts["cases"] += 1
        counts["full" if len(slots) == 15 else "vacancy"] += 1
        if name.startswith("double-"):
            counts["duplicate"] += 1
        if 2431 not in initial.ids and n == 13:
            counts["without_2431"] += 1
        success, *failed = rows
        counts["preexisting_gap" if success["inserted"][0] not in success["cleared"] else "new_gap"] += 1
        if n == 45:
            require(all("post" not in r and r["stop"] == events.SERVICE for r in rows), "service return")
            counts["stopped_45"] += len(rows)
        else:
            counts["reward_13"] += 1
            counts["missing_13"] += len(failed)
        counts["attempts"] += len(rows)
    require(counts == dict(cases=225, full=180, vacancy=45, duplicate=135, without_2431=30,
                           new_gap=220, preexisting_gap=5, stopped_45=315,
                           reward_13=120, missing_13=240, attempts=675), "collection retry totals")
    return dict(schema="stoneage.quest.collection-retry.r1", source=events.BLOB, observations_sha256=TRACE,
                faults=FAULTS, counts=dict(counts), service=_operands(root),
                limits=dict(first_free_test_double=True, acquired=False, native_inventory=False,
                            native_retry=False, service_returned=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
