"""Isolated request/accept alternatives for 2, 6 and 17.

Field 30 is a read-only numeric fixture. CLEAN is only opened, both pet
offers are declined, and the three extra inputs to 17 are preloaded.
Window continuity makes no claim about walking or a player save.
"""
import argparse
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import struct

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, git_blob, read, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_index import _conditions, _key, _terms
from tools.stoneage_quest_request_probe import (
    PERSON, RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json"
BLOB = "121965f3fd5809768e6d864d2a801220d6ecf303"
PATHS = {**{20+i: f"sainasu/event/event02_{i}" for i in (1, 2)},
         **{60+i: f"jaruga/event/event06_{i}" for i in (1, 2)},
         **{170+i: f"jaruga/event/event17_{i}" for i in (1, 2, 3, 4)}}
REQUESTS = ((21, 2), (22, 2), (61, 2), (174, 1))
ACCEPTS = ((21, 1), (22, 1), (61, 0), (61, 1), (62, 0), (62, 2), (171, 0), (172, 0), (173, 0), (174, 0))
MATERIALS = (2457, 2458, 2459)
REWARDS = {171: 2462, 172: 2460, 173: 2461}
ORDERS = {1: (22, 21), 2: (21, 22), 4: (21, 22), 8: (22, 21)}
FIELD30 = tuple(range(16))
SIX = {61: ("NOWEV=6&ITEM=2414*2", "NOWEV=6&ITEM=2414*1", "LV>0"),
       62: ("NOWEV=6&ITEM!=2414", "NOWEV=6&ITEM=2414*2", "NOWEV=6&ITEM=2414", "ENDEV=6&ITEM!=2414")}


class BranchProbe(RequestProbe):
    allowed_flags = frozenset((2, 6, 17))
    field30 = None

    def visit(self, cpu, pc, size, user):
        if self.names.get(pc) == "_CHAR_getInt":
            sp = cpu.reg_read(self.sp)
            ret, actor, field = struct.unpack("<3I", cpu.mem_read(sp, 12))
            if field == 30:
                require(ret in self.allowed and actor == PERSON and type(self.field30) is int
                        and self.field30 in FIELD30, "field 30 input")
                self.fields.add(30)
                cpu.reg_write(self.ax, self.field30)
                cpu.reg_write(self.sp, sp + 4)
                cpu.reg_write(self.ip, ret)
                return
        return super().visit(cpu, pc, size, user)


def _scope(root=None):
    cat, npc = frozen_catalogue(), read(NPC)
    blocks = {_key(b): b for b in cat["source_event_blocks"]}
    conditions = _conditions(blocks, {s["path"]: s["original_sha256"] for s in cat["source_scripts"]})
    sections = {}
    for role, keys in (("REQUEST", REQUESTS), ("ACCEPT", ACCEPTS)):
        actual = {k for k, b in blocks.items() if b["raw_type"] == role and b["event_number"] in (2, 6, 17)}
        require(actual == {(PATHS[site], i) for site, i in keys}, "branch section census")
        sections[role] = [list(k) for k in keys]
    pins = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    sites, terms = [], []
    for site, path in PATHS.items():
        r, = [r for r in npc["create_rows"] if any(a[0] == path for a in r[15])]
        require(r[11] == "changeevent" and r[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", pins[path][1]]]
                and r[1] == site % 10 - 1 and r[7][:2] == r[7][2:] and r[9] == 1, "branch source")
        if root is not None:
            name = "data/npc/" + r[0]
            raw = checked(root, name, pins[r[0]])
            fields = dict(list(iter_blocks(root / name))[r[1]])
            require(sha256(raw[r[2]:r[3]]).hexdigest() == r[4] and int(fields[b"time"]) == 0
                    and fields[b"enemy"] == b"changeevent|file:" + path.encode(), "branch CREATE")
        sites.append([site, r[5], *r[7][:2], r[4], pins[path][1]])
        for k in sorted(k for k in blocks if k[0] == path):
            b, i = blocks[k], k[1]
            expr = SIX[site][i] if site in SIX else conditions[k][1]
            require(b["source_file_sha"] == pins[path][1] and b["source_End_found"]
                    and sha256(expr.encode()).hexdigest() == b["condition_expression_decoded_cp950_UTF8_sha256"],
                    "branch condition")
            terms.append([site, i, _terms(expr)])
    require(all(blocks[PATHS[61], i]["source_operations"].get("GetPet") == 1 for i in (0, 1))
            and blocks[PATHS[62], 3]["event_number"] == -1, "6 offer or unnumbered refill")
    for site, item in REWARDS.items():
        refs = blocks[PATHS[site], 0]["item_numeric_refs"]
        require(refs["GetItem"] == [item] and refs["DelItem"] == [*MATERIALS, 2505], "17 choices")
    require(not any(set(MATERIALS).intersection(b["item_numeric_refs"].get(op, ()))
                    for b in blocks.values() for op in ("GetItem", "GetRandItem")), "17 grant references")
    return dict(sections=sections, sites=sites, conditions=terms, missing_catalogue_grants=list(MATERIALS))


def controls(n):
    if n == 2:
        for field in (1, 2):
            first, last = ORDERS[field]
            state = Start((2414 if first == 21 else 2415,), (2,))
            yield f"low_{field}", first, Start(level=0), field, {}
            yield f"active_{field}", first, state, field, dict(option=8)
            yield f"full_{field}", first, Start((2479,) * 15), field, {}
            for fault in ("factory", "insert"):
                yield f"request_{field}_{fault}", first, Start(), field, dict(fault=fault)
                yield f"delivery_{field}_{fault}", last, state, field, dict(fault=fault)
    elif n == 6:
        yield "zero", 61, Start(level=0), None, {}
        yield "early", 62, Start(), None, {}
        yield "active", 61, Start(now=(6,)), None, dict(option=8)
        yield "unnumbered", 62, Start(end=(6,)), None, dict(decline=True)
        yield "one", 62, Start((2414,), (6,)), None, dict(decline=True)
        for k in (13, 14):
            yield f"occupied_{k}", 62, Start((2479,) * k, (6,)), None, {}
        for fault in ("factory", "insert"):
            yield fault, 62, Start(now=(6,)), None, dict(fault=fault)
    else:
        yield "zero", 174, Start(level=0), None, {}
        yield "full", 174, Start((2479,) * 15), None, {}
        yield "held", 174, Start((2505,)), None, {}
        yield "replace", 174, Start(now=(17,)), None, dict(decline=True)
        full = (*MATERIALS, 2505)
        for site in REWARDS:
            yield f"without_flag_{site}", site, Start(full), None, {}
            for item in full:
                yield f"missing_{site}_{item}", site, Start(tuple(i for i in full if i != item), (17,)), None, {}
            for fault in ("factory", "insert"):
                yield f"delivery_{site}_{fault}", site, Start(full, (17,)), None, dict(fault=fault)


def _entry(probe, script, state):
    first, _, _ = probe.stage(script, *probe.start(state))
    return [_selected(first), first["header"], first["stop"], 30 in first["fields"]]


def _refuse(probe, script, bag, work):
    first, bag, work = probe.stage(script, bag, work)
    require(first["header"] == [0, 12, 235], "pet offer required")
    decline, _, _ = probe.stage(script, bag, work, first["header"], 8)
    require(decline["header"] is None and first["state"] == decline["state"], "6 decline")
    return dict(section=_selected(first), header=first["header"], declined_header=None, post=decline["state"])


def _active(probe, script, bag, work, n):
    # These message sections re-set an already active flag on entry.
    before = probe.state(bag)
    row, bag, work = probe.step(script, bag, work, None, None, None)
    require(row["stop"] == "return" and not row["writes"] and not row["prices"] and probe.gold == 99
            and probe.ops == [["take", n]] and probe.state(bag) == before, "active message")
    row.update(ops=probe.ops, state=before)
    phases = [row]
    if n == 6:
        require(row["header"] == [0, 4, 231], "6 active message")
        ack, bag, work = probe.stage(script, bag, work, row["header"], 4)
        phases.append(ack)
    require(phases[-1]["header"] is None, "active message closure")
    return compact(dict(phases=phases, cancel=None)), bag, work


def field30_for_site(site, field):
    """Only event 2 receives this input, even in a combined 2/6 trial."""
    require(type(site) is int and site in PATHS, "unknown branch site")
    return field if site in (21, 22) else None


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    p = BranchProbe(raw, symbols(raw))
    script = {site: scripts[path] for site, path in PATHS.items()}

    def run(order, start=Start(), field=None):
        bag, work = p.start(start)
        rows = []
        for site in order:
            p.field30 = field30_for_site(site, field)
            trace, bag, work = talk(p, script[site], bag, work, decline=True)
            rows.append(compact(trace))
        return rows, bag, work

    two = dict(matrix={}, clean={}, routes={})
    for field in FIELD30:
        p.field30 = field
        two["matrix"][str(field)] = [_entry(p, script[k], Start()) for k in (21, 22)]
    for field, order in ORDERS.items():
        two["routes"][str(field)] = run(order, field=field)[0]
        two["clean"][str(field)] = _entry(p, script[order[-1]], Start(end=(2,)))
    cross = {}
    for field in (1, 2):
        for first in (2, 6):
            a, b = ORDERS[field], (61, 62)
            order = a + b if first == 2 else b + a
            cross[f"{field}-{first}"] = dict(order=list(order), rows=run(order, field=field)[0])

    rows, bag, work = run((61, 62))
    held, bag, work = _active(p, script[62], bag, work, 6)
    offers = {"2": _refuse(p, script[61], bag, work)}
    for k in (1, 3):
        offers[str(k)] = _refuse(p, script[61], *p.start(Start((2414,) * k, (6,))))
    six = dict(route=rows, held=held, offers=offers)

    rows, bag, work = run((174,))
    held, bag, work = _active(p, script[174], bag, work, 17)
    seventeen = dict(request=rows[0], active=held, missing={}, routes={})
    for site in REWARDS:
        no_items, _, _ = talk(p, script[site], bag, work)
        seventeen["missing"][str(site)] = compact(no_items)
    for site in REWARDS:
        rows, bag, work = run((174, site), Start(MATERIALS))
        # Try the other two choices without resetting the first result.
        for other in REWARDS:
            if other != site:
                repeat, bag, work = talk(p, script[other], bag, work)
                rows.append(compact(repeat))
        seventeen["routes"][str(site)] = rows
    result = {"2": two, "6": six, "17": seventeen, "cross": cross}
    for n in (2, 6, 17):
        variants = result[str(n)]["controls"] = {}
        for key, site, state, field, options in controls(n):
            p.field30 = field
            trace, _, _ = talk(p, script[site], *p.start(state), **options)
            variants[key] = compact(trace)
    return result


def _check_two(data):
    require(set(data["matrix"]) == set(map(str, FIELD30)) and
            set(data["routes"]) == set(data["clean"]) == set(map(str, ORDERS)), "field 30 coverage")
    for field in FIELD30:
        for entry, bits in zip(data["matrix"][str(field)], ((2, 4), (1, 8)), strict=True):
            branch = next((i for i, v in enumerate(bits, 1) if v & field), None)
            expected = [[2, branch], [0, 12, 234], "return", True] if branch else [[-1, -1], None, "_rand", True]
            require(entry == expected, "field 30 alternative")
    for field, order in ORDERS.items():
        a, b = data["routes"][str(field)]
        branch = 1 if field <= 2 else 2
        issued, returned = (2414 if k == 21 else 2415 for k in order)
        require(a["selected"][0] == [2, branch] and a["post"] == _post(Start((issued,), (2,)))
                and b["selected"][0] == [1, 1] and b["post"] == _post(Start((returned,), end=(2,)))
                and a["decline"] and b["decline"] and b["cleared"] == b["inserted"] == [5], "2 delivery")
        require(data["clean"][str(field)] == [[0, branch], [0, 12, 237], "return", True], "CLEAN entry")


def _check_six(data):
    a, b = data["route"]
    two = _post(Start((2414, 2414), (6,)))
    require(a["selected"][0] == [2, 1] and a["post"] == _post(Start(now=(6,))) and a["decline"]
            and b["selected"][0] == [0, 1] and b["requested"] == [2414, 2414] and b["decline"]
            and b["post"] == two and data["held"]["selected"][0] == [1, 1]
            and data["held"]["changes"] == [[0, [["take", 6]]]] and data["held"]["post"] == two,
            "6 issue and repeat")
    for count in (1, 2, 3):
        offer = data["offers"][str(count)]
        require(offer == dict(section=[1 if count == 1 else 0, 1], header=[0, 12, 235], declined_header=None,
                              post=_post(Start((2414,) * count, (6,)))), "6 pet offer")
    c = data["controls"]
    require(c["one"]["selected"][0] == [2, 1] and c["one"]["requested"] == [2414]
            and c["one"]["post"] == two and c["occupied_13"]["inserted"] == [18, 19]
            and not c["occupied_14"]["changes"] and c["unnumbered"]["selected"][0] == [3, 1]
            and c["unnumbered"]["post"] == _post(Start((2414,), end=(6,))), "6 count or separate refill")


def _check_seventeen(data):
    request = data["request"]
    active = _post(Start((2505,), (17,)))
    refill = data["controls"]["replace"]
    require(request["selected"][0] == [1, 1] and request["post"] == data["active"]["post"] == active
            and data["active"]["selected"][0] == [2, 1] and data["active"]["changes"] == [[0, [["take", 17]]]]
            and refill["selected"][0] == [0, 1] and refill["post"] == active, "17 request or refill")
    require(set(data["routes"]) == set(data["missing"]) == set(map(str, REWARDS)), "17 choice coverage")
    for site, item in REWARDS.items():
        missing = data["missing"][str(site)]
        require(missing["stop"] == "_rand" and missing["post"] == active, "unexpected empty 17 offer")
        a, b, c, d = data["routes"][str(site)]
        require(a["decline"] and b["decline"] and a["selected"][0] == [1, 1] and b["selected"][0] == [0, 1]
                and a["post"] == _post(Start((*MATERIALS, 2505), (17,))) and a["inserted"] == [8]
                and b["cleared"] == [5, 6, 7, 8] and b["inserted"] == [5] and b["requested"] == [item]
                and b["post"] == _post(Start((item,), end=(17,))), "17 independent delivery")
        for row in (c, d):
            require(row["selected"][0] == [1, 1] and not row["changes"] and row["post"] == b["post"],
                    "17 second reward")


def _check_cross(data):
    # When 6 runs first, the direction chosen for 2 determines whether the
    # three copies of 2414 are cleared together or remain after delivery.
    expected = {"1-2": ((2414, 2414), []), "2-2": ((2415, 2414, 2414), []),
                "1-6": ((2414, 2414, 2414), [7]), "2-6": ((2415,), [5, 6, 7])}
    require(set(data) == set(expected), "cross-order coverage")
    for key, (ids, cleared) in expected.items():
        field, first = map(int, key.split("-"))
        order = ORDERS[field]
        sites = order + (61, 62) if first == 2 else (61, 62) + order
        record = data[key]
        a, b, c, d = record["rows"]
        require(record["order"] == list(sites) and all(row["decline"] for row in record["rows"])
                and a["post"][1] == [first] and b["post"][1:3] == ([[], [2]] if first == 2 else [[6], []])
                and c["post"][1:3] == ([[6], [2]] if first == 2 else [[2, 6], []])
                and d["post"] == _post(Start(ids, (6,), (2,))) and d["cleared"] == cleared,
                "2/6 item or flag overlap")


def _package(obs, scope):
    require(set(obs) == {"2", "6", "17", "cross"}, "branch coverage")
    specs = []
    for n in (2, 6, 17):
        rows = obs[str(n)]["controls"]
        require(set(rows) == {key for key, *_ in controls(n)}, "branch controls")
        for key, site, state, field, options in controls(n):
            specs.append([n, key, site, asdict(state), field, options])
            row = rows[key]
            if "fault" in options:
                retained = Start(end=(n,)) if key.startswith("delivery_") else state
                require(row["requested"] and not row["inserted"] and row["post"] == _post(retained),
                        "branch missing grant")
            elif key not in ("replace", "one", "unnumbered", "occupied_13"):
                require(not row["changes"] and row["post"] == _post(state), "unexpected control effect")
    _check_two(obs["2"])
    _check_six(obs["6"])
    _check_seventeen(obs["17"])
    _check_cross(obs["cross"])
    return dict(schema="stoneage.quest.request-branching.r1", carrier_sha256=CARRIER, sources=scope,
                balance=99, observations=obs, controls_sha256=digest(specs),
                summary=dict(requests=len(REQUESTS), accepts=len(ACCEPTS), controls=len(specs),
                             field30_openings=len(FIELD30)*2, cross_orders=len(obs["cross"]),
                             choices_17=len(REWARDS)),
                limits=dict(clean_confirmed=False, pet_transfer=False, random_reward=False, service_executed=False,
                            battle=False, field30_origin=False, end6_earned=False, materials_earned=False,
                            live_presence=False, movement=False, native_inventory=False, native_rollback=False,
                            player_write=False))


def private_check(root):
    root = Path(root).resolve()
    source = _scope(root)
    return _package(_observe(root), source)


def verify(data):
    require(serialize(data) == serialize(_package(data["observations"], _scope()))
            and git_blob((serialize(data) + "\n").encode()) == BLOB, "branching receipt")
    return data


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
