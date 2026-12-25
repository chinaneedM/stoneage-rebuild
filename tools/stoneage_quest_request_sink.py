"""Offline Q18 event 40 windows on the pinned PC carrier.

The controlled END4 request and the grant attempt run up to an unsupported
NPC call. Only a separate, preloaded input reaches the final callback. No
NPC relocation, random choice, actual travel, or player writes are attempted.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_ruri as ruri
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, REPORTS, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-SINK-20261226.json"
BLOB = "3972993a56beb82a262189e2c01dada1bb140d98"
CREATE = "giiru/event/sink/sink.create"
PATHS = {i: f"giiru/event/sink/sink0{i}" for i in (7, 1, 2)}
ORDER = (7, 1, 2)
NUMBERS = (40, -1, 40)
SECTIONS = (2, 1, 0)
STATES = (Start(end=(4,)), Start(now=(40,), end=(4,)),
          Start((2706,), (40,), (4,)), Start((2707,), (), (4, 40), 1, 21))


class SinkProbe(RequestProbe):
    allowed_flags = frozenset((4, 39, 40, 165, 177))


def controls():
    start, active, loaded, done = STATES
    yield "without_4", 7, Start(), {}
    yield "active_4", 7, Start(now=(4,)), {}
    yield "retained_4", 7, Start((2417,) * 15, (4,)), {}
    yield "only_39", 7, Start(end=(39,)), {}
    yield "request_zero", 7, replace(start, level=0), {}
    yield "request_full", 7, replace(start, ids=(2479,) * 15), {}
    yield "request_with_item", 7, replace(start, ids=(2706,)), {}
    yield "repeat_7", 7, active, dict(option=8)
    yield "held_7", 7, loaded, {}
    yield "premature_1", 1, start, {}
    yield "held_1", 1, loaded, {}
    yield "missing_2706", 2, active, {}
    yield "only_now40", 2, Start(now=(40,)), {}
    yield "without_4_active40", 7, Start(now=(40,)), {}
    yield "missing_40", 2, replace(loaded, now=()), {}
    yield "missing_4", 2, replace(loaded, end=()), {}
    yield "uncompleted_4", 2, replace(loaded, now=(4, 40), end=()), {}
    yield "final_zero", 2, replace(loaded, level=0), {}
    yield "final_full", 2, replace(loaded, ids=(2479,) * 14 + loaded.ids), {}
    yield "final_double", 2, replace(loaded, ids=(2706, 2706)), {}
    yield "final_loss", 2, loaded, dict(drift=(2, ()))
    for site in ORDER:
        yield f"completed_{site}", site, done, {}
    for fault in ("factory", "insert"):
        yield f"final_{fault}", 2, loaded, dict(fault=fault)


def service_controls():
    for key, count in (("last", 14), ("full", 15)):
        yield key, replace(STATES[1], ids=(2479,) * count), None
    yield "without_4", Start(now=(40,)), None
    yield "level_zero", replace(STATES[1], level=0), None
    for fault in ("factory", "insert"):
        yield fault, STATES[1], fault


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = SinkProbe(raw, symbols(raw))
    request, bag, work = talk(probe, scripts[PATHS[7]], *probe.start(STATES[0]), decline=True)
    boundary = ruri._boundary(probe, scripts[PATHS[1]], bag, work)
    separate, _, _ = talk(probe, scripts[PATHS[2]], *probe.start(STATES[2]), decline=True)
    variants = {}
    for key, site, state, options in controls():
        trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(state), **options)
        variants[key] = compact(trace)
    stops = {key: ruri._boundary(probe, scripts[PATHS[1]], *probe.start(state), fault)
             for key, state, fault in service_controls()}
    return dict(route=[compact(request)], boundary=boundary, independent=compact(separate),
                controls=variants, service_controls=stops)


def _scope(root=None):
    q, cat = _report("18"), frozen_catalogue()
    create = q["original_create"]
    require(create["path"] == CREATE, "Q18 owner file")
    rows = indexed(read(NPC)["create_rows"])
    endpoints = dict(zip((7, 2), paired_sites(40), strict=True))
    if root is not None:
        path = "data/npc/" + CREATE
        raw = checked(root, path, (create["bytes"], create["sha256"]))
        entries = list(iter_blocks(root / path))
        braces = list(re.finditer(rb"\{[^{}]*\}", raw))
    blocks = cat["source_event_blocks"]
    grants = [(r["script_path"], r["script_block_ordinal"]) for r in blocks
              if 2706 in r["item_numeric_refs"].get("GetItem", [])]
    require(grants == [(PATHS[1], 1)], "2706 grant coverage")
    conditions = {7: "ENDEV=4", 1: "NOWEV=40&ITEM!=2706", 2: "LV>0&NOWEV=40&ENDEV=4&ITEM=2706"}
    sections = []
    for n, section, number in zip(ORDER, SECTIONS, NUMBERS, strict=True):
        script = PATHS[n]
        src, = [s for s in q["original_script_rows"] if s["path"] == script]
        ref, = [s for s in q["active_changeevent_npc_rows"] if s["script"] == script]
        # Two extra brace matches precede the last active owner.
        index, brace = (12, 14) if n == 7 else (n, n)
        row = rows[CREATE, index]
        require(row[5:8] == [ref["floor"], ref["source_graphic_alias"], ref["xy"] * 2]
                and row[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", src["original_sha256"]]],
                "Q18 placement")
        if n in endpoints:
            site = endpoints[n]
            require(site["key"] == [CREATE, index] and site["raw_brace_ordinal"] == brace
                    and site["path"] == script and site["create_sha256"] == create["sha256"]
                    and site["block_sha256"] == row[4] and not site["same_cell"], "Q18 pair")
        if root is not None:
            lo, hi = row[2:4]
            fields = dict(entries[index])
            require(braces[brace].start() == lo and braces[brace].end() <= hi
                    and not raw[braces[brace].end():hi].strip() and sha256(raw[lo:hi]).hexdigest() == row[4]
                    and len(fields) == len(entries[index]) and int(fields[b"createnum"]) == 1
                    and int(fields[b"time"]) == 0 and fields[b"enemy"] == b"changeevent|file:" + script.encode(),
                    "Q18 CREATE extent")
        block, = [b for b in blocks if b["script_path"] == script and b["script_block_ordinal"] == section]
        require(block["event_number"] == number and block["source_file_sha"] == src["original_sha256"]
                and block["source_End_found"] and block["raw_type"] == ("REQUEST" if n == 7 else "ACCEPT")
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(conditions[n].encode()).hexdigest()
                and ("NpcWarp" in block["source_operations"]) == (n == 1)
                and block["end_set_flags"] == ([40] if n == 2 else []), "Q18 callback section")
        sections.append([n, section, row[5], *ref["xy"], index, brace, row[4], digest(block)])
    warp, = [r for r in q["repeated_NpcWarp_lists"] if r["script"] == PATHS[1]]
    return dict(report=REPORTS["18"], sections=sections, relocation_sha256=digest(warp))


def _initial():
    return dict(selected=[[2, 1], [2, 1], None, None, None], headers=[[12, 234], [32, 238], [32, 238], [1, 238]],
                replies=[4, 32, 32, 1], decline=True, stop="return", changes=[[1, [["take", 40]]]],
                cleared=[], requested=[], inserted=[], post=_post(STATES[1]))


def _independent():
    return dict(selected=[[0, 1]] * 3, headers=[[12, 235], [1, 430]], replies=[4, 1], decline=True,
                stop="return", cleared=[5], requested=[2707], inserted=[5], post=_post(STATES[3]),
                changes=[[2, [["remove"], ["create"], ["insert"], ["clear", 40], ["finish", 40], ["field17", 21]]]])


def _service(key):
    full = key == "full"
    return dict(selected=[[1, 1], [1, 1]], headers=[[0, 12, 235], [0, 1, 430]], decline=True,
                replies=[4, 1], stop="return" if full else ruri.SERVICE, next_header=[0, 1, 231] if full else None,
                calls=[] if full else [["create"]] if key == "factory" else [["create"], ["insert"]],
                requested=[] if full else [2706], inserted=[] if key in ("factory", "insert", "full")
                else [19 if key == "last" else 5], cleared=[])


def _check_controls(rows):
    require(set(rows) == {k for k, *_ in controls()}, "Q18 control coverage")
    messages = dict(held_7=1, premature_1=3, held_1=2, missing_2706=9, missing_40=11, missing_4=11,
                    uncompleted_4=11, only_now40=11, completed_7=0, completed_1=0, completed_2=8)
    for key, _, start, options in controls():
        row, state = rows[key], start
        if key in messages:
            require(row["selected"] == [[messages[key], 1], None] and row["headers"] == [[4, 231]]
                    and not row["changes"], "Q18 message choice")
        elif key.startswith("request_"):
            state = replace(start, now=(40,))
            require(row == dict(_initial(), decline=False, post=_post(state)), "Q18 request eligibility")
        elif key == "repeat_7":
            require(row["headers"][0] == [12, 232] and row["replies"][0] == 8
                    and not row["changes"], "Q18 cancellation rejected")
        elif key == "final_loss":
            state = STATES[1]
            require(row["selected"] == [[0, 1], [0, 1], [9, 1]] and not row["changes"], "Q18 stale confirmation")
        elif key in ("final_full", "final_double"):
            slot = 19 if key == "final_full" else 5
            state = replace(STATES[3], ids=(2479,) * (slot - 5) + (2707,))
            require(row["cleared"] == ([19] if slot == 19 else [5, 6]) and row["inserted"] == [slot],
                    "Q18 physical debit")
        elif "fault" in options:
            state = replace(STATES[3], ids=())
            require(row["requested"] == [2707] and not row["inserted"] and row["cleared"] == [5]
                    and row["changes"][0][1][-3:] == [["clear", 40], ["finish", 40], ["field17", 21]],
                    "Q18 grant failure")
        else:
            require(row["selected"] == [[-1, -1]] and row["stop"] == "_rand" and not row["changes"],
                    "Q18 unmatched input")
        require(row["post"] == _post(state), "Q18 control state")


def _package(obs, source):
    require(set(obs) == {"route", "boundary", "independent", "controls", "service_controls"}
            and obs["route"] == [_initial()] and obs["independent"] == _independent()
            and obs["boundary"] == _service("normal")
            and obs["service_controls"] == {k: _service(k) for k, *_ in service_controls()},
            "Q18 service separation")
    _check_controls(obs["controls"])
    specs = [[k, site, asdict(state), opts] for k, site, state, opts in controls()]
    specs.extend([k, 1, asdict(state), failure] for k, state, failure in service_controls())
    return dict(schema="stoneage.quest.request-sink.r1", carrier_sha256=CARRIER, sources=source,
                start=asdict(STATES[0]), independent_input=asdict(STATES[2]), balance=99,
                controls_sha256=digest(specs), observations=obs,
                limits=dict(earned_end4=False, service_executed=False, post_service_state=False,
                            random_selection=False, route_completed=False, reached_30016=False,
                            live_presence=False, native_inventory=False, native_flags=False,
                            field17_meaning=False, player_write=False, battle=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "Q18 observation")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
