"""Isolated task-window regression for the four numbered Q11 combinations.

Records carry integers between callbacks, never a player location. The unnumbered
request makes a setter call with -1. Observe it without creating a synthetic flag.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_origin import ENTRY, OriginProbe
from tools.stoneage_quest_request_probe import (
    PERSON, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites


NAME = "STONEAGE-QUEST-REQUEST-GARUNA-20261225.json"
BLOB = "a08fa4790fb7e53696fd090f49df26db59409972"
PATHS = {n: f"giiru/event/garunaev{n}" for n in range(1, 7)}
CREATE = PATHS[1] + ".create"
PAIRS = {23: (2, 3), 24: (5, 6), 25: (1, 1), 26: (4, 4)}
CASES = tuple((a, b) for a in (23, 24) for b in (25, 26))
CONTROLLED = ((23, 25), (24, 26))


class GarunaProbe(OriginProbe):
    allowed_flags = frozenset(PAIRS)
    sentinel_result = 1

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == "_NPC_NowEventSetFlg":
            sp = cpu.reg_read(self.sp)
            ret, actor, flag = struct.unpack("<3I", cpu.mem_read(sp, 12))
            if flag == 0xffffffff:
                require(actor == PERSON and ret in self.allowed and self.sentinel_result in (0, 1),
                        "unnumbered request")
                self.ops.append(["take", -1])
                cpu.reg_write(self.ax, self.sentinel_result)
                cpu.reg_write(self.sp, sp + 4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)


def sequence(a, b):
    require((a, b) in CASES, "unknown combination")
    c = PAIRS[b][0]
    return (*PAIRS[a], c, 5 - c, c)


def states(a, b):
    start, swap, finish = (2499, 2502, 2504) if b == 25 else (2500, 2501, 2503)
    return (ENTRY, Start((2414,), (a,), (), 31), Start((2414,), (), (a,), 31),
            Start((2414, start), (b,), (a,), 31), Start((2414, swap), (b,), (a,), 31),
            Start((2414, finish), (), (a, b), 31))


def _controls(a, b):
    _, d, c, r, _ = sequence(a, b)
    _, first, done, taken, exchanged, last = states(a, b)
    yield "wrong_site", 9 - d, first, None
    yield "repeat_first", d, done, None
    yield "no_prior", c, ENTRY, None
    yield "no_2414", c, Start(end=(a,), level=31), None
    yield "full", c, Start((2414,) + (2479,) * 14, (), (a,), 31), None
    yield "abandon", c, taken, None
    yield "repeat_last", c, last, None
    yield "other_last", r, last, None
    for i, (site, start) in enumerate(((c, done), (r, taken), (c, exchanged))):
        for fault in ("factory", "insert"):
            yield f"{i}_{fault}", site, start, fault


def _observe(probe, scripts, a, b):
    bag, work = probe.start(ENTRY)
    route = []
    for site in sequence(a, b):
        trace, bag, work = talk(probe, scripts[PATHS[site]], bag, work, decline=True)
        route.append(compact(trace))
    return route


def _variants(probe, scripts, a, b):
    out = {}
    for key, site, start, fault in _controls(a, b):
        trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(start), fault=fault)
        out[key] = compact(trace)
    return out


def _measure(raw, scripts):
    probe = GarunaProbe(raw, symbols(raw))
    routes = {f"{a}-{b}": _observe(probe, scripts, a, b) for a, b in CASES}
    controls = {str(b): _variants(probe, scripts, a, b) for a, b in CONTROLLED}
    probe.sentinel_result = 0
    # Vary only the controlled setter result. No negative flag is stored in either run.
    contrasts = {}
    for a, b in CASES:
        site = sequence(a, b)[3]
        start = states(a, b)[3]
        trace, bag, work = talk(probe, scripts[PATHS[site]], *probe.start(start), decline=True)
        final, _, _ = talk(probe, scripts[PATHS[5 - site]], bag, work, decline=True)
        contrasts[f"{a}-{b}"] = digest([compact(trace), compact(final)])
    return dict(routes=routes, controls=controls, sentinel_zero=contrasts)


def _selection(a, b):
    return ([3, 1], [4 if a == 23 else 6, 1], [8, a - 22], [3, 1], [6, 1])


def source_scope(root=None):
    q = _report("11")
    ref, = [r for r in q["source_files"] if r["path"] == CREATE]
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, (ref["bytes"], ref["sha256"]))
        entries = list(iter_blocks(root / "data/npc" / CREATE))
    sites = {}
    for number, ids in PAIRS.items():
        for site, i in zip(paired_sites(number), ids, strict=True):
            require(site["path"] == PATHS[i] and site["key"] == [CREATE, i-1]
                    and site["create_sha256"] == ref["sha256"] and not site["same_cell"],
                    "unexpected task owner")
            r, = [r for r in q["source_creates"] if [r["file"], r["ordinal"]] == site["key"]]
            require(r["block_sha256"] == site["block_sha256"] and r["floor"] == site["floor"]
                    and r["borncorner_raw"] == [site["x"], site["y"]] * 2
                    and r["parameter_references"] == [[PATHS[i], "EXACT_SAME_NPC_SUBTREE_PATH", site["script_sha256"]]],
                    "unverified placement")
            if root is not None:
                block = entries[i-1]
                fields = dict(block)
                require(sha256(raw[r["start_byte"]:r["end_byte"]]).hexdigest() == site["block_sha256"]
                        and len(fields) == len(block) and int(fields[b"time"]) == 0 and int(fields[b"createnum"]) == 1
                        and fields[b"enemy"] == b"changeevent|file:" + PATHS[i].encode(), "private task owner")
            require(sites.setdefault(i, site) == site, "different handoff actor")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]
              if b["script_path"] in PATHS.values()}
    keys = set()
    for a, b in CASES:
        route = sequence(a, b)
        for i, (ord_, _), role, number in zip(route, _selection(a, b),
                ("REQUEST", "ACCEPT", "REQUEST", "REQUEST", "ACCEPT"), (a, a, b, -1, b), strict=True):
            key = (PATHS[i], ord_)
            row = blocks[key]
            require(row["raw_type"] == role and row["event_number"] == number
                    and row["source_file_sha"] == sites[i]["script_sha256"]
                    and row["source_End_found"], "numbered section mismatch")
            keys.add(key)
    require(len(sites) == 6 and len(keys) == 10, "Q11 coverage")
    return dict(report=REPORTS["11"], sites=sites, sections=digest([blocks[k] for k in sorted(keys)]))


def _post(state):
    return [[list(kv) for kv in enumerate(state.ids, 5)], list(state.now), list(state.end),
            state.level, state.field17]


def _expect_route(a, b, rows):
    """Check physical slot, branch and the exact page that changes the actor."""
    data = states(a, b)
    for i, (sel, s, row) in enumerate(zip(_selection(a, b), data[1:], rows, strict=True)):
        accept = i in (1, 4)
        prefix = i == 1 and a == 23
        pages = [[12, 235], [1, 430]] if accept else [[12, 234], [1, 231]]
        selected = [sel, sel, sel if accept else None]
        if prefix:
            selected.insert(1, None)
            pages.insert(0, [32, 235])
        cleared = [6] if i >= 3 else []
        inserted = [] if i == 1 else [5 if i == 0 else 6]
        ops = [["remove"]] * len(cleared) + [["create"], ["insert"]] * len(inserted)
        event = (a, a, b, -1, b)[i]
        ops += [["clear", event], ["finish", event]] if accept else [["take", event]]
        expected = dict(selected=selected, headers=pages, replies=([32] if prefix else []) + [4, 1],
                        decline=True, stop="return", changes=[[len(pages) if accept else 1, ops]],
                        cleared=cleared, requested=[s.ids[k-5] for k in inserted], inserted=inserted, post=_post(s))
        require(serialize(row) == serialize(expected), "different confirmation, flag or slot")


def _control_row(a, b, key):
    """Decode the independent input, its exact pages and any physical changes."""
    _, first_site, issuer, exchange, _ = sequence(a, b)
    initial, active, done, taken, swapped, finished = states(a, b)
    # The caller can visit either site after completion. A similar notice at
    # a wrong site or on a prior task is not an observation of that revisit.
    notices = {
        "wrong_site": (9 - first_site, active, 10 if a == 23 else 8),
        "repeat_first": (first_site, done, 6 if a == 23 else 8),
        "repeat_last": (issuer, finished, 9),
        "other_last": (exchange, finished, 5),
    }
    selected = [8, a-22]
    fault = None
    row = dict(selected=[selected, selected, None], headers=[[12, 234], [1, 231]],
               replies=[4, 1], decline=False, stop="return", changes=[], cleared=[],
               requested=[], inserted=[])
    if key in notices:
        owner, start, ordinal = notices[key]
        row.update(selected=[[ordinal, 1], None], headers=[[4, 231]], replies=[4])
    elif key == "no_prior":
        owner, start = issuer, initial
        row.update(selected=[[-1, -1]], headers=[], replies=[], stop="_rand")
    elif key == "full":
        owner, start = issuer, Start((2414,) + (2479,) * 14, end=(a,), level=31)
    elif key == "no_2414":
        owner, start = issuer, Start(end=(a,), level=31)
        item = taken.ids[-1]
        row.update(requested=[item], inserted=[5], changes=[[1, [["create"], ["insert"], ["take", b]]]],
                   post=[[[5, item]], [b], [a], 31, 20])
    elif key == "abandon":
        owner, start = issuer, taken
        row.update(headers=[[12, 232], [1, 231]], changes=[[1, [["clear", b], ["field17", 19]]]])
        row["post"] = _post(start)
        row["post"][1], row["post"][4] = [], 19
    else:
        index, _, fault = key.partition("_")
        require(index in ("0", "1", "2") and fault in ("factory", "insert"), "unknown failure case")
        i = int(index)
        owner, start = (issuer, exchange, issuer)[i], (done, taken, swapped)[i]
        # Failed creation has no insert call. An insert call on the other
        # failure branch does not supply a slot. The debit is still observed.
        ops = ([["remove"]] if i else []) + [["create"]] + ([["insert"]] if fault == "insert" else [])
        row["post"] = _post(start)
        row["requested"] = [(taken, swapped, finished)[i].ids[-1]]
        if i:
            row["cleared"] = [6]
            row["post"][0].pop()
        if i == 2:
            ops += [["clear", b], ["finish", b]]
            row.update(headers=[[12, 235], [1, 430]], selected=[[6, 1]] * 3)
            row["post"][1:3] = [[], [a, b]]
        else:
            row.update(headers=[[12, 234]], replies=[4], selected=[selected if not i else [3, 1]] * 2)
        row["changes"] = [[2 if i == 2 else 1, ops]]
    if "post" not in row:
        row["post"] = _post(start)
    return owner, start, fault, row


def _expect_controls(a, b, controls):
    # Import here because the branch evidence helpers also depend on _post.
    from tools.stoneage_quest_request_delivery_evidence import _same

    require(type(a) is type(b) is int and (a, b) in CONTROLLED, "unmeasured control pair")
    cases = tuple(_controls(a, b))
    require(type(controls) is dict and all(type(k) is str for k in controls)
            and len(cases) == len(controls) == 14
            and set(controls) == {r[0] for r in cases}, "control coverage")
    for key, site, start, fault in cases:
        owner, actor, failure, expected = _control_row(a, b, key)
        require(type(start) is Start and type(start.ids) is type(start.now) is type(start.end) is tuple
                and _same([site, _post(start), fault], [owner, _post(actor), failure]), "wrong control fixture")
        require(_same(controls[key], expected), f"different control {b}/{key}")
    return cases


def _package(scope, obs):
    tags = {f"{a}-{b}" for a, b in CASES}
    require(set(obs) == {"routes", "controls", "sentinel_zero"} and
            set(obs["routes"]) == set(obs["sentinel_zero"]) == tags and set(obs["controls"]) == {"25","26"},
            "missing measurements")
    for a, b in CASES:
        tag = f"{a}-{b}"
        rows = obs["routes"][tag]
        _expect_route(a, b, rows)
        require(obs["sentinel_zero"][tag] == digest(rows[-2:]), "setter return affected result")
    controls = []
    for a, b in CONTROLLED:
        cases = _expect_controls(a, b, obs["controls"][str(b)])
        controls.extend([key, i, asdict(start), fault] for key, i, start, fault in cases)
    return dict(schema="stoneage.quest.request-garuna.r1", carrier_sha256=CARRIER, source_sha256=digest(scope),
                start=asdict(ENTRY), controlled_balance=99, controls_sha256=digest(controls), observations=obs,
                limits=dict(travel=False, player_write=False, live_actors=False, level_earned=False,
                            native_flag_storage=False, native_inventory=False, native_rollback=False,
                            sentinel_semantics_verified=False, official_deployment=False))


def private_check(root):
    root = Path(root).resolve()
    return _package(source_scope(root), _measure(*sources(root, PATHS.values())))


def verify(data):
    expected = _package(source_scope(), data["observations"])
    require(serialize(data) == serialize(expected) and git_blob((serialize(data) + "\n").encode()) == BLOB,
            "unverified Q11 observation")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
