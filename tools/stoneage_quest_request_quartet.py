"""Offline Q31 sequence observations. The completed 4 and level are supplied.

Use the original numeric windows to check both request orders and both first
delivery attempts. Each attempt carries all slots and work values forward.
No player, movement, live presence, or runtime grant is involved.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import (
    CARRIER, NPC, REPORTS, bindings, git_blob, indexed, read, require,
)
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _report
from tools.stoneage_quest_request_jaruga import JarugaProbe
from tools.stoneage_quest_request_probe import (
    Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize


NAME = "STONEAGE-QUEST-REQUEST-QUARTET-20261226.json"
BLOB = "5c9511ce1e9d27ca9836ec6cd88c8d06c08ad514"
CREATE = "sainasu/event/event09-12.create"
PATHS = {i: f"sainasu/event/event{i:02}" for i in range(9, 13)}
CASES = (10, 11)
SECTIONS = (1, 3, 2, 0, 1, 0, 0)
ENTRY = Start(end=(4,), level=30)


class QuartetProbe(JarugaProbe):
    allowed_flags = frozenset((4, 9, 10, 11, 12, 41, 42))


def sequence(a):
    require(type(a) is int and a in CASES, "unknown request order")
    return (9, a, 21 - a, 12, 11, 10, 9)


def states(a):
    _, first, *_ = sequence(a)
    both = replace(ENTRY, now=(9, 10, 11))
    return (ENTRY, replace(ENTRY, now=(9,)), replace(ENTRY, now=(9, first)), both,
            replace(both, ids=(2419, 2420)), Start((2419, 1052), (9, 10), (4, 11), 30, 21),
            Start((2421, 1052), (9,), (4, 10, 11, 12), 30, 21),
            Start((2421, 1052, 1357), (), (4, 9, 10, 11, 12), 30, 21))


def controls():
    saved = states(10)
    yield "without_4", 9, Start(level=30), None, None
    yield "low", 9, replace(ENTRY, level=29), None, None
    yield "high", 9, replace(ENTRY, level=31), None, None
    yield "retained_4", 9, Start((2417,) * 15, (4,)), None, None
    for n in CASES:
        yield f"before_9_{n}", n, ENTRY, None, None
        yield f"only_{n}", 12, states(n)[2], None, None
    yield "missing_2419", 12, replace(saved[4], ids=(2420,)), None, None
    yield "missing_2420", 12, replace(saved[4], ids=(2419,)), None, None
    for n in PATHS:
        yield f"repeat_{n}", n, saved[-1], None, None
    for i in range(3, 7):
        for fault in ("factory", "insert"):
            for target in ((1, 2) if i == 3 else (1,)):
                n = sequence(10)[i]
                yield f"{n}_{fault}_{target}", n, saved[i], fault, target


def _carry(probe, scripts, a, *, pad=0, first_10=None):
    bag, work = probe.start(replace(ENTRY, ids=(2479,) * pad))
    rows = []
    for index, n in enumerate(sequence(a)):
        if index == 4 and first_10 is not None:
            # Event 10 is still active. The offered response concerns cancellation.
            trace, bag, work = talk(probe, scripts[PATHS[10]], bag, work, option=first_10)
            rows.append(compact(trace))
            if first_10 == 4:
                break
        trace, bag, work = talk(probe, scripts[PATHS[n]], bag, work, decline=True)
        rows.append(compact(trace))
        if index == 3 and len(rows[-1]["inserted"]) != 2:
            break
    return rows


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = QuartetProbe(raw, symbols(raw))
    result = {}
    for name, option in (("routes", None), ("declined_10", 8), ("cancelled_10", 4)):
        result[name] = {str(a): _carry(probe, scripts, a, first_10=option) for a in CASES}
    result["loaded"] = {str(n): _carry(probe, scripts, 10, pad=n) for n in range(12, 16)}
    variants = {}
    for key, n, start, fault, target in controls():
        probe.fail_at = target
        trace, _, _ = talk(probe, scripts[PATHS[n]], *probe.start(start), fault=fault)
        variants[key] = compact(trace)
    result["controls"] = variants
    return result


def _scope(root=None):
    report, cat, npc = _report("31"), frozen_catalogue(), read(NPC)
    ref, = [r for r in report["original_files"] if r["path"] == CREATE]
    owners, rows = bindings(cat, npc)[0], indexed(npc["create_rows"])
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, (ref["bytes"], ref["sha256"]))
        entries = list(iter_blocks(root / "data/npc" / CREATE))
    sites, sections = [], []
    for n, path in PATHS.items():
        placement, = owners[path]
        create, = [r for r in report["source_create_records"] if r["script_path"] == path]
        src, = [s for s in report["source_scripts"] if s["path"] == path]
        require(placement.key == (CREATE, n - 9) == (create["create_path"], create["ordinal"])
                and placement.file_sha == ref["sha256"] and placement.block_sha == create["source_block_sha256"]
                and (placement.floor, placement.graphic) == (create["floor"], create["graphic_alias"])
                and [placement.x, placement.y] * 2 == create["borncorner_original_four_numbers"],
                "Q31 section owner")
        if root is not None:
            lo, hi = rows[placement.key][2:4]
            fields = dict(entries[n - 9])
            require(sha256(raw[lo:hi]).hexdigest() == placement.block_sha and len(fields) == len(entries[n - 9])
                    and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                    and int(fields[b"createnum"]) == 1 and int(fields[b"time"]) == 0, "Q31 CREATE")
        sites.append([n, placement.floor, placement.x, placement.y, placement.block_sha, src["sha256"]])
        blocks = [b for b in cat["source_event_blocks"] if b["script_path"] == path]
        for i, (event, block) in enumerate(zip(src["events"], blocks, strict=True)):
            require(i == event["ordinal"] == block["script_block_ordinal"]
                    and src["sha256"] == block["source_file_sha"] and event["type"] == block["raw_type"]
                    and event["event_no"] == block["event_number"] and event["exact_EventEnd_found"]
                    and block["source_End_found"] and event["section_sha256"] ==
                    block["source_section_decoded_cp950_normalized_UTF8_sha256"]
                    and event["condition_sha256"] == block["condition_expression_decoded_cp950_UTF8_sha256"],
                    "Q31 section order")
            sections.append([n, i, event["event_no"], event["section_sha256"]])
        if n in CASES:
            require(src["events"][0]["commands"]["EndSetFlg"] == [f"{n},12"]
                    and src["events"][1]["commands"]["EndSetFlg"] == [str(n)], "Q31 flag forms")
        if n == 12:
            require(src["events"][0]["commands"] == dict(GetItem=["2419,2420"]), "token issue")
    return dict(report=REPORTS["31"], sites=sites, sections_sha256=digest(sections))


def _expected_route(a, occupied=0):
    saved = states(a)
    pad = (2479,) * occupied
    projected = []
    for i, (n, section) in enumerate(zip(sequence(a), SECTIONS, strict=True)):
        if occupied + len(saved[i + 1].ids) > 15:
            break
        accept = i >= 3
        headers = [[12, 235], [1, 430]] if accept else [[12, 234], [1, 231]]
        selection = [section, 1]
        cleared = {4: [6], 5: [5]}.get(i, [])
        requested = {3: [2419, 2420], 4: [1052], 5: [2421], 6: [1357]}.get(i, [])
        inserted = {3: [5, 6], 4: [6], 5: [5], 6: [7]}.get(i, [])
        ops = [["remove"]] * len(cleared) + [["create"], ["insert"]] * len(requested)
        if not accept:
            ops.append(["take", n])
        elif n != 12:
            ops += [["clear", n], ["finish", n]]
            if n == 11:
                ops.append(["field17", 21])
            if n == 10:
                ops.append(["finish", 12])
        after = replace(saved[i+1], ids=pad + saved[i+1].ids)
        projected.append(dict(selected=[selection, selection, selection if accept else None],
                              headers=headers, replies=[4, 1], decline=True, stop="return",
                              changes=[[2 if accept else 1, ops]], requested=requested,
                              cleared=[k + occupied for k in cleared], inserted=[k + occupied for k in inserted],
                              post=_post(after)))
    return projected


def _early_10(a, cancel):
    before = states(a)[4]
    post = replace(before, now=(9, 11), field17=19) if cancel else before
    return dict(selected=[[2, 1], [2, 1], None], headers=[[12, 232], [1, 231]],
                replies=[4 if cancel else 8, 1], decline=False, stop="return", post=_post(post),
                changes=[[1, [["clear", 10], ["field17", 19]]]] if cancel else [],
                requested=[], cleared=[], inserted=[])


def _capacity(pad):
    rows = _expected_route(10, pad)
    if pad == 12:
        return rows
    index = 6 if pad == 13 else 3
    blocked = dict(selected=[[0, 1], [0, 1], [0, 1], None], headers=[[12, 235], [1, 430], [1, 231]],
                   replies=[4, 1, 1], decline=True, stop="return", post=rows[index - 1]["post"],
                   changes=[], cleared=[], requested=[], inserted=[])
    return [*rows[:index], blocked]


def _controls(rows):
    require(set(rows) == {k for k, *_ in controls()}, "quartet controls")
    successful = _expected_route(10)
    for key, n, before, fault, target in controls():
        row = rows[key]
        if fault:
            index = {12: 3, 11: 4, 10: 5, 9: 6}[n]
            correct = successful[index]
            post = _post(states(10)[index + 1])
            if n == 12:
                post[0] = post[0][:target - 1]
            else:
                post[0] = [pair for pair in post[0] if pair[0] not in correct["inserted"]]
            require(row["cleared"] == correct["cleared"] and row["requested"] == correct["requested"][:target]
                    and row["inserted"] == correct["inserted"][:target - 1] and row["post"] == post,
                    "incomplete grant")
        elif key == "high":
            require(row["changes"] == successful[0]["changes"] and row["post"] == _post(replace(before, now=(9,))),
                    "upper level")
        else:
            repeated = key.startswith("repeat_")
            expected = [2 if n == 9 else 4, 1] if repeated else [-1, -1]
            require(row["selected"][0] == expected and row["stop"] == ("return" if repeated else "_rand")
                    and not row["changes"] and row["post"] == _post(before), "quartet input control")


def _package(obs, scope):
    tags = {str(n) for n in CASES}
    require(set(obs) == {"routes", "declined_10", "cancelled_10", "loaded", "controls"}
            and all(set(obs[k]) == tags for k in ("routes", "declined_10", "cancelled_10"))
            and set(obs["loaded"]) == {"12", "13", "14", "15"}, "quartet coverage")
    for a in CASES:
        rows = _expected_route(a)
        require(obs["routes"][str(a)] == rows
                and obs["declined_10"][str(a)] == [*rows[:4], _early_10(a, False), *rows[4:]]
                and obs["cancelled_10"][str(a)] == [*rows[:4], _early_10(a, True)], "delivery order")
    require(all(rows == _capacity(int(n)) for n, rows in obs["loaded"].items()), "quartet capacity")
    _controls(obs["controls"])
    specs = [[k, n, asdict(s), fault, target] for k, n, s, fault, target in controls()]
    return dict(schema="stoneage.quest.request-quartet.r1", carrier_sha256=CARRIER, sources=scope,
                start=asdict(ENTRY), balance=99, controls_sha256=digest(specs), observations=obs,
                limits=dict(earned_end4=False, earned_level=False, movement=False, live_presence=False,
                            native_inventory=False, native_flags=False, native_rollback=False,
                            field17_meaning=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "quartet receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
