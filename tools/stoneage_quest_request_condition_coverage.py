"""Offline numeric checks of PC request selection and repeat visits.

One term changes per negative trial. Stop at the first window except for
the seven alternate negative-number cases. Keep controlled state isolated.
The index remains an immutable input.
"""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_branching as sp
from tools import stoneage_quest_request_unnumbered as anon
from tools.stoneage_quest_exchange_audit import CARRIER, frozen_catalogue, git_blob, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_index import CATALOGUE_BLOB, _terms, request_index
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-CONDITIONS-20261226.json"
BLOB = "d23eb8a2584ef84955fb6ff0fe38500933453f69"


def _read_groups(root, refs):
    # Match the source ordinal itself. Several sections can share an expression.
    pins = {s["path"]: (s["original_size"], s["original_sha256"])
            for s in frozen_catalogue()["source_scripts"]}
    lines = {}
    supplements = {}
    for r in refs:
        path, i = r["path"], r["ordinal"]
        if path not in lines:
            raw = checked(root, "data/npc/"+path, pins[path])
            lines[path] = [v for v in raw.splitlines() if v.strip().startswith((b"TYPE:", b"EVENT:"))]
        kind, condition = lines[path][2*i:2*i+2]
        require(kind == b"TYPE:REQUEST" and condition.startswith(b"EVENT:")
                and sha256(condition[6:]).hexdigest() == r["condition_sha256"], "source order")
        groups = _terms(condition[6:].decode("ascii"))
        if r["conditions"] is None:
            supplements[anon._key(r)] = groups
        else:
            require(groups == r["conditions"], "different condition grouping")
    require(len(lines) == 59, "script count")
    return supplements


def _resolve(refs, supplements):
    missing = {anon._key(r) for r in refs if r["conditions"] is None}
    require(len(missing) == 16 and set(supplements) == missing, "condition supplement scope")
    resolved = {}
    for r in refs:
        key = anon._key(r)
        groups = supplements.get(key, r["conditions"])
        counts = Counter()
        tokens = []
        for group in groups:
            terms = []
            for field, op, value, interval, quantity in group:
                require(type(value) is int and value >= 0 and interval is quantity is None
                        and ((field == "LV" and op == ">")
                             or (field in ("SP","NOWEV") and op == "=")
                             or (field in ("ENDEV","ITEM") and op in ("=","!="))), "term shape")
                counts[field] += 1
                terms.append(field+op+str(value))
            tokens.append("&".join(terms))
        require(sha256(",".join(tokens).encode("ascii")).hexdigest() == r["condition_sha256"],
                "condition digest")
        if r["event_number"] == 2:
            require(counts.pop("SP", 0) == 2, "SP field count")
        require(counts == r["condition_keywords"] and key not in resolved, "term identity")
        resolved[key] = groups
    require(Counter(map(len, resolved.values())) == {1:70, 2:11}, "group count")
    return resolved


def _input(terms, invert=None):
    values, level = {}, 1
    for i, (key, op, n, _, _) in enumerate(terms):
        if key == "LV":
            level = n + int(i != invert)
        elif (op == "=") != (i == invert):
            values.setdefault(key, set()).add(n)
    ids, now, end, bits = (tuple(sorted(values.get(k, ()))) for k in ("ITEM","NOWEV","ENDEV","SP"))
    return Start(ids, now, end, level), sum(1 << bit for bit in bits)


def _truth(terms, state, field30):
    groups = {"ITEM":state.ids, "NOWEV":state.now, "ENDEV":state.end}
    for key, op, n, _, _ in terms:
        if key == "LV":
            yield state.level > n
        elif key == "SP":
            yield bool(field30 & (1 << n))
        else:
            yield (n in groups[key]) == (op == "=")


def _cases(resolved):
    for key, groups in resolved.items():
        for j, group in enumerate(groups, 1):
            for inverted in (None, *range(len(group))):
                s, bits = _input(group, inverted)
                require([i for i,b in enumerate(_truth(group, s, bits)) if not b]
                        == ([] if inverted is None else [inverted]), "multiple changed predicates")
                if inverted is None:
                    require([k for k,g in enumerate(groups,1) if all(_truth(g,s,bits))] == [j],
                            "ambiguous single-group trial")
                yield key, j, 0 if inverted is None else inverted+1, s, bits
        if len(groups) == 2:
            s, bits = _input(groups[0]+groups[1])
            require(all(_truth(groups[0]+groups[1],s,bits)), "impossible joint conditions")
            yield key, 0, 0, s, bits


