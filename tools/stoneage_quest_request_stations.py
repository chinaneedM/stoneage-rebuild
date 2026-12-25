"""Events 28 and 31. Validate the fixed owners and isolated numeric calls.

The order below is an inventory witness only. The five final ACCEPTs are
independent offers. None is confirmed. No travel, reward or player file.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, git_blob, indexed, read, require
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import (
    RequestProbe, Start, checked, compact, digest, frozen_catalogue, sources, symbols, talk,
)
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-STATIONS-20261226.json"
BLOB = "356cfa17054080caef965d93bc0dc8ca633c349e"
CREATE = "giiru/event/ev28.create"
PATHS = [f"giiru/event/ev28_{i}" for i in (*range(24), "end", *(f"ed{k}" for k in range(1, 6)))]
GROUPS = ((1, 5, 5), (6, 8, 8), (9, 13, 12), (14, 18, 15), (19, 23, 19))
REQUIRED = (2507, 2509, 2511, 2513, 2515)
ORDER = (0, *(n for _, _, n in GROUPS), 24, 24)
FINALS = ((2518, 54, 91), (2519, 57, 94), (2520, 55, 92), (2526, 56, 93), (2525, 481, 95))


class StationProbe(RequestProbe):
    allowed_flags = frozenset((28, 31))


def _material(site):
    i, chosen = next((i, n) for i, (a, b, n) in enumerate(GROUPS) if a <= site <= b)
    return REQUIRED[i], REQUIRED[i] + int(chosen != site)


def controls():
    yield "low", 0, Start(level=30), {}
    yield "end28", 0, Start(end=(28,), level=31), {}
    yield "keep28", 0, Start(now=(28,), level=31), dict(option=8)
    yield "inactive", 5, Start(level=31), {}
    yield "both", 1, Start((2508, 2507), (28,), level=31), {}
    yield "full_new", 5, Start((2479,)*15, (28,), level=31), {}
    yield "full_held", 5, Start((2508,) + (2479,)*14, (28,), level=31), {}
    yield "no28", 24, Start(REQUIRED, level=31), {}
    yield "full_finish", 24, Start(REQUIRED + (2479,)*10, (28,), level=31), {}
    yield "replace", 24, Start(end=(28,), level=31), dict(decline=True)
    yield "full_replace", 24, Start((2479,)*15, end=(28,), level=31), {}
    yield "keep31", 24, Start((2517,), (31,), (28,), 31), dict(option=8)
    yield "end31", 24, Start((2517,), end=(28, 31), level=31), {}
    for fault in ("factory", "insert"):
        yield "finish_" + fault, 24, Start(REQUIRED, (28,), level=31), dict(fault=fault)
        yield "replace_" + fault, 24, Start(end=(28,), level=31), dict(fault=fault)
    yield "no_end", 25, Start((2517,), (31,), level=31), dict(option=8)
    yield "no_now", 25, Start((2517,), end=(28,), level=31), dict(option=8)
    yield "no_item", 25, Start((), (31,), (28,), 31), dict(option=8)


def _missing(probe, script, n):
    # This MESSAGE repeats a flag set before its first window. Inspect
    # that single call separately without weakening the shared guard.
    state = Start(REQUIRED[:n] + REQUIRED[n+1:] + (REQUIRED[n]+1,), (28,), level=31)
    bag, work = probe.start(state)
    row, post, _ = probe.step(script, bag, work, None, None)
    require(_selected(row) == [3, n+1] and row["header"] == [0, 4, 231]
            and row["stop"] == "return" and probe.ops == [["take", 28]] and bag == post
            and not any(row[k] for k in ("writes", "prices", "cleared", "requested", "inserted"))
            and probe.gold == probe.fixture_gold and probe.state(post) == _post(state), "partial handoff")
    return dict(missing=REQUIRED[n], selected=_selected(row), header=row["header"][1:],
                ops=probe.ops, post=probe.state(post))


def _observe(root):
    raw, scripts = sources(root, PATHS)
    probe = StationProbe(raw, symbols(raw))
    bag, work = probe.start(Start(level=31))
    chain = []
    for site in ORDER:
        trace, bag, work = talk(probe, scripts[PATHS[site]], bag, work, decline=True)
        chain.append(compact(trace))
    offers = []
    for site in range(25, 30):
        trace, post, _ = talk(probe, scripts[PATHS[site]], bag, work.copy(), option=8)
        require(post == bag, "unexpected reward")
        offers.append(compact(trace))
    variants = {}
    for name, site, state, options in controls():
        trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(state), **options)
        variants[name] = compact(trace)
    missing = [_missing(probe, scripts[PATHS[24]], i) for i in range(5)]
    matrix = []
    for site in range(1, 24):
        odd, output = _material(site)
        for ordinal, ids in enumerate(((odd,), (odd+1,), ())):
            state = Start(ids, (28,), level=31)
            if (site, ordinal) == (21, 2):
                # No indexed numeric GetItem in this section. Never
                # substitute the neighboring stations' value.
                trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(state), option=8)
                row = compact(trace)
                require(row["selected"] == [[2, 1], None] and row["headers"] == [[12, 235]]
                        and row["replies"] == [8] and not row["changes"] and row["post"] == _post(state),
                        "unnumbered operand boundary")
                matrix.append([site, ordinal, [], None, None, digest(row)])
                continue
            trace, _, _ = talk(probe, scripts[PATHS[site]], *probe.start(state))
            row = compact(trace)
            require(row["selected"][0] == [ordinal, 1] and row["stop"] == "return" and
                    row["requested"] == [output] and row["inserted"] == [5+len(ids)] and not row["cleared"]
                    and row["post"] == _post(Start(ids+(output,), (28,), level=31)), f"station {site}/{ordinal}")
            matrix.append([site, ordinal, list(ids), output, row["inserted"][0], digest(row)])
    return dict(chain=chain, offers=offers, controls=variants, missing=missing, matrix=matrix)


def _rules(site):
    # Conditions are compared by their original section hashes. Keep
    # repeated predicates in source order, including the two omissions.
    if site == 0:
        yield 28, "REQUEST", "LV>30", (), None, None
        yield -1, "MESSAGE", "ENDEV=28", (), None, None
    elif site < 24:
        odd, output = _material(site)
        for item in (odd, odd+1):
            deleted = () if (site, item) == (23, 2515) else (item,)
            yield 28, "ACCEPT", f"NOWEV=28&ITEM={item}", deleted, output, None
        absent = (odd+1, odd) if site == 5 else (odd, odd+1)
        cond = ",".join(f"NOWEV=28&ITEM!={i}" for i in absent)
        yield 28, "ACCEPT", cond, (), None if site == 21 else output, None
    elif site == 24:
        full = "NOWEV=28" + "".join(f"&ITEM={i}*1" for i in REQUIRED)
        partial = ",".join(f"NOWEV=28&ITEM!={i}" for i in REQUIRED)
        yield 28, "ACCEPT", full, REQUIRED, 2517, None
        yield 31, "REQUEST", "ENDEV=28&ITEM!=2517", (), 2517, None
        yield 31, "REQUEST", "ENDEV=28&ITEM=2517", (), None, None
        yield 28, "MESSAGE", partial, tuple(range(2507, 2517)), None, None
    else:
        item, pet, check = FINALS[site-25]
        yield 31, "ACCEPT", "ENDEV=28&NOWEV=31&ITEM=2517", (2517,), item, pet
        base = "ENDEV=28&ENDEV=31&ITEM!=2517"
        test = f"&PET>0-{check}"
        prior = f"{base}&ITEM={item}{test}," if site != 29 else ""
        yield -1, "MESSAGE", prior+base+test, (), None, None


def _scope(root=None):
    npc = read(NPC)
    rows = indexed(npc["create_rows"])
    pins = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    owners = {k for k, r in rows.items() if r[15] and r[15][0][0] in PATHS}
    require(owners == {(CREATE, i) for i in range(30)}, "station owners")
    blocks = [r for r in frozen_catalogue()["source_event_blocks"]
              if r["script_path"] in PATHS or r["event_number"] in (28, 31)]
    sections = {(r["script_path"], r["script_block_ordinal"]): r for r in blocks}
    require(len(blocks) == len(sections) == 85, "section coverage")
    if root is not None:
        raw = checked(root, "data/npc/" + CREATE, pins[CREATE])
        entries = list(iter_blocks(root / ("data/npc/" + CREATE)))
        require(len(entries) == 30, "CREATE count")
    points, records = [], []
    for i, path in enumerate(PATHS):
        row = rows[CREATE, i]
        floor = 31701 + sum(i > n for n in (5, 8, 13, 18, 24))
        require(row[5] == floor and not row[8] and row[7][:2] == row[7][2:] and row[9] == 1
                and row[11] == "changeevent" and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", pins[path][1]]],
                "wrong placement")
        points.append([i, floor, *row[7][:2], row[10], row[4], pins[path][1]])
        if root is not None:
            fields = dict(entries[i])
            require(len(fields) == len(entries[i]) and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                    and fields[b"time"] == b"0" and fields[b"createnum"] == b"1" and int(fields[b"floorid"]) == floor
                    and list(map(int, fields[b"borncorner"].split(b","))) == row[7] and int(fields[b"dir"]) == row[10]
                    and sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "station block")
            script = checked(root, "data/npc/" + path, pins[path])
            pets = [int(s.split(b":")[1]) for s in script.splitlines() if s.startswith(b"GetPet:")]
            require(pets == ([FINALS[i-25][1]] if i >= 25 else []), "pet operand")
        for j, (number, kind, cond, deleted, item, pet) in enumerate(_rules(i)):
            section = sections[path, j]
            end = [number] if i >= 24 and j == 0 else []
            ops = dict(EVENT=1, EventNo=1, TYPE=1)
            for k, present in (("DelItem", deleted), ("GetItem", item), ("GetPet", pet), ("EndSetFlg", end)):
                if present:
                    ops[k] = 1
            refs = section["item_numeric_refs"]
            require(section["event_number"] == number and section["raw_type"] == kind
                    and section["condition_expression_decoded_cp950_UTF8_sha256"] == sha256(cond.encode()).hexdigest()
                    and section["source_file_sha"] == pins[path][1] and section["source_operations"] == ops
                    and section["end_set_flags"] == end and refs.get("DelItem", []) == list(deleted)
                    and refs.get("GetItem", []) == ([item] if item else []), f"section {i}/{j}")
            records.append([i, j, number, kind, list(deleted), item, pet, end,
                            section["source_section_decoded_cp950_normalized_UTF8_sha256"]])
    require(len({tuple(r[1:4]) for r in points}) == 30 and len(records) == 85, "distinct points")
    return dict(create_sha256=pins[CREATE][1], points=points, sections=records)


def _accept(section, ids, item, *, chain=False, finish=False):
    ops = [["create"], ["insert"]]
    if finish:
        ops += [["clear", 28], ["finish", 28]]
    post = Start(ids+(item,), () if finish else (28,), (28,) if finish else (), 31)
    return dict(selected=[[section, 1]]*3, headers=[[12, 235], [1, 430]], replies=[4, 1], decline=chain,
                stop="return", changes=[[2, ops]], cleared=[], requested=[item], inserted=[5+len(ids)], post=_post(post))


def _declined(section, post):
    return dict(selected=[[section, 1], None], headers=[[12, 235]], replies=[8], decline=False, stop="return",
                changes=[], cleared=[], requested=[], inserted=[], post=post)


def _expected_chain():
    rows = []
    for n, section, state in ((28, 0, Start(now=(28,), level=31)),
                              (31, 2, Start(REQUIRED+(2517,), (31,), (28,), 31))):
        rows.append(dict(selected=[[section, 1], [section, 1], None], headers=[[12, 234], [1, 231]], replies=[4, 1],
                         decline=True, stop="return", changes=[[1, [["take", n]]]], cleared=[], requested=[],
                         inserted=[], post=_post(state)))
    middle = [_accept(2, REQUIRED[:i], x, chain=True) for i, x in enumerate(REQUIRED)]
    return [rows[0], *middle, _accept(0, REQUIRED, 2517, chain=True, finish=True), rows[1]]


def _expected_matrix():
    for site in range(1, 24):
        odd, output = _material(site)
        for ordinal, ids in enumerate(((odd,), (odd+1,), ())):
            if (site, ordinal) == (21, 2):
                refused = _declined(2, _post(Start(now=(28,), level=31)))
                yield [site, ordinal, [], None, None, digest(refused)]
            else:
                accepted = _accept(ordinal, ids, output)
                yield [site, ordinal, list(ids), output, 5+len(ids), digest(accepted)]


def _verify_controls(rows):
    require(set(rows) == {k for k, *_ in controls()}, "control coverage")
    for key, _, state, _ in controls():
        row = rows[key]
        if key == "both":
            require(row == _accept(0, state.ids, 2508), "item precedence")
            continue
        if key == "replace":
            require(row["selected"] == [[1, 1], None, [1, 1], None] and row["decline"]
                    and row["headers"] == [[32, 234], [12, 234], [1, 231]] and row["replies"] == [32, 4, 1]
                    and row["changes"] == [[2, [["create"], ["insert"], ["take", 31]]]]
                    and row["requested"] == [2517] and row["inserted"] == [5] and not row["cleared"]
                    and row["post"] == _post(Start((2517,), (31,), (28,), 31)), "replacement branch")
            continue
        require(not row["cleared"] and not row["inserted"], "unexpected slot update")
        if key.startswith("finish_") or key == "full_finish":
            # Even without a successful insertion, flag writes were
            # observed. Do not use these controls as successful claims.
            ops = [["create"]] + ([] if key.endswith("_factory") else [["insert"]])
            require(row["requested"] == [2517] and row["selected"] == [[0, 1]]*3 and
                    row["changes"] == [[2, ops + [["clear", 28], ["finish", 28]]]], "failed handoff")
            state = Start(state.ids, end=(28,), level=31)
        elif key.startswith("replace_") or key == "full_held":
            ops = [["create"]] + ([] if key.endswith("_factory") else [["insert"]])
            require(row["changes"] == [[2, ops]] and row["requested"] == [2507 if key == "full_held" else 2517],
                    "unsuccessful issue")
        else:
            require(not row["changes"] and not row["requested"], "unexpected grant")
            if key in ("keep28", "keep31"):
                require(row["headers"][0] == [12, 232] and row["replies"][0] == 8, "revisit branch")
            elif key in ("full_new", "full_replace", "end28"):
                require(row["selected"][0] == [2 if key == "full_new" else 1, 1], "control section")
            else:
                require(row["stop"] == "_rand" and row["selected"] == [None if key == "end31" else [-1, -1]],
                        "random fallback")
        require(row["post"] == _post(state), "changed control state")


def _package(data, scope):
    chain = _expected_chain()
    require(data["chain"] == chain, "event handoff state")
    require(data["offers"] == [_declined(0, chain[-1]["post"])]*5, "reward boundary")
    require(data["matrix"] == list(_expected_matrix()), "station branch table")
    require(len(data["missing"]) == 5, "missing controls")
    for i, row in enumerate(data["missing"]):
        ids = REQUIRED[:i]+REQUIRED[i+1:]+(REQUIRED[i]+1,)
        require(row == dict(missing=REQUIRED[i], selected=[3, i+1], header=[4, 231], ops=[["take", 28]],
                            post=_post(Start(ids, (28,), level=31))), "missing item order")
    _verify_controls(data["controls"])
    require(digest(data) == "d8638b052e7d35e50d42cb25bea570fb0db588651707fa4da15be99adca08144", "station observations")
    return dict(schema="stoneage.quest.request-stations.r1", carrier=CARRIER, **scope,
                order=list(ORDER), offer_sites=list(range(25, 30)), observations=data,
                summary=dict(owners=len(scope["points"]), sections=len(scope["sections"]), groups=len(GROUPS),
                             material_branches=len(data["matrix"]), material_grants=sum(r[3] is not None for r in data["matrix"]),
                             offer_declines=len(data["offers"]), missing_controls=len(data["missing"]),
                             controls=len(data["controls"])),
                limits=dict(travel=False, required_visit_order=False, service=False, battle=False, random_outcome=False,
                            inferred_item=False, native_inventory=False, reward_confirmed=False, end31_written=False,
                            pet_grant=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    scope = _scope(root)
    return _package(_observe(root), scope)


def verify(report):
    expected = _package(report["observations"], _scope())
    require(serialize(expected) == serialize(report) and git_blob((serialize(report)+"\n").encode()) == BLOB,
            "station receipt")
    return report


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    print(serialize(verify(private_check(args.root)) if args.root else load_report()))
