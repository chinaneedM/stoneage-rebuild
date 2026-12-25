"""Poru numeric windows, separated at missing inputs and unsupported services.

63 starts empty. 64 and 65 share a separate END63 fixture. Preloaded items
are independent trials. The pet offers are declined, and no NPC movement,
spawn time, presence or return from an unsupported call is inferred.
"""
import argparse
from dataclasses import asdict, replace
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import GENERATION, _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _conditions, _key, _terms
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_ruri import SERVICE
from tools.stoneage_quest_request_sites import site_report

NAME = "STONEAGE-QUEST-REQUEST-PORU-20261226.json"
BLOB = "d26217c85aa16311b03e3521d6bd513a0e5cb713"
ASK = {63: "poru/boy02", 64: "poru/mary", 65: "poru/titan"}
GIVE = {63: "poru/boy04", 64: "poru/mary01", 65: ASK[65]}
AUX = "poru/mary02"
SECTIONS = {63: (3, 1), 64: (5, 0), 65: (7, 3)}
MATERIALS = {64: (18556, 18557, 18558, 18559), 65: (18551, 18552)}
INITIAL = {63: Start(), 64: Start(end=(63,)), 65: Start(now=(64,), end=(63,))}
ACTIVE = {n: replace(s, now=(*s.now, n)) for n, s in INITIAL.items()}
LOADED = {n: replace(ACTIVE[n], ids=ids) for n, ids in MATERIALS.items()}
DONE = Start((18553,), (64,), (63, 65))


class PoruProbe(RequestProbe):
    allowed_flags = frozenset(ASK)


def _scope(root=None):
    cat, npc, sites = frozen_catalogue(), read(NPC), site_report()
    blocks = {_key(b): b for b in cat["source_event_blocks"]}
    terms = _conditions(blocks, {s["path"]: s["original_sha256"] for s in cat["source_scripts"]})
    pairs = [p for p in sites["pairs"] if p["number"] in ASK]
    owners = {s["path"]: tuple(s["key"]) for s in sites["sites"] if s["qualification"] == "center_missing_time"}
    require(set(owners) == set(ASK.values()) | set(GIVE.values()) and len(pairs) == 3, "Poru source count")
    for p in pairs:
        n = p["number"]
        require(p["qualification"] == "center_missing_time", "unresolved site required")
        for role, path, ordinal in zip(("request", "accept"), (ASK[n], GIVE[n]), SECTIONS[n], strict=True):
            r = p[role]
            require(r["path"] == path and r["keys"] == [list(owners[path])] and r["ordinal"] == ordinal
                    and r["closed"] == (role != "request" or n != 65), "Poru pair or terminator")
    owners[AUX] = ("poru/poru02.create", 6)
    records = indexed(npc["create_rows"])
    pins = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    generation = {tuple(r["key"]): r for r in _load(GENERATION)["result"]["source_rows"]}
    centers, predicates = [], []
    for path, key in sorted(owners.items()):
        row, g = records[key], generation[key]
        require(row[4] == g["block_sha256"] and row[7] is None and row[8][2:] == [1, 1]
                and row[9] == g["population_cap"] == 1 and g["time_status"] == "MISSING"
                and g["time_value"] is g["retained_time_projection"] is None
                and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", pins[path][1]]], "center or time")
        if root is not None:
            name = "data/npc/" + key[0]
            raw = checked(root, name, pins[key[0]])
            fields = dict(list(iter_blocks(root / name))[key[1]])
            require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4] and b"time" not in fields
                    and b"borncenter" in fields and b"borncorner" not in fields
                    and fields[b"enemy"] == b"changeevent|file:" + path.encode(), "Poru source extent")
        centers.append([key[1], row[4], pins[path][1], None])
        for k in sorted(k for k in blocks if k[0] == path):
            report, expr = terms[k]
            b = blocks[k]
            require(report == ("24" if path in (ASK[63], GIVE[63]) else "23")
                    and b["source_file_sha"] == pins[path][1]
                    and sha256(expr.encode()).hexdigest() == b["condition_expression_decoded_cp950_UTF8_sha256"],
                    "Poru predicate")
            predicates.append([pins[path][1], k[1], _terms(expr)])
    for n in (63, 64):
        require(blocks[GIVE[n], SECTIONS[n][1]]["source_operations"]["GetPet"] == 1, "pet boundary")
    for n, ids in MATERIALS.items():
        refs = blocks[GIVE[n], SECTIONS[n][1]]["item_numeric_refs"]
        require(refs["DelItem"] == refs["predicate_ITEM"] == list(ids), "delivery inputs")
    for ordinal, code in ((3, 18551), (2, 18552)):
        b = blocks[AUX, ordinal]
        require(b["source_operations"]["NpcWarp"] == 1 and b["item_numeric_refs"]["GetItem"] == [code],
                "auxiliary service boundary")
    return dict(pairs_sha256=digest(pairs), centers=centers, predicates_sha256=digest(predicates),
                request_closed=[p["request"]["closed"] for p in pairs])