def _observe(root, refs, resolved, cases):
    raw, scripts = sources(root, [r["path"] for r in refs])
    probe = sp.BranchProbe(raw, symbols(raw))
    # Include the existing quiz, quartet and unpaired control flags.
    read_flags = {v for groups in resolved.values() for g in groups for k,_,v,_,_ in g
                  if k in ("NOWEV","ENDEV")}
    probe.allowed_flags = frozenset(read_flags | {r["event_number"] for r in refs if r["event_number"] > 0}
                                    | {12,22,47,55,56,57,71,180})
    entries = []
    for key, j, i, state, bits in cases:
        path = key.rsplit("#",1)[0]
        probe.field30 = bits if path in (sp.PATHS[21],sp.PATHS[22]) else None
        row, bag, _ = probe.step(scripts[path], *probe.start(state), None, None, None)
        require(not row["writes"] and not row["prices"] and probe.gold == probe.fixture_gold,
                "unexpected wallet change")
        delta = None
        if probe.ops or probe.state(bag) != anon._post(state):
            delta = [probe.ops, row["cleared"], row["requested"], row["inserted"], probe.state(bag)]
        entries.append([_selected(row), row["stop"], row["header"], 30 in row["fields"], delta])
    return entries


def _alternatives(root, refs, resolved):
    targets = [r for r in refs if r["event_number"] == -1 and len(resolved[anon._key(r)]) == 2]
    raw, scripts = sources(root, [r["path"] for r in targets])
    probe, rows = anon._Probe(raw, symbols(raw)), {}
    for r in targets:
        key = anon._key(r)
        state, _ = _input(resolved[key][1])
        rows[key] = compact(talk(probe, scripts[r["path"]], *probe.start(state))[0])
    return rows


def _verify_alternatives(refs, resolved, records):
    baseline = anon.load_report()["observations"]
    expected = {}
    for r in refs:
        key = anon._key(r)
        if r["event_number"] != -1 or len(resolved[key]) != 2:
            continue
        first = baseline[key]
        start, _ = _input(resolved[key][1])
        before = anon._post(start)
        expected[key] = dict(first, post=[first["post"][0], *before[1:]],
                             selected=[None if s is None else [r["ordinal"],2] for s in first["selected"]])
    require(len(expected) == 7 and serialize(expected) == serialize(records), "second branch result")
    for key, row in records.items():
        state, _ = _input(resolved[key][1])
        anon._delta(anon._post(state), row)
        require(-1 not in row["post"][1]+row["post"][2], "negative flag")
    require(sum(bool(r["requested"]) for r in records.values()) == 3, "alternative grant count")


