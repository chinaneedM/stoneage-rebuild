"""Offline Q16 numeric handoff checks on the supplied PC records.

Callbacks execute in isolation. The controls use disposable inventories,
including a split failure of an otherwise two-item grant.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, REPORTS, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-JARUGA-20261225.json"
BLOB = "e2d75d1d51af113380df12fe78f471ea772afbd6"
CREATE = "jaruga/event/20501ev.create"
PATHS = {i: f"jaruga/event/20501ev{i}" for i in (1, 2, 3)}
ORDER = (3, 1, 2, 1, 3)
NUMBERS = (18, 19, -1, 19, 18)
SECTIONS = (5, 4, 1, 1, 2)
STATES = (
    Start(level=15), Start((2466,), (18,), (), 15), Start((2466, 2463), (18, 19), (), 15),
    Start((2466, 2463, 2464), (18, 19), (), 15), Start((2465,), (18,), (19,), 15),
    Start((2465, 2467, 2484), (), (18, 19), 15),
)


class JarugaProbe(RequestProbe):
    allowed_flags = frozenset((18, 19))
    fail_at = None

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if self.fail_at is not None and name in ("_ITEM_makeItemAndRegist", "_CHAR_addItemSpecificItemIndex"):
            # Count from the first creation in this callback. Apply the
            # existing test double's fault only to the indicated request.
            index = len(self.requested) + int(name == "_ITEM_makeItemAndRegist")
            failure = self.failure
            try:
                self.failure = failure if index == self.fail_at else None
                return super().visit(cpu, pc, size, user)
            finally:
                self.failure = failure
        return super().visit(cpu, pc, size, user)


def controls():
    yield "low", 3, Start(level=14), None, None
    yield "high", 3, Start(level=16), None, None
    yield "premature", 1, STATES[0], None, None
    yield "no_input", 2, STATES[1], None, None
    yield "repeat_middle", 2, STATES[3], None, None
    yield "repeat_19", 1, STATES[4], None, None
    yield "repeat_18", 3, STATES[5], None, None
    yield "return_19", 1, STATES[5], None, None
    yield "missing_2463", 1, replace(STATES[3], ids=(2466, 2464)), None, None
    yield "missing_2466", 1, replace(STATES[3], ids=(2463, 2464)), None, None
    for i, site in enumerate(ORDER):
        for fault in ("factory", "insert"):
            for target in ((1, 2) if i == 4 else (1,)):
                yield f"{i}_{fault}_{target}", site, STATES[i], fault, target
        for free in (0, 1, 2):
            start = STATES[i]
            state = replace(start, ids=start.ids + (2479,) * (15-free-len(start.ids)))
            yield f"{i}_space_{free}", site, state, None, None


def _measure(probe, scripts):
    bag, work = probe.start(STATES[0])
    route, variants = [], {}
    for site in ORDER:
        trace, bag, work = talk(probe, scripts[PATHS[site]], bag, work, decline=True)
        route.append(compact(trace))
    for key, site, start, fault, target in controls():
        probe.fail_at = target
        trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(start), fault=fault)
        variants[key] = compact(trace)
        if target is not None:
            require(len(variants[key]["requested"]) >= target, "missing fault target")
    return dict(route=route, controls=variants)


def _loaded(probe, scripts, occupied):
    """Carry actual handles across successive calls. Stop on a missing grant."""
    bag, work = probe.start(replace(STATES[0], ids=(2479,) * occupied))
    result = []
    for i, site in enumerate(ORDER):
        trace, bag, work = talk(probe, scripts[PATHS[site]], bag, work, decline=True)
        row = compact(trace)
        result.append(row)
        if len(row["inserted"]) != (2 if i == 4 else 1):
            break
    return result


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = JarugaProbe(raw, symbols(raw))
    observed = _measure(probe, scripts)
    probe.fail_at = None
    observed["loaded"] = {str(n): _loaded(probe, scripts, n) for n in (11, 12, 13, 14, 15)}
    return observed


def _scope(root=None):
    report = _report("16")
    create, = [r for r in report["source_files"] if r["path"] == CREATE]
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, (create["bytes"], create["sha256"]))
        records = list(iter_blocks(root / "data/npc" / CREATE))
    blocks = {(r["script_path"], r["script_block_ordinal"]): r for r in frozen_catalogue()["source_event_blocks"]
              if r["script_path"] in PATHS.values()}
    sections = []
    for i, num, ordinal in zip(ORDER, NUMBERS, SECTIONS, strict=True):
        path = PATHS[i]
        script, = [r for r in report["source_event_blocks"] if r["path"] == path]
        ref, = [r for r in report["source_creates"] if r["script_ref"] == path]
        section = script["events"][ordinal]
        block = blocks[path, ordinal]
        require(section["event_no"] == block["event_number"] == num and block["source_End_found"]
                and section["type"] == block["raw_type"] == ("REQUEST" if ordinal >= 4 else "ACCEPT")
                and block["source_file_sha"] == script["sha256"] and ref["ordinal"] == i-1
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == section["predicate_sha256"]
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == section["section_sha256"],
                "Q16 source section")
        if num != -1:
            req, acc = paired_sites(num)
            require(req == acc and req["key"] == [CREATE, i-1] and req["path"] == path
                    and req["script_sha256"] == script["sha256"] and req["floor"] == ref["floor"]
                    and req["birth_rect"] == ref["borncorner"], "Q16 source owner")
        if root is not None:
            fields = dict(records[i-1])
            start, end = ref["source_offset_start"], ref["source_offset_end_exclusive"]
            require(sha256(raw[start:end]).hexdigest() == ref["original_block_sha256"]
                    and len(fields) == len(records[i-1]) and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                    and int(fields[b"createnum"]) == 1 and int(fields[b"time"]) == 0, "Q16 private owner")
        sections.append([i, ordinal, ref["original_block_sha256"], section["section_sha256"], section["controls"]])
    require([r[-1].get("DelItem") for r in sections] ==
            [None, None, ["2463*1"], ["2464,2466,2463"], ["2465*1"]], "deletion forms")
    return dict(source=REPORTS["16"], sections=sections)


def _check_success(rows, occupied):
    # Keep the physical order and exact reply that publishes each handoff.
    pad = (2479,) * occupied
    require(len(rows) == (16 - occupied if occupied > 12 else 5), "length of carried route")
    for i, row in enumerate(rows):
        sel = [SECTIONS[i], 1]
        accept = i >= 2
        blocked = i == 15 - occupied and occupied > 12
        after = STATES[i if blocked else i+1]
        cleared = [occupied+k for k in (7, 5, 6)] if i == 3 else []
        requested = [[2466], [2463], [2464], [2465], [2467, 2484]][i]
        inserted = [[5], [6], [7], [5], [6, 7]][i]
        if blocked:
            inserted = []
            if i < 2:
                requested = []
        ops = [["remove"]] * len(cleared) + [["create"], ["insert"]] * len(requested)
        if not blocked and i < 2:
            ops.append(["take", NUMBERS[i]])
        if i >= 3:
            ops.extend([["clear", NUMBERS[i]], ["finish", NUMBERS[i]]])
        expected = dict(selected=[sel, sel, sel if accept else None], replies=[4, 1],
                        headers=[[12, 235], [1, 430]] if accept else [[12, 234], [1, 231]],
                        changes=[[2 if accept else 1, ops]] if ops else [], cleared=cleared,
                        requested=requested, inserted=[k+occupied for k in inserted], decline=True,
                        post=_post(replace(after, ids=pad + after.ids)), stop="return")
        require(serialize(row) == serialize(expected), f"Q16 carrying {occupied} at step {i}")


def _control_row(key):
    """Expected fields of the 37 independent observations, not a route continuation."""
    row = dict(decline=False, stop="return", changes=[], cleared=[], requested=[], inserted=[])
    unselected = {"low": (3, Start(level=14)), "premature": (1, STATES[0]), "no_input": (2, STATES[1])}
    notices = {
        "repeat_middle": (2, STATES[3], 0),
        "repeat_19": (1, STATES[4], 3),
        "repeat_18": (3, STATES[5], 0),
        "return_19": (1, STATES[5], 3),
        "missing_2466": (1, replace(STATES[3], ids=(2463, 2464)), 0),
    }
    if key in unselected:
        site, state = unselected[key]
        row.update(selected=[[-1, -1]], headers=[], replies=[], stop="_rand", post=_post(state))
        return site, state, None, None, row
    if key in notices:
        site, state, ordinal = notices[key]
        row.update(selected=[[ordinal, 1], None], headers=[[4, 231]], replies=[4], post=_post(state))
        return site, state, None, None, row

    fault = target = None
    if key == "high":
        i, state = 0, Start(level=16)
    elif key == "missing_2463":
        i, state = 3, replace(STATES[3], ids=(2466, 2464))
    else:
        step, kind, n = key.split("_")
        require(step in ("0", "1", "2", "3", "4"), "unknown control step")
        i = int(step)
        state = STATES[i]
        if kind == "space":
            require(n in ("0", "1", "2"), "unknown capacity")
            state = replace(state, ids=state.ids + (2479,) * (15 - int(n) - len(state.ids)))
        else:
            require(kind in ("factory", "insert") and (n == "1" or (i == 4 and n == "2")),
                    "unknown failure target")
            fault, target = kind, int(n)

    selected = [SECTIONS[i], 1]
    ask = i < 2
    row.update(selected=[selected, selected, None if ask else selected], replies=[4, 1],
               headers=[[12, 234], [1, 231]] if ask else [[12, 235], [1, 430]], post=_post(state))
    if ask and fault:
        row.update(selected=[selected, selected], replies=[4], headers=[[12, 234]])
    if key in ("0_space_0", "1_space_0", "4_space_0"):
        if i == 4:
            row["selected"].append(None)
            row["headers"].append([1, 231])
            row["replies"].append(1)
        return ORDER[i], state, fault, target, row

    # These samples record the requested prefix even if an insertion fails.
    # A call to insert is distinct from a slot appearing in the returned bag.
    items = ([2466], [2463], [2464], [2465], [2467, 2484])[i]
    row["requested"] = items[:target]
    if i == 3:
        row["cleared"] = [6, 5] if key == "missing_2463" else [7, 5, 6]
    ops = [["remove"]] * len(row["cleared"])
    for attempt, _ in enumerate(row["requested"], 1):
        ops.append(["create"])
        if fault != "factory" or attempt != target:
            ops.append(["insert"])
    bag = dict(row["post"][0])
    for slot in row["cleared"]:
        del bag[slot]
    # Keep the original positions of every surviving filler. A factory or
    # insert failure in attempt two preserves only the first new item.
    free = [slot for slot in range(5, 20) if slot not in bag]
    issued = items[:target-1] if fault else items
    row["inserted"] = free[:len(issued)]
    bag.update(zip(row["inserted"], issued[:len(free)], strict=True))
    row["post"][0] = [list(pair) for pair in sorted(bag.items())]
    if ask and not fault:
        ops.append(["take", NUMBERS[i]])
        row["post"][1] = list(STATES[i+1].now)
    elif i >= 3:
        ops += [["clear", NUMBERS[i]], ["finish", NUMBERS[i]]]
        row["post"][1:3] = _post(STATES[i+1])[1:3]
    row["changes"] = [[1 if ask else 2, ops]]
    return ORDER[i], state, fault, target, row


def _check_controls(cases):
    from tools.stoneage_quest_request_delivery_evidence import _same

    specs = tuple(controls())
    require(type(cases) is dict and all(type(k) is str for k in cases)
            and len(cases) == len(specs) == 37 and set(cases) == {spec[0] for spec in specs},
            "control coverage")
    for key, site, state, fault, target in specs:
        owner, start, failure, attempt, expected = _control_row(key)
        require(type(state) is Start and type(state.ids) is type(state.now) is type(state.end) is tuple
                and _same([site, _post(state), fault, target], [owner, _post(start), failure, attempt]),
                f"changed Q16 input {key}")
        require(_same(cases[key], expected), f"changed Q16 control {key}")


def _package(obs, source):
    require(set(obs) == {"route", "controls", "loaded"} and set(obs["loaded"]) == {str(n) for n in range(11,16)},
            "incomplete journeys")
    _check_success(obs["route"], 0)
    for n, rows in obs["loaded"].items():
        _check_success(rows, int(n))
    _check_controls(obs["controls"])
    specs = [[n, i, asdict(start), fault, target] for n, i, start, fault, target in controls()]
    return dict(schema="stoneage.quest.request-jaruga.r1", carrier_sha256=CARRIER, source_sha256=digest(source),
                inputs_sha256=digest(specs), balance=99, observations=obs,
                limits=dict(level_earned=False, movement=False, live_presence=False, native_inventory=False,
                            native_rollback=False, native_flag_storage=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data)+"\n").encode()) == BLOB, "unverified Q16 observation")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
