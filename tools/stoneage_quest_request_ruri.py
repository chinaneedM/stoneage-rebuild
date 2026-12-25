"""Q21 event 39 observations split at an unsupported NPC service.

END4 and the final two-item input are separate controlled fixtures. The service
is not executed or given a return value. No movement, live actor or save.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, bindings, git_blob, indexed, read, require,
)
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_sites import paired_sites

NAME = "STONEAGE-QUEST-REQUEST-RURI-20261226.json"
BLOB = "bc24d79238c13edbdf4e697ba962bd364d624504"
CREATE = "jaruga/event/ruri.create"
PATHS = {i: f"jaruga/event/ruri0{i}" for i in (1, 2, 3)}
# Section references only. STATES[2] is never produced by the stopped call.
ORDER = (2, 3, 1)
NUMBERS = (39, -1, 39)
SECTIONS = (1, 1, 0)
STATES = (Start(end=(4,)), Start((2699,), (39,), (4,)),
          Start((2699, 2698), (39,), (4,)), Start((2701,), (), (4, 39), 1, 21))
SERVICE = "_NPC_EventWarpNpc"


class RuriProbe(RequestProbe):
    allowed_flags = frozenset((4, 39, 178))


def controls():
    start, accepted, both, completed = STATES
    yield "without_4", 2, Start(), {}
    yield "active_4", 2, Start(now=(4,)), {}
    yield "retained_4", 2, Start((2417,) * 15, (4,), (), 1, 20), {}
    yield "level_0", 2, replace(start, level=0), {}
    yield "level_2", 2, replace(start, level=2), {}
    yield "early_3", 3, start, {}
    yield "early_1", 1, start, {}
    yield "repeat_2", 2, accepted, dict(option=8)
    yield "refill", 2, replace(accepted, ids=()), {}
    yield "held", 3, both, {}
    yield "missing_2698", 1, accepted, {}
    yield "missing_2699", 1, replace(both, ids=(2698,)), {}
    yield "without_39", 1, replace(both, now=()), {}
    yield "low_final", 1, replace(both, level=0), {}
    for i in ORDER:
        yield f"completed_{i}", i, completed, {}
    for n in (14, 15):
        yield f"occupied_{n}", 2, replace(start, ids=(2479,) * n), {}
    yield "full_final", 1, replace(both, ids=(2479,) * 13 + both.ids), {}
    for i, state in ((2, start), (1, both)):
        for fault in ("factory", "insert"):
            yield f"{i}_{fault}", i, state, dict(fault=fault)


def _boundary(probe, script, bag, work, fault=None):
    # Keep the stock observer's unsupported-call guard. Record the already
    # observed calls before the stop, without manufacturing a post-state.
    first, bag, work = probe.stage(script, bag, work)
    require(first["header"] == [0, 12, 235] and _selected(first) == [1, 1], "service offer")
    decline, rejected, _ = probe.stage(script, bag, work, first["header"], 8)
    require(not decline["header"] and not decline["ops"] and rejected == bag, "service decline")
    confirm, bag, work = probe.stage(script, bag, work, first["header"], 4)
    require(confirm["header"] == [0, 1, 430] and _selected(confirm) == [1, 1], "service decision")
    try:
        last, _, _ = probe.stage(script, bag, work, confirm["header"], 1, fault)
    except ValueError as error:
        if not str(error).startswith("unsupported call " + SERVICE + " at "):
            raise
        stop, header = SERVICE, None
    else:
        stop, header = last["stop"], last["header"]
    require(not probe.prices and not probe.writes and probe.gold == 99, "service wallet")
    return dict(selected=[_selected(first), _selected(confirm)], headers=[first["header"], confirm["header"]],
                decline=True, replies=[4, 1], stop=stop, next_header=header, calls=probe.ops,
                requested=probe.requested, inserted=probe.added, cleared=probe.removed)


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = RuriProbe(raw, symbols(raw))
    request, bag, work = talk(probe, scripts[PATHS[2]], *probe.start(STATES[0]), decline=True)
    boundary = _boundary(probe, scripts[PATHS[3]], bag, work)
    separate, _, _ = talk(probe, scripts[PATHS[1]], *probe.start(STATES[2]), decline=True)
    variants = {}
    for key, site, state, options in controls():
        trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(state), **options)
        variants[key] = compact(trace)
    stops = {}
    for key, pad, fault in (("last", 13, None), ("full", 14, None),
                            ("factory", 0, "factory"), ("insert", 0, "insert")):
        state = replace(STATES[1], ids=(2479,) * pad + (2699,))
        stops[key] = _boundary(probe, scripts[PATHS[3]], *probe.start(state), fault)
    return dict(route=[compact(request)], boundary=boundary, independent=compact(separate),
                controls=variants, service_controls=stops)


def _scope(root=None):
    report, cat, npc = _report("21"), frozen_catalogue(), read(NPC)
    placements, rows = bindings(cat, npc)[0], indexed(npc["create_rows"])
    numbered = dict(zip((2, 1), paired_sites(39), strict=True))
    manifest, = [r for r in report["source_manifest"] if r["path"] == CREATE]
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, (manifest["bytes"], manifest["sha256"]))
        records = list(iter_blocks(root / "data/npc" / CREATE))
    sections = []
    for n, ordinal, number in zip(ORDER, SECTIONS, NUMBERS, strict=True):
        path = PATHS[n]
        site, = placements[path]
        create, = [r for r in report["source_creates"] if r["script_ref"] == path]
        script, = [r for r in report["source_scripts"] if r["path"] == path]
        require(site.key == (CREATE, create["ordinal"]) == (CREATE, n - 1) and site.file_sha == manifest["sha256"]
                and (site.floor, site.graphic) == (create["floor"], create["graphic_alias"])
                and create["borncorner"] == [site.x, site.y] * 2, "Q21 source reference")
        if n in numbered:
            require(numbered[n]["key"] == list(site.key) and numbered[n]["script_sha256"] == script["sha256"]
                    and numbered[n]["block_sha256"] == site.block_sha, "Q21 pair")
        if root is not None:
            # The NPC index includes one trailing whitespace byte omitted by Q21.
            lo, hi = rows[site.key][2:4]
            fields = dict(records[n - 1])
            require(sha256(raw[lo:hi]).hexdigest() == site.block_sha and raw[hi - 1:hi].isspace()
                    and sha256(raw[lo:hi - 1]).hexdigest() == create["source_block_sha256"]
                    and len(fields) == len(records[n - 1]) and int(fields[b"time"]) == 0
                    and int(fields[b"createnum"]) == 1 and fields[b"enemy"] == b"changeevent|file:" + path.encode(),
                    "Q21 CREATE extents")
        blocks = [b for b in cat["source_event_blocks"] if b["script_path"] == path]
        for i, (event, block) in enumerate(zip(script["events"], blocks, strict=True)):
            require(i == event["ordinal"] == block["script_block_ordinal"]
                    and event["event_no"] == block["event_number"] and event["type"] == block["raw_type"]
                    and event["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"]
                    and event["section_sha256"] == block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    and script["sha256"] == block["source_file_sha"] and block["source_End_found"],
                    "Q21 window section")
        event = script["events"][ordinal]
        require(event["event_no"] == number and event["type"] == ("REQUEST" if n == 2 else "ACCEPT")
                and event["commands"]["GetItem"] == [{1: "2701", 2: "2699", 3: "2698"}[n]]
                and ("NpcWarp" in event["commands"]) == (n == 3), "Q21 selected section")
        sections.append([n, ordinal, site.floor, site.x, site.y, site.block_sha, create["source_block_sha256"],
                         event["section_sha256"]])
    move = report["son_relocation"]
    require(move["source_script"] == PATHS[3] and len(move["source_target_occurrences"]) == 9
            and move["different_target_count"] == 8 and move["actual_random_weighting"] is None,
            "unsupported relocation")
    return dict(report=REPORTS["21"], sections=sections, relocation_sha256=move["raw_NpcWarp_argument_sha256"])


def _expected_service(key):
    full, failure = key == "full", key in ("factory", "insert")
    calls = [["create"]] if key == "factory" else [["create"], ["insert"]]
    return dict(selected=[[1, 1], [1, 1]], headers=[[0, 12, 235], [0, 1, 430]], decline=True,
                replies=[4, 1], stop="return" if full else SERVICE, next_header=[0, 1, 231] if full else None,
                calls=[] if full else calls, requested=[] if full else [2698],
                inserted=[] if full or failure else [19 if key == "last" else 6], cleared=[])


def _initial():
    return dict(selected=[[1, 1], [1, 1], None, None, None, None],
                headers=[[12, 234], [32, 238], [32, 238], [32, 238], [1, 238]],
                replies=[4, 32, 32, 32, 1], decline=True, stop="return",
                changes=[[1, [["create"], ["insert"], ["take", 39]]]], requested=[2699],
                cleared=[], inserted=[5], post=_post(STATES[1]))


def _independent():
    return dict(selected=[[0, 1]] * 5, headers=[[12, 235], [32, 430], [32, 430], [1, 430]],
                replies=[4, 32, 32, 1], decline=True, stop="return", cleared=[6, 5],
                changes=[[4, [["remove"], ["remove"], ["create"], ["insert"], ["clear", 39],
                              ["finish", 39], ["field17", 21]]]], requested=[2701], inserted=[5],
                post=_post(STATES[3]))


def _check_controls(variants):
    require(set(variants) == {k for k, *_ in controls()}, "Q21 controls")
    messages = dict(without_4=3, active_4=3, retained_4=3, early_3=3, early_1=5, held=2, missing_2698=3, missing_2699=3,
                    without_39=5, completed_1=4, completed_2=2, completed_3=0)
    for key, n, start, options in controls():
        row, state = variants[key], start
        if key in messages:
            require(row["selected"] == [[messages[key], 2 if key == "missing_2699" else 1], None]
                    and not row["changes"] and row["headers"] == [[4, 231]], "Q21 message order")
        elif key in ("level_0", "low_final"):
            require(row["selected"] == [[-1, -1]] and not row["changes"]
                    and row["stop"] == ("_rand" if key == "low_final" else "return"), "Q21 lower bound")
        elif key in ("level_2", "occupied_14"):
            state = replace(STATES[1], ids=(*start.ids, 2699), level=start.level)
            require(row["inserted"] == [5 + len(start.ids)] and row["changes"] == _initial()["changes"],
                    "Q21 request")
        elif key == "occupied_15":
            require(not row["changes"] and not row["requested"] and row["headers"][-1] == [1, 231],
                    "Q21 full request")
        elif key == "repeat_2":
            require(not row["changes"] and row["headers"][0] == [12, 232] and row["replies"][0] == 8,
                    "Q21 declined cancellation")
        elif key == "refill":
            state = STATES[1]
            require(row["selected"] == [[0, 1]] * 3 and row["requested"] == [2699] and row["inserted"] == [5],
                    "Q21 replacement")
        elif key == "full_final":
            state = replace(STATES[3], ids=(2479,) * 13 + (2701,))
            require(row["cleared"] == [19, 18] and row["inserted"] == [18], "Q21 full independent grant")
        else:
            ops = ([["remove"], ["remove"]] if n == 1 else []) + [["create"]]
            if options["fault"] == "insert":
                ops.append(["insert"])
            if n == 1:
                state = replace(STATES[3], ids=())
                ops += [["clear", 39], ["finish", 39], ["field17", 21]]
            require(not row["inserted"] and row["requested"] == [2701 if n == 1 else 2699]
                    and row["cleared"] == ([6, 5] if n == 1 else [])
                    and row["changes"] == [[4 if n == 1 else 1, ops]], "Q21 lost grant")
        require(row["post"] == _post(state), "Q21 control state")


def _package(obs, source):
    require(set(obs) == {"route", "boundary", "independent", "controls", "service_controls"}
            and obs["route"] == [_initial()] and obs["independent"] == _independent()
            and obs["boundary"] == _expected_service("normal")
            and obs["service_controls"] == {k: _expected_service(k) for k in ("last", "full", "factory", "insert")},
            "Q21 separated observations")
    _check_controls(obs["controls"])
    specs = [[k, site, asdict(state), opts] for k, site, state, opts in controls()]
    return dict(schema="stoneage.quest.request-ruri.r1", carrier_sha256=CARRIER, sources=source,
                start=asdict(STATES[0]), independent_input=asdict(STATES[2]), balance=99,
                controls_sha256=digest(specs), observations=obs,
                limits=dict(earned_end4=False, service_executed=False, post_service_state=False,
                            random_selection=False, route_completed=False, reached_21015=False,
                            live_presence=False, native_inventory=False, native_flags=False,
                            field17_meaning=False, player_write=False, battle=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "Q21 receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