def controls(n):
    before, active = INITIAL[n], ACTIVE[n]
    ask, give = ASK[n], GIVE[n]
    yield "full_request", ask, replace(before, ids=(2479,) * 15), SECTIONS[n][0], "request"
    if n == 63:
        yield "zero", ask, Start(level=0), -1, ""
        yield "early", give, before, -1, ""
        yield "end63", ask, INITIAL[64], 1, ""
        yield "end64", ask, Start(end=(63, 64)), 0, ""
        yield "refill", give, INITIAL[64], 0, "opening"
        yield "last_slot", give, Start((2479,) * 14, end=(63,)), 0, ""
        yield "held", give, Start((18544,), end=(63,)), -1, ""
    elif n == 64:
        yield "zero", ask, replace(before, level=0), 5, "request"
        yield "without_63", ask, Start(), 6, ""
        yield "now63", ask, ACTIVE[63], 6, ""
        yield "end64", ask, Start(end=(63, 64)), 0, ""
        yield "without_64", give, replace(LOADED[64], now=()), 4, ""
        for item in MATERIALS[64]:
            ids = tuple(i for i in MATERIALS[64] if i != item)
            yield f"missing_{item}", give, replace(active, ids=ids), 2 if item == 18558 else 3, ""
        yield "held", ask, replace(active, ids=(18544,)), 3, ""
    else:
        yield "only_now64", ask, Start(now=(64,), level=0), 7, "request"
        yield "without_64", ask, INITIAL[64], -1, ""
        yield "end64", ask, Start(MATERIALS[65], (65,), (63, 64)), 0, ""
        yield "first", ask, replace(active, ids=(18551,)), 4, "opening"
        yield "second", ask, replace(active, ids=(18552,)), 5, "opening"
        yield "both_at_aux", AUX, LOADED[65], 1, ""
        yield "only_now65", give, Start(MATERIALS[65], (65,)), 3, ""
        yield "full_delivery", give, replace(LOADED[65], ids=(2479,) * 13 + MATERIALS[65]), 3, ""
        yield "refill", give, replace(DONE, ids=()), 1, "opening"
        for fault in ("factory", "insert"):
            yield fault, give, LOADED[65], 3, fault


def _opening(probe, script, bag, work):
    # Only these measured message openings may mutate before an acknowledgment.
    first, bag, work = probe.step(script, bag, work, None, None, None)
    require(first["header"] == [0, 4, 231] and first["stop"] == "return"
            and not first["writes"] and not first["prices"] and probe.gold == 99
            and probe.ops in ([["take", 64]], [["take", 65]], [["create"], ["insert"]],
                              [["create"], ["insert"]] * 2), "message opening")
    first.update(ops=probe.ops, state=probe.state(bag))
    ack, bag, work = probe.stage(script, bag, work, first["header"], 4)
    require(ack["header"] is None, "message acknowledgment")
    return compact(dict(phases=[first, ack], cancel=None)), bag, work


def _offer(probe, script, bag, work):
    first, bag, work = probe.stage(script, bag, work)
    require(first["header"] == [0, 12, 235], "pet offer")
    decline, _, _ = probe.stage(script, bag, work, first["header"], 8)
    require(decline["header"] is None and decline["state"] == first["state"], "pet refusal")
    return dict(section=_selected(first), header=first["header"], declined_header=None, post=decline["state"])


