"""Trace multiple-section request numbers by actual section and callback.

A returned completion flag and a balanced inventory are independent checks.
No synthetic request/accept combinations, movement or saves.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_section_coverage as sections
from tools import stoneage_quest_request_service_decisions as decisions
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_index import _key, request_index
from tools.stoneage_quest_request_relay import serialize

SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
NUMBERS = (2, 4, 6, 7, 10, 11, 17, 20, 21, 27, 28, 31, 46)
HOLDS = {4: "missing_reward", 28: "retained_inputs", 46: "unverified_exchange"}
OPEN = {6: "declined", 21: "random_stop", 27: "independent_material", 31: "declined_or_reissued"}


@cache
def _scope():
    groups = [g for g in request_index()["groups"] if g["status"] == "multiple"]
    require([g["event_number"] for g in groups] == list(NUMBERS), "different multiple numbers")
    multi = {(p, i): flags for p, i, flags in sections.lone.load_report()["sources"]["multi_setters"]}
    blocks = {_key(b): b for b in frozen_catalogue()["source_event_blocks"]}
    require(multi.keys() == {k for k, b in blocks.items()
                             if "EndSetFlg" in b["has_noninteger_operation_arguments"]},
            "unknown completion operands")
    scope = {}
    for group in groups:
        n = group["event_number"]
        asks, accepts = group["request_keys"], group["accept_keys"]
        rows = []
        for path, i in accepts:
            b = blocks[path, i]
            flags = multi.get((path, i), b["end_set_flags"])
            require(b["event_number"] == n and b["raw_type"] == "ACCEPT", "wrong section kind")
            rows.append(dict(key=[path, i], section=b[SECTION], flags=flags,
                             declared_removals=b["item_numeric_refs"].get("DelItem", [])))
        scope[str(n)] = dict(number=n, requests=asks, accepts=rows)
    elsewhere = [[p, i, n] for (p, i), b in blocks.items() for n in multi.get((p, i), b["end_set_flags"])
                 if n in NUMBERS and n != b["event_number"]]
    require(elsewhere == [["my/zhuansheng/zhuans4.arg", 0, 46]], "other writer changed")
    return serialize(dict(scope=scope, other_writers=elsewhere))


@cache
def _inputs():
    data = {}
    for label, mod in (("branches", sections.branches), ("split", sections.split),
                       ("quartet", sections.quartet), ("stations", sections.stations)):
        data[label] = mod.load_report()["observations"]
    doc = sections.sequence.load_report()
    sections.sequence.verify(doc)
    data["entrance"] = doc["observation"]["entrance"]["chains"]
    data["transfer"] = sections.routes.load_report()["observation"]["transfer"]["main"]
    relevant = {sections.branches.PATHS[61], sections.split.PATHS[4], *sections.stations.PATHS[25:]}
    data["independent"] = [r for r in decisions.report()["entries"] if r["script"] in relevant]
    return serialize(data)


def _confirmations(data):
    # These independently seeded confirmations are not continuations of
    # the earlier declines, even when the visible actor fields coincide.
    rows = data["independent"]
    blocks = {_key(b): b for b in frozen_catalogue()["source_event_blocks"]}
    expected = [(6, sections.branches.PATHS[61], i, [[[5, 2414], [6, 2414]][:2-i], [6], [], 1, 20])
                for i in (0, 1)]
    expected.append((22, sections.split.PATHS[4], 1, data["split"]["initial"][-2]["post"]))
    expected.extend((31, p, 0, [[[5, 2517]], [31], [28], 1, 20]) for p in sections.stations.PATHS[25:])
    require(len(rows) == len(expected) == 8, "missing independent stop")
    controls = defaultdict(list)
    for caller, path, i, before in expected:
        row, = (r for r in rows if (r["script"], r["ordinal"]) == (path, i))
        decisions.check_observation(row)
        b = blocks[path, i]
        require(b["raw_type"] == "ACCEPT" and b["event_number"] == caller and b[SECTION] == row["section"]
                and _same(row["before"], before) and _same(row["group"], 1)
                and row["debit"] == "not_entered" and "post" not in row
                and row["stop"] == (decisions.RANDOM if caller == 22 else decisions.PET),
                "changed independent caller or service result")
        controls[caller].append(dict(caller=caller, key=[path, i], section=row["section"],
                                     group=1, before=before, stop=row["stop"], blob=decisions.BLOB))
    return controls


def _windows(data):
    # The field, selected request and actual handoff are one observation.
    for field, order in sections.branches.ORDERS.items():
        rows = data["branches"]["2"]["routes"][str(field)]
        paths = [sections.branches.PATHS[i] for i in order]
        yield 2, sections.branches.BLOB, f"field-{field}", paths, rows, 0, 1
    yield (4, sections.sequence.BLOB, "full_relay", sections.sequence.entrance.FIXED,
           data["entrance"]["full_relay"][:3], 0, 2)
    paths = [r["path"] for r in sections.routes.replay_steps("transfer")[:3]]
    yield 7, sections.routes.BLOB, "transfer", paths, data["transfer"][:3], 0, 2
    for first in (10, 11):
        order = sections.quartet.sequence(first)
        paths = [sections.quartet.PATHS[n] for n in order]
        rows = data["quartet"]["routes"][str(first)]
        for number in (10, 11):
            yield (number, sections.quartet.BLOB, f"route-{first}", paths, rows, order.index(number),
                   5 if number == 10 else 4)
    for site in sections.branches.REWARDS:
        rows = data["branches"]["17"]["routes"][str(site)]
        paths = [sections.branches.PATHS[i] for i in (174, site)]
        yield 17, sections.branches.BLOB, f"supplied-{site}", paths, rows[:2], 0, 1
    paths = [sections.stations.PATHS[i] for i in sections.stations.ORDER]
    yield 28, sections.stations.BLOB, "stations", paths, data["stations"]["chain"], 0, 6
    for name, _, order, *_ in sections.split.cases():
        if name == "initial" or name in ("from39", "from40", "from42"):
            paths = [sections.split.PATHS[i] for i in order]
            rows = data["split"][name][:len(order)]
            n, start, end = (20, 1, 3) if name == "initial" else (46, 0, 2)
            yield n, sections.split.BLOB, name, paths, rows, start, end


def _ops(row):
    return [op for _, ops in row["changes"] for op in ops]


def _window(owner, blob, tag, paths, rows, first, last):
    n = owner["number"]
    require(len(rows) == len(paths) and 0 <= first < last < len(rows), "bad trace extent")
    ask, hand = rows[first], rows[last]
    request = [paths[first], ask["selected"][0][0]]
    accept = [paths[last], hand["selected"][0][0]]
    end, = (r for r in owner["accepts"] if _same(r["key"], accept))
    require(request in owner["requests"] and n in end["flags"]
            and ["take", n] in _ops(ask), "wrong request or completion section")
    if first:
        require(n not in rows[first-1]["post"][1] + rows[first-1]["post"][2], "preexisting activity")
    for step in rows[first:last]:
        require(step["stop"] == "return" and n in step["post"][1] and n not in step["post"][2],
                "activity interrupted")
    flags = [op[1] for op in _ops(hand) if op[0] == "finish"]
    require(hand["stop"] == "return" and ["clear", n] in _ops(hand) and _same(flags, end["flags"])
            and n not in hand["post"][1] and all(v in hand["post"][2] for v in flags),
            "cancellation or incomplete flag change")
    # Compare physical positions, including a debit followed by immediate reuse.
    before = dict(rows[last-1]["post"][0])
    after = dict(hand["post"][0])
    removed = [before.pop(s) for s in hand["cleared"]]
    inserted = [after.pop(s) for s in hand["inserted"]]
    require(before == after and _ops(hand).count(["remove"]) == len(removed),
            "unexpected inventory change")
    if n == 4:
        require(removed == inserted == [] and hand["requested"] == [2418]
                and list(before.values()) == [2417]*15, "unobserved full-bag reward")
    elif n == 28:
        require(not removed and list(before.values()) == end["declared_removals"] == list(sections.stations.REQUIRED)
                and inserted == [2517], "retained station items")
    else:
        require(sorted(removed) == sorted(end["declared_removals"]) and inserted == hand["requested"],
                "partial handoff")
    if n == 46:
        require(not ask["post"][0] and not rows[1]["cleared"] and rows[1]["post"][0] == [[5, 2769]]
                and rows[1]["selected"][0] == [1, 2], "unverified intermediate acquisition")
    return dict(name=tag, blob=blob, request=request, accept=accept, interval=[first, last],
                completed_flags=flags, cleared=hand["cleared"], inserted=hand["inserted"],
                removed_ids=removed, inserted_ids=inserted)


def _open_requests(data):
    six = data["branches"]["6"]
    pair = six["offers"]["2"]
    require(six["route"][-1]["post"] == six["held"]["post"] == pair["post"]
            == [[[5, 2414], [6, 2414]], [6], [], 1, 20]
            and pair["section"] == [0, 1] and pair["declined_header"] is None,
            "unverified six confirmation")
    other = data["split"]
    initial, later = other["initial"], other["later"]
    starts = {k: v for k, v, *_ in sections.split.cases()}
    require(initial[-2]["post"] == [[], [21], [20], 1, 20]
            and initial[-1]["stop"] == "_NPC_RandItemGet" and "post" not in initial[-1]
            and starts["later"].end == (20, 22) and later[-1]["post"][2] == [20, 21, 22],
            "separate 21 trials merged")
    require(other["request27"][-1]["post"][0] == [[5, 2536]]
            and other["exchange_both"][-1]["post"][0] == [[5, 2534], [6, 2535]]
            and starts["finish_active"].ids == starts["finish27"].ids == (2533,)
            and all(other[k][0]["post"][2] == [27] for k in ("finish_active", "finish27")),
            "unverified 2533 source")
    stations = data["stations"]
    last, alternate = stations["chain"][-1], stations["controls"]["replace"]
    require(last["selected"][0] == [2, 1] and alternate["selected"][0] == [1, 1]
            and last["post"][0][-1] == [10, 2517] and alternate["post"][0] == [[5, 2517]]
            and len(stations["offers"]) == 5 and all(row["post"] == last["post"]
            and row["replies"] == [8] and not row["changes"] for row in stations["offers"]),
            "unobserved station outcome")
    controls = _confirmations(data)
    return {6: dict(declined=pair["section"], active=pair["post"], independent=controls[6]),
            21: dict(stop=initial[-1]["stop"], script=sections.split.PATHS[4],
                     independent=controls[22], separate_extra_end=[22]),
            27: dict(separate_material=2533),
            31: dict(declined=5, carried_slot=10, independent_slot=5, independent=controls[31])}


def _join(data):
    scope = json.loads(_scope())
    entries = scope["scope"]
    stops = _open_requests(data)
    seen = set()
    for n, blob, tag, paths, rows, first, last in _windows(data):
        owner = entries[str(n)]
        require((n, tag) not in seen and n not in OPEN, "unbound witness")
        seen.add((n, tag))
        window = _window(owner, blob, tag, paths, rows, first, last)
        owner.setdefault("windows", []).append(window)
    counts = Counter()
    classes = defaultdict(list)
    for n in NUMBERS:
        owner = entries[str(n)]
        witnesses = owner.setdefault("windows", [])
        if n in OPEN:
            owner["boundary"] = stops[n]
        else:
            require({tuple(w["request"]) for w in witnesses} == set(map(tuple, owner["requests"])),
                    "missing request witness")
        terminal = [a for a in owner["accepts"] if n in a["flags"]]
        keys = {tuple(w["accept"]) for w in witnesses}
        require(keys <= {tuple(r["key"]) for r in terminal}, "intermediate treated as terminal")
        counts.update(request_sections=len(owner["requests"]), accept_sections=len(owner["accepts"]),
                      declared_terminals=len(terminal), witnessed_terminals=len(keys),
                      request_sections_with_end=len({tuple(w["request"]) for w in witnesses}),
                      windows=len(witnesses))
        owner["status"] = OPEN.get(n, HOLDS.get(n, "returned"))
        classes[owner["status"]].append(n)
    require(counts == dict(request_sections=19, accept_sections=106, declared_terminals=24,
                           witnessed_terminals=12, request_sections_with_end=14, windows=18),
            "wrong endpoint denominator")
    require(serialize(data) == _inputs(), "changed event evidence")
    return dict(schema="stoneage.quest.request-multiple-status.r1", catalogue=sections.CATALOGUE_BLOB,
                denominator=len(entries), counts=dict(counts), classes=dict(classes),
                other_writers=scope["other_writers"], entries=[entries[str(n)] for n in NUMBERS],
                limits=dict(materials_earned=False, independent_inputs_joined=False, service_return=False,
                            actual_travel=False, gameplay_enabled=False, player_write=False))


def report():
    return _join(json.loads(_inputs()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    if not parser.parse_args().details:
        del data["entries"]
    print(serialize(data))
