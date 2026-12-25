"""Isolated Q28 event 1 window checks, starting at level one with empty slots.

Only numeric state and callback work integers are carried. Event 87 is an
independent input contrast, not a prerequisite or a completed route.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, bindings, git_blob, indexed, read, require, verify_site,
)
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-FIRST-20261226.json"
BLOB = "3c0ab67caf3b60eebf7f7fdc0882a8e849f9d6ae"
CREATE = "jaruga/event/event.create"
PATHS = {i: f"jaruga/event/event01_{i}" for i in (1, 2)}
ORDER = (1, 2, 1)
NUMBERS = (1, -1, 1)
SECTIONS = (1, 3, 0)
STATES = (Start(), Start(now=(1,)), Start((2401,), (1,)), Start((2427,), end=(1,)))


class FirstProbe(RequestProbe):
    allowed_flags = frozenset((1, 87))


def controls():
    yield "low", 1, Start(level=0), {}
    yield "premature", 2, STATES[0], {}
    yield "missing_keep", 1, STATES[1], dict(option=8)
    yield "missing_cancel", 1, STATES[1], {}
    yield "held", 2, STATES[2], {}
    yield "repeat_first", 1, STATES[-1], {}
    yield "repeat_second", 2, STATES[-1], {}
    yield "without_flag", 1, Start((2401,)), {}
    yield "other_now", 2, Start(now=(87,)), {}
    yield "other_end", 2, Start(end=(87,)), {}
    yield "both_now", 2, Start(now=(1, 87)), {}
    yield "earlier_message", 2, Start((1984,), (1,)), {}
    yield "double", 1, Start((2401, 2401), (1,)), {}
    yield "arrives", 2, STATES[1], dict(drift=(6, (2401,)))
    yield "lost", 1, STATES[2], dict(drift=(2, ()))
    for i in (1, 2):
        for fault in ("factory", "insert"):
            yield f"{i}_{fault}", ORDER[i], STATES[i], dict(fault=fault)


def _carry(probe, scripts, occupied):
    bag, work = probe.start(replace(STATES[0], ids=(2479,) * occupied))
    rows = []
    for index, n in enumerate(ORDER):
        trace, bag, work = talk(probe, scripts[PATHS[n]], bag, work, decline=True)
        row = compact(trace)
        rows.append(row)
        if index == 1 and not row["inserted"]:
            break
    return rows


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = FirstProbe(raw, symbols(raw))
    route = _carry(probe, scripts, 0)
    loaded = {str(n): _carry(probe, scripts, n) for n in (14, 15)}
    variants = {}
    for key, n, state, options in controls():
        trace, _, _ = talk(probe, scripts[PATHS[n]], *probe.start(state), **options)
        variants[key] = compact(trace)
    return dict(route=route, loaded=loaded, controls=variants)


def _scope(root=None):
    q, cat, npc = _report("28"), frozen_catalogue(), read(NPC)
    placements = bindings(cat, npc)[0]
    first, last = paired_sites(1)
    require(first == last and first["key"] == [CREATE, 0] and first["path"] == PATHS[1],
            "first request and completion owner")
    manifest, = [r for r in q["source_manifest"] if r["path"] == CREATE]
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, (manifest["bytes"], manifest["sha256"]))
        records = list(iter_blocks(root / "data/npc" / CREATE))
        rows = indexed(npc["create_rows"])
    sites, sections = [], []
    for n, path in PATHS.items():
        site, = placements[path]
        verify_site("28", q, site, path)
        require(site.key == (CREATE, n - 1) and site.file_sha == manifest["sha256"], "first CREATE identity")
        script, = [r for r in q["source_scripts"] if r["path"] == path]
        if root is not None:
            lo, hi = rows[site.key][2:4]
            fields = dict(records[n - 1])
            require(sha256(raw[lo:hi]).hexdigest() == site.block_sha and len(fields) == len(records[n - 1])
                    and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                    and int(fields[b"createnum"]) == 1 and int(fields[b"time"]) == 0,
                    "first source placement")
        sites.append([n, site.floor, site.x, site.y, site.block_sha, script["sha256"]])
        blocks = [b for b in cat["source_event_blocks"] if b["script_path"] == path]
        for i, (event, block) in enumerate(zip(script["events"], blocks, strict=True)):
            require(script["sha256"] == block["source_file_sha"]
                    and i == event["ordinal"] == block["script_block_ordinal"]
                    and event["event_no"] == block["event_number"] and event["type"] == block["raw_type"]
                    and event["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"]
                    and event["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    and event["exact_EventEnd_found"] and block["source_End_found"], "first section order")
            sections.append([n, i, event["event_no"], event["section_sha256"]])
        events = script["events"]
        if n == 1:
            require(events[1]["condition_literal"] == "LV>0" and not events[1]["commands"]
                    and events[0]["condition_literal"] == "NOWEV=1&ITEM=2401"
                    and events[0]["commands"] == dict(DelItem=["2401"], GetItem=["2427"], EndSetFlg=["1"]),
                    "first numbered pair")
        else:
            require(events[3]["condition_literal"] == "NOWEV=1&ITEM!=2401,NOWEV=87&ITEM!=2401,ENDEV=87&ITEM!=2401"
                    and events[3]["commands"] == dict(GetItem=["2401"]), "independent predicate groups")
    return dict(report=REPORTS["28"], sites=sites, sections=sections)


def _expected_route(occupied):
    pad = (2479,) * occupied
    slot, full = 5 + occupied, occupied == 15
    taken = _post(replace(STATES[1], ids=pad))
    via = [[3, 1], None] + [[3, 1]] * 5
    pages = [[32, 235], [12, 235]] + [[32, 430]] * 3 + [[1, 430]]
    rows = [
        dict(selected=[[1, 1], [1, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
             changes=[[1, [["take", 1]]]], cleared=[], requested=[], inserted=[], post=taken),
        dict(selected=via + ([None] if full else []), headers=pages + ([[1, 231]] if full else []),
             replies=[32, 4, 32, 32, 32, 1] + ([1] if full else []),
             changes=[] if full else [[6, [["create"], ["insert"]]]], cleared=[],
             requested=[] if full else [2401], inserted=[] if full else [slot],
             post=taken if full else _post(replace(STATES[2], ids=pad + (2401,)))),
    ]
    if not full:
        rows.append(dict(selected=[[0, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1],
                         changes=[[2, [["remove"], ["create"], ["insert"], ["clear", 1], ["finish", 1]]]],
                         cleared=[slot], requested=[2427], inserted=[slot],
                         post=_post(replace(STATES[3], ids=pad + (2427,)))))
    return [dict(row, decline=True, stop="return") for row in rows]


def _control_checks(rows):
    require(set(rows) == {name for name, *_ in controls()}, "first control coverage")
    for key, _, start, options in controls():
        row = rows[key]
        state = start
        if key in ("low", "premature", "repeat_first", "repeat_second", "held", "earlier_message"):
            choice = {"repeat_first": [2, 1], "held": [0, 1], "earlier_message": [1, 1]}.get(key, [-1, -1])
            require(row["selected"][0] == choice and row["stop"] == ("_rand" if choice[0] == -1 else "return")
                    and not row["changes"], "first idle observation")
        elif key in ("missing_keep", "missing_cancel"):
            cancel = key == "missing_cancel"
            state = Start(field17=19) if cancel else start
            require(row["headers"] == [[12, 232], [1, 231]] and row["replies"] == [4 if cancel else 8, 1]
                    and row["changes"] == ([[1, [["clear", 1], ["field17", 19]]]] if cancel else []),
                    "missing item decision")
        elif key == "without_flag":
            state = STATES[2]
            require(row["selected"][0] == [1, 1] and row["changes"] == [[1, [["take", 1]]]], "orphan item")
        elif key in ("other_now", "other_end", "both_now"):
            state = replace(start, ids=(2401,))
            group = {"other_now": 2, "other_end": 3, "both_now": 1}[key]
            require(row["selected"] == [[3, group], None] + [[3, group]] * 5
                    and row["inserted"] == [5] and row["requested"] == [2401], "grant alternative")
        elif key == "double":
            state = STATES[3]
            require(row["cleared"] == [5, 6] and row["inserted"] == [5], "duplicate removal")
        elif "drift" in options:
            arrived = key == "arrives"
            state = STATES[2] if arrived else STATES[1]
            require(row["selected"][-1] == ([0, 1] if arrived else [1, 1])
                    and not any(row[k] for k in ("changes", "cleared", "inserted", "requested")),
                    "last reply rescan")
        else:
            final = key.startswith("2_")
            ops = ([["remove"]] if final else []) + [["create"]]
            if options["fault"] == "insert":
                ops.append(["insert"])
            if final:
                ops.extend([["clear", 1], ["finish", 1]])
                state = Start(end=(1,))
            require(row["requested"] == [2427 if final else 2401] and not row["inserted"]
                    and row["cleared"] == ([5] if final else [])
                    and row["changes"] == [[2 if final else 6, ops]], "unobserved first failure")
        require(row["post"] == _post(state), "unexpected first control result")


def _package(obs, scope):
    require(set(obs) == {"route", "loaded", "controls"} and set(obs["loaded"]) == {"14", "15"}
            and digest(obs["route"]) == digest(_expected_route(0))
            and all(digest(rows) == digest(_expected_route(int(n))) for n, rows in obs["loaded"].items()),
            "first route or capacity")
    _control_checks(obs["controls"])
    specs = [[k, i, asdict(state), options] for k, i, state, options in controls()]
    return dict(schema="stoneage.quest.request-first.r1", carrier_sha256=CARRIER, sources=scope, balance=99,
                inputs_sha256=digest(specs), observations=obs,
                limits=dict(movement=False, live_presence=False, native_inventory=False,
                            native_flag_storage=False, native_rollback=False, event87_completed=False,
                            field17_meaning=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "first observation")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
