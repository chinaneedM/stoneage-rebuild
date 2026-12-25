"""Fixed-site request and separate preloaded subset checks for events 13 and 45.

Each bit selects a single controlled inventory slot, never an acquisition.
Only the issued item is produced by the initial empty-bag request. A service
boundary preserves calls already observed but has no returned actor image.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_ruri import SERVICE
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-COLLECTIONS-20261226.json"
BLOB = "252243245f39e07a74147cf7f4c25893dc1d11d5"
PATHS = {13: "sainasu/event/event13_1", 45: "extra/event/hougyoku"}
LEVELS = {13: 16, 45: 60}
ITEMS = {13: (2431, 2428, 2429, 2430), 45: (2764, 2760, 2761, 2762, 2763)}
REWARDS = {13: 2450, 45: 2765}
FULL = {n: (1 << len(items)) - 1 for n, items in ITEMS.items()}


class CollectionProbe(RequestProbe):
    allowed_flags = frozenset(PATHS)


def subset(n, mask):
    require(type(n) is int and n in PATHS and type(mask) is int and 0 <= mask <= FULL[n], "subset")
    ids = tuple(item for i, item in enumerate(ITEMS[n]) if mask & (1 << i))
    return Start(ids, (n,), (), LEVELS[n])


def controls(n):
    level = LEVELS[n]
    empty = Start(level=level)
    loaded = subset(n, FULL[n])
    yield "low", replace(empty, level=level - 1), None
    yield "high", replace(empty, level=level + 1), None
    yield "last", replace(empty, ids=(2479,) * 14), None
    yield "full", replace(empty, ids=(2479,) * 15), None
    yield "abandon", subset(n, 1), None
    yield "held", replace(subset(n, 1), now=()), None
    yield "completed", Start((REWARDS[n],), (), (n,), level), None
    yield "without_flag", replace(loaded, now=()), None
    yield "low_delivery", replace(loaded, level=level - 1), None
    yield "full_delivery", replace(loaded, ids=(2479,) * (15 - len(loaded.ids)) + loaded.ids), None
    yield "duplicate", replace(loaded, ids=(*loaded.ids, loaded.ids[1])), None
    for fault in ("factory", "insert"):
        yield "request_" + fault, empty, fault
        yield "delivery_" + fault, loaded, fault


def _message(probe, script, bag, work):
    # Match only the already observed immediate grant at the 13 replacement message.
    opening, bag, work = probe.step(script, bag, work, None, None, None)
    require(_selected(opening) == [1, 1] and opening["header"] == [0, 4, 231]
            and opening["stop"] == "return" and probe.gold == 99 and not opening["writes"]
            and not opening["prices"] and probe.ops == [["create"], ["insert"], ["take", 13]],
            "13 replacement opening")
    opening.update(ops=probe.ops, state=probe.state(bag))
    ack, _, _ = probe.stage(script, bag, work, opening["header"], 4)
    require(ack["header"] is None, "13 acknowledgment")
    return compact(dict(phases=[opening, ack], cancel=None))


def _service(probe, script, bag, work, fault):
    opening, bag, work = probe.stage(script, bag, work)
    require(_selected(opening) == [0, 1] and opening["header"] == [0, 12, 235], "45 opening")
    decline, rejected, _ = probe.stage(script, bag, work, opening["header"], 8)
    require(not decline["header"] and not decline["ops"] and rejected == bag, "45 decline")
    decision, bag, work = probe.stage(script, bag, work, opening["header"], 4)
    require(_selected(decision) == [0, 1] and decision["header"] == [0, 1, 430], "45 decision")
    try:
        probe.stage(script, bag, work, decision["header"], 1, fault)
    except ValueError as error:
        if not str(error).startswith("unsupported call " + SERVICE + " at "):
            raise
    else:
        raise ValueError("45 service boundary changed")
    require(probe.gold == 99 and not probe.writes and not probe.prices, "45 wallet")
    return dict(selected=[[0, 1], [0, 1]], headers=[opening["header"], decision["header"]],
                decline=True, replies=[4, 1], stop=SERVICE, calls=probe.ops, requested=probe.requested,
                inserted=probe.added, cleared=probe.removed)


def _observe_one(probe, script, n):
    def run(start, *, fault=None, decline=False, option=4, message=False):
        bag, work = probe.start(start)
        if message:
            return _message(probe, script, bag, work)
        if n == 45 and start.level >= 60 and set(ITEMS[45]).issubset(start.ids):
            return _service(probe, script, bag, work, fault)
        trace, _, _ = talk(probe, script, bag, work, decline=decline, fault=fault, option=option)
        return compact(trace)
    request = run(Start(level=LEVELS[n]), decline=True)
    matrix = {}
    for mask in range(FULL[n] + 1):
        complete = mask == FULL[n] or (n == 13 and mask == 14)
        matrix[str(mask)] = run(subset(n, mask), decline=complete, option=4 if complete else 8,
                                message=n == 13 and not complete and not mask & 1)
    variants = {key: run(start, fault=fault) for key, start, fault in controls(n)}
    return dict(request=request, matrix=matrix, controls=variants)


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = CollectionProbe(raw, symbols(raw))
    return {str(n): _observe_one(probe, scripts[path], n) for n, path in PATHS.items()}


def _scope(root=None):
    npc, cat = read(NPC), frozen_catalogue()
    files = {row[0]: row for row in npc["source_files"]}
    records = indexed(npc["create_rows"])
    blocks = cat["source_event_blocks"]
    conditions = {
        13: ("NOWEV=13&ITEM=2428&ITEM=2429&ITEM=2430", "NOWEV=13&ITEM!=2431", "LV>15", "ENDEV=13"),
        45: ("LV>59&ITEM=2764&ITEM=2760&ITEM=2761&ITEM=2762&ITEM=2763", "LV>59", "LV>59&ENDEV=45", "LV>0"),
    }
    missing = sorted(i for values in ITEMS.values() for i in values[1:])
    require(not any(set(missing) & set(b["item_numeric_refs"].get(op, []))
                    for b in blocks for op in ("GetItem", "GetRandItem")), "material reference changed")
    sites = []
    for n, path in PATHS.items():
        site, end = paired_sites(n)
        name, ordinal = site["key"]
        row = records[name, ordinal]
        require(site == end and site["path"] == path and not site["same_cell"] and ordinal == 0
                and files[name][2] == site["create_sha256"] and row[4] == site["block_sha256"]
                and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", site["script_sha256"]]], "collection owner")
        if root is not None:
            raw = checked(root, "data/npc/" + name, tuple(files[name][1:3]))
            entries = list(iter_blocks(root / "data/npc" / name))[ordinal]
            fields = dict(entries)
            require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and len(fields) == len(entries)
                    and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                    and int(fields[b"time"]) == 0 and int(fields[b"createnum"]) == 1, "collection CREATE")
        script = [b for b in blocks if b["script_path"] == path]
        for i, (block, condition) in enumerate(zip(script, conditions[n], strict=True)):
            require(block["source_file_sha"] == site["script_sha256"] and block["source_End_found"]
                    and block["script_block_ordinal"] == i and ("NpcWarp" in block["source_operations"]) ==
                    (n == 45 and i == 0) and block["condition_expression_decoded_cp950_UTF8_sha256"] ==
                    sha256(condition.encode()).hexdigest(), "collection conditions")
        request = script[2 if n == 13 else 1]
        require(request["event_number"] == script[0]["event_number"] == n
                and request["raw_type"] == "REQUEST" and script[0]["raw_type"] == "ACCEPT"
                and request["item_numeric_refs"]["GetItem"] == [ITEMS[n][0]]
                and script[0]["item_numeric_refs"]["DelItem"] == sorted(ITEMS[n])
                and script[0]["item_numeric_refs"]["GetItem"] == [REWARDS[n]], "collection references")
        sites.append([n, site["floor"], site["x"], site["y"], row[4], digest(script)])
    return dict(sites=sites, absent_in_catalogue_grants=missing)


def _matrix(n, mask, row):
    state = subset(n, mask)
    if n == 45 and mask == FULL[n]:
        _check_service(row, "complete")
        return "stopped"
    if n == 13 and mask in (14, 15):
        expected = Start((2450,), (), (13,), 16)
        require(row["selected"] == [[0, 1]] * 3 and row["decline"] and row["inserted"] == [5]
                and row["cleared"] == ([5, 6, 7] if mask == 14 else [6, 7, 8, 5])
                and row["post"] == _post(expected), "independent 13 delivery")
        return "independent"
    if n == 13 and not mask & 1:
        expected = replace(state, ids=(*state.ids, 2431))
        require(row["selected"] == [[1, 1], None] and row["headers"] == [[4, 231]]
                and row["changes"] == [[0, [["create"], ["insert"], ["take", 13]]]]
                and row["inserted"] == [5 + len(state.ids)] and row["post"] == _post(expected),
                "immediate 13 correction")
        return "replacement"
    require(row["headers"][0] == [12, 232] and row["replies"][0] == 8 and not row["changes"]
            and row["post"] == _post(state), "partial inventory cancellation")
    return "kept"


def _check_service(row, key):
    first = 15 if key == "full_delivery" else 5
    cleared = list(range(first, first + 5))
    if key == "duplicate":
        cleared.insert(2, 10)
    ops = [["remove"]] * len(cleared) + [["create"]]
    if key != "delivery_factory":
        ops.append(["insert"])
    ops.extend([["clear", 45], ["finish", 45]])
    require(row == dict(selected=[[0, 1], [0, 1]], headers=[[0, 12, 235], [0, 1, 430]],
                        decline=True, replies=[4, 1], stop=SERVICE, calls=ops, requested=[2765],
                        inserted=[] if key in ("delivery_factory", "delivery_insert") else [first],
                        cleared=cleared), "45 unsupported service boundary")


def _check_controls(n, variants):
    require(set(variants) == {k for k, *_ in controls(n)}, "collection control coverage")
    stopped = {"without_flag", "full_delivery", "duplicate", "delivery_factory", "delivery_insert"}
    for key, state, fault in controls(n):
        row = variants[key]
        if n == 45 and key in stopped:
            _check_service(row, key)
            continue
        post = state
        if key in ("high", "held", "last", "without_flag"):
            post = replace(state, ids=(*state.ids, ITEMS[n][0]), now=(n,))
            require(row["inserted"] == [5 + len(state.ids)] and row["requested"] == [ITEMS[n][0]],
                    "collection request")
        elif key == "abandon":
            post = replace(state, now=(), field17=19)
            require(not row["cleared"] and row["changes"] == [[1, [["clear", n], ["field17", 19]]]],
                    "retained request item")
        elif key in ("low", "full", "completed") or (n == 45 and key == "low_delivery"):
            require(not row["changes"] and not row["requested"], "unavailable request")
        elif key.startswith("request_"):
            require(fault and not row["inserted"] and row["requested"] == [ITEMS[n][0]], "lost request item")
        else:
            require(n == 13 and row["requested"] == [2450] and row["selected"][0] == [0, 1], "13 independent grant")
            if key == "full_delivery":
                slots, ids = [17, 18, 19, 16], (2479,) * 11 + (2450,)
            else:
                slots = [6, 9, 7, 8, 5] if key == "duplicate" else [6, 7, 8, 5]
                ids = () if fault else (2450,)
            require(row["cleared"] == slots and row["inserted"] == ([] if fault else [min(slots)]),
                    "13 debit and grant")
            post = replace(state, ids=ids, now=(), end=(13,))
        require(row["post"] == _post(post), "collection control state")


def _package(obs, source):
    require(set(obs) == set(map(str, PATHS)), "collection coverage")
    summary, specs = {}, []
    for n in PATHS:
        sample = obs[str(n)]
        require(set(sample) == {"request", "matrix", "controls"} and
                set(sample["matrix"]) == set(map(str, range(FULL[n] + 1))), "incomplete subset matrix")
        request = sample["request"]
        require(request["post"] == _post(subset(n, 1)) and request["decline"]
                and request["inserted"] == [5] and request["requested"] == [ITEMS[n][0]]
                and request["changes"] == [[1 if n == 13 else 2, [["create"], ["insert"], ["take", n]]]],
                "initial request")
        totals = {}
        for mask, row in sample["matrix"].items():
            status = _matrix(n, int(mask), row)
            totals[status] = totals.get(status, 0) + 1
        _check_controls(n, sample["controls"])
        summary[str(n)] = totals
        specs.extend([n, k, asdict(s), fault] for k, s, fault in controls(n))
    return dict(schema="stoneage.quest.request-collections.r1", carrier_sha256=CARRIER, sources=source,
                balance=99, levels={str(n): lv for n, lv in LEVELS.items()},
                mask_bits={str(n): list(ids) for n, ids in ITEMS.items()}, controls_sha256=digest(specs),
                observations=obs, summary=summary,
                limits=dict(material_acquisition=False, full_journey=False, service_executed=False,
                            returned_45_delivery=False, native_rollback=False, movement=False,
                            live_presence=False, native_inventory=False, player_write=False, battle=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "collection receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
