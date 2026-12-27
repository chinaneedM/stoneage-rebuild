"""Trace five-field post-state matches without proposing a new reply.

Only explicit JSON post fields count. The parent address owns a comparison.
A following contact must belong to the same ordered trial, and field 30
must be checked independently because it is not stored in post.
"""
import argparse
from collections import Counter, defaultdict
import json

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_divergent as split
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_unnumbered as other
from tools.stoneage_quest_exchange_audit import ROOT, REC, git_blob, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

PINS = {m.NAME: m.BLOB for m in (branch, split, credits, flags, other)}


def _parents(node, at=()):
    if type(node) is dict:
        if "post" in node:
            yield at, node
        for k, value in node.items():
            yield from _parents(value, (*at, k))
    elif type(node) is list:
        for i, value in enumerate(node):
            yield from _parents(value, (*at, i))


def _unique(items):
    data = dict(items)
    require(len(data) == len(items), "duplicate receipt key")
    return data


def _scan(paths, targets):
    # Canonical JSON preserves nested int/bool distinctions and slot order.
    by_state = defaultdict(list)
    for t in targets:
        by_state[serialize(t["before"])].append(t["index"])
    pins, data, hits, total = {}, {}, [], 0
    for f in sorted(paths):
        require(f.name not in pins, "duplicate receipt filename")
        raw = f.read_bytes()
        pins[f.name] = git_blob(raw)
        doc = json.loads(raw, object_pairs_hook=_unique)
        if f.name in PINS:
            data[f.name] = doc
        for path, row in _parents(doc):
            total += 1
            for ix in by_state.get(serialize(row["post"]), ()):
                hits.append((ix, f.name, path))
    require(all(pins.get(k) == pin for k, pin in PINS.items()), "missing or changed source receipt")
    return pins, data, hits, total


def _bindings(data):
    # Explicit trial addresses. Neighbouring controls in the same array
    # are not successive steps. Only two families below have a next step.
    tests = list(flags._cases(flags._targets(), data[flags.NAME]["inputs"]))
    for ix, i in ((7, 18), (9, 6), (11, 32), (32, 59), (36, 56)):
        (script, _), _, actor, _ = tests[i]
        yield ix, flags.NAME, ("observations", i), script, _post(actor), None, None

    conditions = {r["key"]: r["condition"] for r in data[other.NAME]["sections"]}
    for ix, key in ((7, "giiru/event/garunaev4#3"), (9, "giiru/event/garunaev1#3")):
        actor = other._inputs(other._terms(conditions[key]))
        yield ix, other.NAME, ("observations", key), key.split("#")[0], _post(actor), None, None

    for ix, i in ((8, 3), (10, 5)):
        entry = data[credits.NAME]["entries"][i]
        yield ix, credits.NAME, ("entries", i), entry["script"], entry["input"], None, None

    start, order = next((actor, seq) for key, actor, seq, *_ in split.cases() if key == "initial")
    yield (31, split.NAME, ("observations", "initial", 0), split.PATHS[order[0]],
           _post(start), None, split.PATHS[order[1]])

    name = branch.NAME
    site, actor, field = next((k, a, f) for tag, k, a, f, _ in branch.controls(2) if tag == "active_1")
    yield 47, name, ("observations", "2", "controls", "active_1"), branch.PATHS[site], _post(actor), field, None
    for field in (1, 8):
        first, second = branch.ORDERS[field]
        path = ("observations", "2", "routes", str(field), 0)
        yield 47, name, path, branch.PATHS[first], _post(Start()), field, branch.PATHS[second]
    sites = data[name]["observations"]["cross"]["1-2"]["order"]
    require(tuple(sites[:2]) == branch.ORDERS[1], "wrong 2/6 order")
    yield (47, name, ("observations", "cross", "1-2", "rows", 0), branch.PATHS[sites[0]],
           _post(Start()), branch.field30_for_site(sites[0], 1), branch.PATHS[sites[1]])


def _lookup(doc, path):
    for part in path:
        doc = doc[part]
    return doc


def _review(targets, data):
    known = {}
    for ix, name, path, script, before, field, following in _bindings(data):
        t = targets[ix]
        row = _lookup(data[name], path)
        require(_same(row["post"], t["before"]), "different target input")
        kind = "stop"
        if row["stop"] == "return":
            kind = "unchanged" if _same(before, row["post"]) else "changed"
        selection = row["selected"][0] if "replies" in row else row["selected"]
        contact = None
        if following:
            require(kind == "changed" and path[-1] == 0, "missing trial prefix")
            position = [*path[:-1], 1]
            second = _lookup(data[name], position)
            contact = dict(position=position, script=following, selected=second["selected"][0],
                           field30=field, replies=second["replies"], stop=second["stop"])
            require(following != t["script"] or not _same(field, t["field30"]), "review possible successor")
        key = ix, name, path
        require(key not in known, "duplicate binding")
        known[key] = dict(kind=kind, script=script, selected=selection, before=before, field30=field,
                          stop=row["stop"], same_script=script == t["script"], next=contact)
    return known


def _assemble(entries, known, hits, pins):
    require(len(hits) == len(set(hits)) and set(known) <= set(hits), "duplicate or missing archive match")
    for ix, source, path in hits:
        note = known.get((ix, source, path), dict(kind="unreviewed"))
        entries[ix]["positions"].append(dict(source=source, blob=pins[source], position=list(path), **note))


def report(*, index=None):
    table = openings.report(status="opening_only")
    entries = {r["index"]: dict(index=r["index"], number=r["number"], script=r["script"],
                                selected=[r["ordinal"], r["group"]], before=r["before"],
                                field30=r["field30"], positions=[]) for r in table["entries"]}
    if index is not None:
        require(type(index) is int and index in entries, "expected a pending opening index")
    pins, data, hits, total = _scan((ROOT / REC).glob("STONEAGE-QUEST-REQUEST-*.json"), entries.values())
    _assemble(entries, _review(entries, data), hits, pins)
    rows = list(entries.values()) if index is None else [entries[index]]
    reviewed = [p for r in rows for p in r["positions"] if p["kind"] != "unreviewed"]
    summary = dict(files=len(pins), posts=total, openings=len(rows), positions=len(reviewed),
                   matched=sum(any(p["kind"] != "unreviewed" for p in r["positions"]) for r in rows),
                   kinds=dict(Counter(p["kind"] for p in reviewed)), following=sum(bool(p["next"]) for p in reviewed),
                   unreviewed=sum(len(r["positions"]) for r in rows)-len(reviewed))
    return dict(schema="stoneage.quest.request-post-matches.r1", manifest_sha256=digest(pins),
                pending_sha256=table["sha256"], summary=summary, entries=rows, sha256=digest(rows),
                limits=dict(explicit_posts_only=True, establishes_reply=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--index", type=int, help="zero-based pending ACCEPT opening index")
    mode.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(index=args.index)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or args.index is not None else result["summary"]))