def _service(probe, script, bag, work):
    opening, bag, work = probe.stage(script, bag, work)
    require(opening["header"] == [0, 12, 235], "auxiliary opening")
    decline, rejected, _ = probe.stage(script, bag, work, opening["header"], 8)
    require(not decline["header"] and rejected == bag, "auxiliary decline")
    decision, bag, work = probe.stage(script, bag, work, opening["header"], 4)
    require(decision["header"] == [0, 1, 430], "auxiliary decision")
    try:
        probe.stage(script, bag, work, decision["header"], 1)
    except ValueError as error:
        if not str(error).startswith("unsupported call " + SERVICE + " at "):
            raise
    else:
        raise ValueError("auxiliary service no longer stops")
    require(probe.gold == 99 and not probe.writes and not probe.prices, "service wallet")
    return dict(selected=[_selected(opening), _selected(decision)], headers=[opening["header"], decision["header"]],
                decline=True, replies=[4, 1], stop=SERVICE, calls=probe.ops, requested=probe.requested,
                inserted=probe.added, cleared=probe.removed)


def _observe(root):
    raw, scripts = sources(root, {*ASK.values(), *GIVE.values(), AUX})
    probe = PoruProbe(raw, symbols(raw))

    def run(path, inputs, mode=""):
        if mode == "opening":
            return _opening(probe, scripts[path], *inputs)
        fault = mode if mode in ("factory", "insert") else None
        row, bag, work = talk(probe, scripts[path], *inputs, decline=mode in ("request", "delivery"), fault=fault)
        return compact(row), bag, work

    result = {}
    # No hand-in return connects 63 to 64. Only 64 -> 65 carries the flags.
    for n in ASK:
        if n != 65:
            bag, work = probe.start(INITIAL[n])
        row = result[str(n)] = {}
        row["request"], bag, work = run(ASK[n], (bag, work), "request")
        row["active"], bag, work = run(ASK[n], (bag, work), "opening" if n == 65 else "")
        if n == 63:
            row["offer"] = _offer(probe, scripts[GIVE[n]], bag, work)
        elif n == 64:
            row["missing"], bag, work = run(GIVE[n], (bag, work))
        else:
            row["service_stops"] = {"first": _service(probe, scripts[AUX], bag, work)}
            extra = replace(ACTIVE[65], ids=(18551,))
            row["service_stops"]["second"] = _service(probe, scripts[AUX], *probe.start(extra))
    for n in MATERIALS:
        row = result[str(n)]
        seeded = replace(INITIAL[n], ids=MATERIALS[n])
        row["preloaded"], bag, work = run(ASK[n], probe.start(seeded), "request")
        if n == 64:
            row["ready"], bag, work = run(ASK[n], (bag, work), "opening")
            row["offer"] = _offer(probe, scripts[GIVE[n]], bag, work)
        else:
            row["independent"], bag, work = run(GIVE[n], (bag, work), "delivery")
            row["repeat"], _, _ = run(GIVE[n], (bag, work))
    for n in ASK:
        result[str(n)]["controls"] = {key: run(path, probe.start(state), mode)[0]
                                       for key, path, state, _, mode in controls(n)}
    return result


def _request(n, row, before):
    section = [SECTIONS[n][0], 1]
    headers = [[12, 234]] + ([[32, 238], [32, 238], [1, 238]] if n == 64 else [[1, 231]])
    require(row == dict(selected=[section, section] + [None] * (len(headers) - 1), headers=headers,
                        replies=[4] + [h[0] for h in headers[1:]], decline=True, stop="return",
                        changes=[[1, [["take", n]]]], cleared=[], requested=[], inserted=[],
                        post=_post(replace(before, now=(*before.now, n)))), "Poru activation")


def _delivery(row, state, fault=None):
    start = 5 + len(state.ids) - 2
    require(state.ids[-2:] == MATERIALS[65] and 65 in state.now, "65 delivery input")
    issued = () if fault else (18553,)
    expected = replace(state, ids=state.ids[:-2] + issued, now=state.now[:-1], end=(*state.end, 65))
    ops = [["remove"], ["remove"], ["create"]]
    if fault != "factory":
        ops.append(["insert"])
    ops += [["clear", 65], ["finish", 65]]
    require(row["selected"] == [[3, 1]] * 3 and row["stop"] == "return"
            and row["changes"] == [[2, ops]] and row["cleared"] == [start, start + 1]
            and row["requested"] == [18553] and row["inserted"] == ([] if fault else [start])
            and row["post"] == _post(expected), "65 debit or reward")


