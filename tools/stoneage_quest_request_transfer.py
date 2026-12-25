"""Verify the bounded three-stop transfer for events 7 and 8 on the PC sample.

Item 2414 is supplied as a test input. The positions are source points only.
These measurements do not link the item to another deployment or open a route.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, bindings, read
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_index import _report, _terms
from tools.stoneage_quest_request_probe import (
    Check, RequestProbe, Start, checked, compact, digest, frozen_catalogue, require, sources, symbols, talk,
)

PATHS = {i: f"jaruga/event/event07_{i}" for i in range(1, 11)}
CREATE = "jaruga/event/event07n.create"
ORDER = (1, 3, 2, 2, 1)
A = Start((2414,))
B = Start((2414, 2425), (7,))
C = Start((2414, 2425, 2424), (7,))
D = Start((2414,), end=(7,))
E = Start((2414, 2426), (8,), (7,))
F = Start((2414, 1206), end=(7, 8))
STATES = (A, B, C, D, E, F)
SIDE = (A, B, C, D, E, F, Start())
LIMITS = dict(item_2414_supplied=True, native_route=False, presence=False, flag_storage=False,
              insertion=False, production_write=False, field17_meaning=False)


class TransferProbe(RequestProbe):
    allowed_flags = frozenset((7, 8))


def source_scope():
    q, cat, npc = _report("13"), frozen_catalogue(), read(NPC)
    require(q["original_parent_RAR_sha256"] == CARRIER and q["prior_quest01_catalog_git_blob_sha1"] ==
            CATALOGUE_BLOB and not q["source_literal_crossfamily_item_2414"][
                "official_same_deployment_identity_verified"], "transfer source scope")
    sites = bindings(cat, npc)[0]
    points = {(m["floor"], p["create_ordinal"]): p["xy"] for m in q["original_map_source_observations"]
              for p in m["source_points"] if all(0 <= x < n for x, n in zip(p["xy"], m["geometry"], strict=True))}
    refs = {r["source_script"]: r for r in q["original_create_rows"]}
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]
              if b["script_path"] in PATHS.values()}
    scripts = {s["path"]: s for s in q["scripts"]}
    require(len(points) == len(refs) == len(scripts) == 10 and len(blocks) == 16, "transfer extent")
    owners, conditions = [], []
    for i, path in PATHS.items():
        site, = sites[path]
        ref, script = refs[path], scripts[path]
        require(site.key == (CREATE, ref["ordinal"]) and site.block_sha == ref["original_block_sha256"]
                and site.floor == ref["floor"] and site.graphic == ref["graphic_alias"]
                and [site.x, site.y] == ref["xy"] == points[site.floor, site.key[1]]
                and ref["source_script_sha256"] == script["sha256"], "transfer owner")
        owners.append([i, site.key[1], site.floor, site.x, site.y, site.graphic, ref["original_direction"]])
        for e in script["events"]:
            block = blocks.pop((path, e["ordinal"]))
            require((e["type"], e["event_number"]) == (block["raw_type"], block["event_number"])
                    and block["source_End_found"] and script["sha256"] == block["source_file_sha"]
                    and sha256(e["raw_condition"].encode()).hexdigest() ==
                    block["condition_expression_decoded_cp950_UTF8_sha256"], "transfer section")
            conditions.append([i, e["ordinal"], e["type"], e["event_number"], _terms(e["raw_condition"]),
                               block["item_numeric_refs"], block["end_set_flags"]])
    require(not blocks and {r["item_id"] for r in q["item_source_evidence"]} ==
            {1206, 2414, 2424, 2425, 2426}, "transfer item set")
    return dict(blob=REPORTS["13"], owners=owners, conditions=conditions)


def _originals(root):
    q = _report("13")
    file, = [r for r in q["source_files"] if r["path"] == CREATE]
    raw = checked(root, "data/npc/" + CREATE, (file["original_bytes"], file["sha256"]))
    blocks = list(iter_blocks(root / "data/npc" / CREATE))
    require(len(blocks) == 10, "transfer CREATE extent")
    for ref in q["original_create_rows"]:
        entries = blocks[ref["ordinal"]]
        fields = dict(entries)
        require(sha256(raw[ref["start_byte"]:ref["end_byte"]]).hexdigest() == ref["original_block_sha256"]
                and len(fields) == len(entries) and int(fields[b"time"]) == 0 and int(fields[b"createnum"]) == 1
                and fields[b"enemy"] == b"changeevent|file:" + ref["source_script"].encode("ascii"),
                "transfer CREATE file")
    # sources() has already checked the configured item table identity.
    lines = (root / "data/itemset.txt").read_bytes().splitlines()
    for item in q["item_source_evidence"]:
        record, = [r for r in item["original_rows"] if r["source_table"] == "itemset.txt"]
        require(sha256(lines[record["source_row_1based"] - 1]).hexdigest() ==
                record["original_line_without_newline_sha256"], "configured transfer item")


def checks():
    for i, (npc, state) in enumerate(zip(ORDER, STATES[:-1], strict=True)):
        if i != 2:
            for fault in ("factory", "insert"):
                yield Check(f"{i}-{fault}", PATHS[npc], state, fault=fault)
        missing = state.ids[1:]
        yield Check(f"{i}-no-pass", PATHS[npc], Start(missing, state.now, state.end))
        for at in ((1, 2) if i in (1, 2, 4) else (1,)):
            yield Check(f"{i}-pass-lost-{at}", PATHS[npc], state, drift=(at, missing))
        if i in (1, 2, 4):
            yield Check(f"{i}-no-flag", PATHS[npc], Start(state.ids, end=state.end))
            yield Check(f"{i}-lost-item", PATHS[npc], state, drift=(2, state.ids[:-1]))
            yield Check(f"{i}-extra-item", PATHS[npc], state, drift=(2, state.ids + state.ids[-1:]))
    for i in (0, 3):
        path, state = PATHS[ORDER[i]], STATES[i]
        yield Check(f"{i}-level0", path, Start(state.ids, end=state.end, level=0))
        yield Check(f"{i}-full", path, Start(state.ids + (2479,) * 14, end=state.end))
        yield Check(f"{i}-already", path, Start(STATES[i+1].ids, end=state.end))
        for option in (4, 8):
            yield Check(f"{i}-active-{option}", path, STATES[i+1], option)
            yield Check(f"{i}-missing-{option}", path, Start(state.ids, STATES[i+1].now, state.end), option)
    yield Check("missing-2425", PATHS[3], Start((2414,), (7,)))
    yield Check("missing-2424", PATHS[2], B)
    yield Check("wrong-site", PATHS[2], A)
    yield Check("repeat-middle", PATHS[3], C)
    yield Check("middle-full", PATHS[3], Start(B.ids + (2479,) * 13, (7,)))
    yield Check("middle-no-task", PATHS[3], A)
    yield Check("middle-abandon", PATHS[1], C)
    yield Check("missing-7", PATHS[1], Start(E.ids, (8,)))
    yield Check("double-both", PATHS[2], Start(C.ids + C.ids[1:], (7,)))
    yield Check("end-7", PATHS[1], D)
    for n in (1, 2, 3):
        yield Check(f"end-8-{n}", PATHS[n], F)
    for n in range(4, 10):
        yield Check(f"neighbor-{n}", PATHS[n], B)


def _side(probe, scripts):
    # The numbered MESSAGE sets an active flag on opening. Observe this one
    # page separately, without weakening RequestProbe's no-early-write guard.
    results, follow = [], None
    for state in SIDE:
        row, bag, work = probe.step(scripts[PATHS[10]], *probe.start(state), None, None, None)
        require(row["header"] is None and not any(row[k] for k in
                ("writes", "prices", "cleared", "requested", "inserted")), "numbered MESSAGE boundary")
        results.append([_selected(row), row["stop"], probe.flag_reads, probe.ops, probe.state(bag)])
        if state == A:
            trial, _, _ = talk(probe, scripts[PATHS[1]], bag, work)
            follow = compact(trial)
    return dict(openings=results, follow=follow)


def _package(main, controls, side):
    trials = list(checks())
    return dict(schema="stoneage.quest.request-transfer.r1", carrier_sha256=CARRIER,
                source_sha256=digest(source_scope()), limits=LIMITS.copy(),
                inputs_sha256=digest([ORDER, [asdict(s) for s in SIDE], [asdict(c) for c in trials]]),
                main=main, controls=controls, numbered_message=side)


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, PATHS.values())
    _originals(root)
    probe = TransferProbe(raw, symbols(raw))
    main, controls = [], {}
    bag, work = probe.start(A)
    for i in ORDER:
        trace, bag, work = talk(probe, scripts[PATHS[i]], bag, work, decline=True)
        main.append(compact(trace))
    for c in checks():
        trace, _, _ = talk(probe, scripts[c.path], *probe.start(c.start),
                           option=c.option, fault=c.fault, drift=c.drift)
        controls[c.tag] = compact(trace)
    return _package(main, controls, _side(probe, scripts))


def _select(path, state, ids):
    """Reference the numbered observations only. A fallback has no invented dialogue."""
    if 2414 not in ids:
        return [-1, -1]
    if path == PATHS[1]:
        if 8 in state.now and 2426 in ids:
            return [0, 1]
        if state.level > 0 and 7 not in state.end:
            return [1, 1]
        return [2 if {7, 8} <= set(state.end) else 3, 1]
    if path == PATHS[2]:
        if 7 in state.now and {2424, 2425} <= set(ids):
            return [0, 1]
        if state.level > 0 and 7 in state.end and 8 not in state.end:
            return [1, 1]
        return [2, 1]
    if path == PATHS[3]:
        if 7 in state.now and 2425 in ids and 2424 not in ids:
            return [0, 1]
        return [1, 1] if 7 in state.end or 8 in state.end else [-1, -1]
    require(path in (PATHS[n] for n in range(4, 10)), "unreviewed transfer owner")
    return [0, 1]


def _expected(case, decline=False):
    s, path = case.start, case.path
    ids = case.drift[1] if case.drift else s.ids
    now, end, field = set(s.now), set(s.end), s.field17
    bag = dict(enumerate(ids, 5))
    selected = [_select(path, s, s.ids)]
    headers, replies, changes, cleared, requested, inserted, ops = [], [], [], [], [], [], []

    def issue(n):
        requested.append(n)
        ops.append(["create"])
        if case.fault != "factory":
            ops.append(["insert"])
        if not case.fault:
            slot = next(i for i in range(5, 20) if i not in bag)
            bag[slot] = n
            inserted.append(slot)

    def remove(n):
        for slot in sorted(k for k, item in bag.items() if item == n):
            ops.append(["remove"])
            cleared.append(slot)
            del bag[slot]

    def at(step):
        return _select(path, s, ids if case.drift and case.drift[0] <= step else s.ids)

    if path in (PATHS[1], PATHS[2]) and selected[0][0] == 1:
        n, item = (7, 2425) if path == PATHS[1] else (8, 2426)
        headers, replies = [[12, 232 if n in now else 234]], [case.option]
        selected.append(at(1))
        if n in now:
            if case.option == 4:
                remove(item)
                now.remove(n)
                field -= 1
                ops += [["clear", n], ["field17", field]]
        elif selected[1] == selected[0] and len(bag) < 15:
            issue(item)
            if not case.fault:
                now.add(n)
                ops.append(["take", n])
        if ops:
            changes.append([1, ops])
        if not case.fault:
            headers.append([1, 231])
            replies.append(1)
            selected.append(None)
    elif path in (PATHS[1], PATHS[2], PATHS[3]) and selected[0][0] == 0:
        headers, replies = [[12, 235], [1, 430]], [4, 1]
        selected.extend([at(1), at(2)])
        if selected[2] == selected[0]:
            if path == PATHS[3]:
                # This ACCEPT supplies an intermediate item only.
                if len(bag) == 15:
                    headers.append([1, 231])
                    replies.append(1)
                    selected.append(None)
                else:
                    issue(2424)
            else:
                if path == PATHS[2]:
                    n = 7
                    remove(2425)
                    remove(2424)
                else:
                    n = 8
                    remove(2426)
                    issue(1206)
                # Even failed creation/insertion calls led to completion here.
                now.remove(n)
                end.add(n)
                ops += [["clear", n], ["finish", n]]
            if ops:
                changes.append([2, ops])
    return dict(selected=selected, headers=headers, replies=replies, decline=decline,
                stop="_rand" if selected[0][0] == -1 else "return", changes=changes,
                cleared=cleared, requested=requested, inserted=inserted,
                post=[[[k, bag[k]] for k in sorted(bag)], sorted(now), sorted(end), s.level, field])


def _expected_side():
    rows = []
    for s in SIDE:
        done = 7 in s.end
        effect = not done and 2414 in s.ids
        choice = [0, 1] if effect else None if done else [-1, -1]
        reads = [["end", 7, int(done)]] * (2 if effect else 1)
        post = [[[i, n] for i, n in enumerate(s.ids, 5)], [7] if effect else list(s.now),
                list(s.end), s.level, s.field17]
        rows.append([choice, "return" if effect else "_rand", reads, [["take", 7]] if effect else [], post])
    follow = _expected(Check("follow", PATHS[1], Start((2414,), (7,))))
    return dict(openings=rows, follow=follow)


def verify_private(data):
    main = []
    for npc, before, after in zip(ORDER, STATES[:-1], STATES[1:], strict=True):
        row = _expected(Check("main", PATHS[npc], before), True)
        require(row["post"] == [[[i, n] for i, n in enumerate(after.ids, 5)], list(after.now),
                                list(after.end), after.level, after.field17], "transfer state discontinuity")
        main.append(row)
    controls = {c.tag: _expected(c) for c in checks()}
    expected = _package(main, controls, _expected_side())
    require(len(controls) == 63 and digest(expected) == digest(data), "transfer observation drift")
    return dict(steps=len(main), declines=sum(r["decline"] for r in main), controls=len(controls),
                faults=sum(bool(c.fault) for c in checks()), inventory_drift=sum(bool(c.drift) for c in checks()),
                failed_grant_but_finished=sum(bool(c.fault) and 8 in controls[c.tag]["post"][2] for c in checks()),
                stop_offers=sum(r["headers"][:1] == [[12, 232]] for r in controls.values()),
                message_openings=len(SIDE), message_take_calls=sum(bool(r[3]) for r in
                    expected["numbered_message"]["openings"]), message_followups=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root:
        report = private_check(args.root)
        verify_private(report)
        print(json.dumps(report, sort_keys=True))
    else:
        print(json.dumps(source_scope(), sort_keys=True))