def _canonical(refs, supplements, entries, records, repeats):
    resolved = _resolve(refs, supplements)
    _verify_alternatives(refs, resolved, records)
    cases = list(_cases(resolved))
    inputs = [[key,j,i,anon._post(s),bits] for key,j,i,s,bits in cases]
    summary = _verify_entries(cases, entries)
    _verify_visits(repeats)
    return dict(schema="stoneage.quest.request-conditions.r1", carrier_sha256=CARRIER,
                catalogue_blob=CATALOGUE_BLOB, unnumbered_blob=anon.BLOB,
                supplements=supplements, inputs_sha256=digest(inputs), groups_sha256=digest(resolved),
                columns=["selection","stop","header","field30_read","early_change"],
                changes=["actions","cleared","requested","inserted","post"],
                observations=entries, second_unnumbered=records, summary=summary,
                repeat_openings=repeats, repeat_inputs=digest([anon._post(s) for s in visits()]),
                limits=dict(natural_inputs=False, all_combinations=False, travel=False,
                            accepted_all=False, random_result=False, service_executed=False,
                            original_inventory=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    refs = request_index()["requests"]
    supplements = _read_groups(root, refs)
    resolved = _resolve(refs, supplements)
    extra = [(BAIT,1,0,s,0) for s in visits()]
    entries = _observe(root, refs, resolved, [*list(_cases(resolved)), *extra])
    return _canonical(refs, supplements, entries[:-len(extra)], _alternatives(root, refs, resolved),
                      entries[-len(extra):])


def verify(doc):
    expected = _canonical(request_index()["requests"], doc["supplements"], doc["observations"],
                          doc["second_unnumbered"], doc["repeat_openings"])
    require(serialize(doc) == serialize(expected) and git_blob((serialize(doc)+"\n").encode()) == BLOB,
            "conditions receipt")
    return doc


def load_report():
    return verify(_load(NAME, BLOB))


BAIT = "jaruga/event/bait_01#21"
REPEATS = {"giiru/event/garunaev1#3":26, "giiru/event/garunaev4#3":25}


def _early(key, i, state):
    if i != 2:
        return None
    if key in REPEATS:
        require(state == Start(now=(REPEATS[key],)), "wrong flag reassertion")
        return [[["take",REPEATS[key]]],[],[],[],anon._post(state)]
    if key == BAIT:
        require(state == Start((2593,),level=5), "wrong removal input")
        return [[["remove"]],[5],[],[],anon._post(Start(level=5))]
    return None


def _redirects(cases, entries):
    catalogue = {(b["script_path"],b["script_block_ordinal"]):b["raw_type"]
                 for b in frozen_catalogue()["source_event_blocks"]}
    results = {}
    for (key,j,i,_,_), (selected,*_) in zip(cases,entries,strict=True):
        if i and selected != [-1,-1]:
            target = key.rsplit("#",1)[0], selected[0]
            require(target in catalogue, "unknown alternate section")
            results[key,j,i] = (*target, catalogue[target])
    require(len({(path,ordinal) for path,ordinal,_ in results.values()}) == 44
            and Counter(v[2] for v in results.values()) == dict(REQUEST=15,ACCEPT=7,MESSAGE=56),
            "redirect coverage")
    return results


def _verify_entries(cases, entries):
    counts = Counter()
    require(len(entries) == len(cases) == 296, "opening scope")
    for (key, j, i, state, _), (sel, stop, header, field, delta) in zip(cases, entries, strict=True):
        path, number = key.rsplit("#",1)
        ordinal = int(number)
        require(all(type(n) is int for n in sel) and len(sel) == 2 and
                field is (path in (sp.PATHS[21],sp.PATHS[22]) and i != 1), "selection fields")
        require(serialize(delta) == serialize(_early(key,i,state)), "unreviewed opening change")
        if not i:
            require(sel == [ordinal,j or 1] and stop == "return" and delta is None, "group not selected")
            counts["alone" if j else "both_first"] += 1
        elif sel == [-1,-1]:
            require(header is None and delta is None and stop in ("_rand","return"), "empty opening")
            require((stop == "return") == (key == "jaruga/event/ruri02#1"), "unexpected fallback")
            counts["stopped" if stop == "_rand" else "empty"] += 1
        else:
            require(sel[0] >= 0 and sel[0] != ordinal and sel[1] > 0 and stop == "return", "predicate leak")
            counts["other"] += 1
            if delta is not None:
                require(header == [0,4,231] and sel == [23 if key == BAIT else 4,1], "opening changed")
                counts["removed" if key == BAIT else "reasserted"] += 1
    require(counts == dict(alone=92, both_first=11, stopped=114, empty=1, other=78,
                           removed=1, reasserted=2), "opening outcomes")
    require(digest(entries) == "042243675545cec761edea3408149f1dc1f5e36be4c7e49a865d12857efd3070",
            "changed order or window")
    _redirects(cases, entries)
    return dict(counts)


def visits():
    yield Start(level=4)
    yield Start((2593,),level=4)
    yield Start(level=5)
    for n in range(1,16):
        yield Start((2593,)*n,level=5)
    for ids in ((2479,2593,2479,2593), (2479,)*14+(2593,),
                (2593,2594), (2594,2593), (2589,2593), (2593,2589)):
        yield Start(ids,level=5)
    for level in (6,25):
        yield Start((2593,),level=level)


def _verify_visits(rows):
    require(len(rows) == 26, "repeat opening count")
    for s,row in zip(visits(),rows,strict=True):
        if s.level == 4:
            expected = [[-1,-1],"_rand",None,False,None]
        elif not s.ids:
            expected = [[21,1],"return",[0,12,234],False,None]
        elif 2589 in s.ids:
            expected = [[22,1],"return",[0,4,231],False,None]
        else:
            original = anon._post(s)
            removed = [slot for slot,n in original[0] if n == 2593]
            remaining = [pair for pair in original[0] if pair[1] != 2593]
            require(removed, "missing item under test")
            delta = [[["remove"] for _ in removed],removed,[],[],[remaining,*original[1:]]]
            expected = [[23,1],"return",[0,4,231],False,delta]
        require(serialize(row) == serialize(expected), "repeat opening drift")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