def _check_controls(n, variants):
    require(set(variants) == {k for k, *_ in controls(n)}, "Poru control coverage")
    for key, path, state, ordinal, mode in controls(n):
        row = variants[key]
        require(row["selected"][0] == ([-1, -1] if ordinal == -1 else [ordinal, 1])
                and row["stop"] == ("_rand" if ordinal == -1 else "return"), "Poru priority")
        if mode == "request":
            _request(n, row, state)
        elif n == 65 and path == GIVE[65] and ordinal == 3:
            _delivery(row, state, mode or None)
        elif key == "refill":
            grants = (18544, 18544) if n == 63 else (18553,)
            require(row["changes"] == [[0, [["create"], ["insert"]] * len(grants)]]
                    and row["requested"] == list(grants) and row["post"] == _post(replace(state, ids=grants)),
                    "message grant")
        else:
            changes = [[0, [["take", 65]]]] if mode == "opening" else []
            require(row["changes"] == changes and not row["requested"] and row["post"] == _post(state),
                    "unexpected control mutation")


def _package(data, scope):
    require(set(data) == set(map(str, ASK)), "Poru event coverage")
    specs = []
    for n, before in INITIAL.items():
        row = data[str(n)]
        _request(n, row["request"], before)
        active = row["active"]
        require(active["selected"][0] == [{63: 2, 64: 4, 65: 6}[n], 1]
                and active["changes"] == ([[0, [["take", 65]]]] if n == 65 else [])
                and active["post"] == _post(ACTIVE[n]), "Poru active-state priority")
        if n in MATERIALS:
            _request(n, row["preloaded"], replace(before, ids=MATERIALS[n]))
        if n in (63, 64):
            state = ACTIVE[63] if n == 63 else LOADED[64]
            require(row["offer"] == dict(section=[SECTIONS[n][1], 1], header=[0, 12, 235],
                                         declined_header=None, post=_post(state)), "pet refusal")
        _check_controls(n, row["controls"])
        specs.extend([n, key, path, asdict(s), i, mode] for key, path, s, i, mode in controls(n))
    mary, titan = data["64"], data["65"]
    require(mary["missing"]["selected"][0] == [3, 1] and not mary["missing"]["changes"]
            and mary["missing"]["post"] == _post(INITIAL[65])
            and mary["ready"]["selected"][0] == [1, 1] and mary["ready"]["changes"] == [[0, [["take", 64]]]]
            and mary["ready"]["post"] == _post(LOADED[64]), "64 handoff or four-item priority")
    require(set(titan["service_stops"]) == {"first", "second"}, "65 service coverage")
    for i, key in enumerate(("first", "second")):
        require(titan["service_stops"][key] == dict(
            selected=[[3-i, 1]] * 2, headers=[[0, 12, 235], [0, 1, 430]], decline=True, replies=[4, 1],
            stop=SERVICE, calls=[["create"], ["insert"]], requested=[18551+i], inserted=[5+i], cleared=[]),
            "65 service call or inferred return")
    _delivery(titan["independent"], LOADED[65])
    require(titan["independent"]["decline"] and titan["repeat"]["selected"][0] == [2, 1]
            and not titan["repeat"]["changes"] and titan["repeat"]["post"] == _post(DONE), "65 replay")
    return dict(schema="stoneage.quest.request-poru.r1", carrier_sha256=CARRIER, sources=scope, balance=99,
                controls_sha256=digest(specs), observations=data,
                inputs={str(n): _post(s) for n, s in INITIAL.items()},
                service_inputs=dict(first=_post(ACTIVE[65]), second=_post(replace(ACTIVE[65], ids=(18551,)))),
                materials={str(n): list(ids) for n, ids in MATERIALS.items()},
                limits=dict(fixed_sites=False, inferred_time=False, live_presence=False, movement=False,
                            service_executed=False, service_return=False, pet_transfer=False, battle=False,
                            earned_end63=False, earned_end64=False, material_acquisition=False,
                            complete_journey=False, native_inventory=False, native_rollback=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "Poru receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
