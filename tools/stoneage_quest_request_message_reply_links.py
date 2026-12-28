"""Link ordinary MESSAGE openings to independently archived PC reply trials.

A control is located by its declared input, never by its final snapshot.
A redirect is attributed to the actual selection. Opening indices and reply
addresses have different denominators, even when the traces are identical.
"""
from collections import Counter, defaultdict
from dataclasses import asdict
from functools import cache
import json

from tools import stoneage_quest_request_redirect_messages as openings
from tools import stoneage_quest_request_unselected_controls as controls
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_multiple_inputs import _at
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _starts():
    yield from controls._starts()
    samples = controls.samples
    for n in (64, 65):
        for tag, path, state, *_ in samples.poru.controls(n):
            yield samples.poru, ["observations", str(n), "controls", tag], path, state, None
    for tag, state, _ in samples.materials.controls(45):
        yield samples.materials, ["observations", "45", "controls", tag], samples.materials.PATHS[45], state, None
    for tag, site, state, bits, _ in samples.branches.controls(2):
        if not tag.startswith("low_"):
            yield samples.branches, ["observations", "2", "controls", tag], samples.branches.PATHS[site], state, bits
    # The transfer's first main step is a separate, non-faulted observation.
    routes = samples.routes
    transfer = routes.transfer
    yield routes, ["observation", "transfer", "main", 0], transfer.PATHS[transfer.ORDER[0]], transfer.A, None


def _address(row):
    return row["source"], serialize(row["position"])


def _candidates(starts, load):
    seen = set()
    for src, pos, path, actor, bits in starts:
        trial = dict(source=src.NAME, blob=src.BLOB, position=pos, script=path, before=_post(actor), field30=bits)
        address = _address(trial)
        require(address not in seen, "duplicate trial address")
        seen.add(address)
        raw = _at(load(src.NAME, src.BLOB), pos)
        require(type(raw) is dict and raw.get("selected"), "missing compact observation")
        yield dict(trial, trace=digest(raw)), raw


def _checked_opening(row, blocks, load):
    src = {"ordinary": openings.ordinary, "alternate": openings.alternates}[row["archive"]]
    pos = row["position"]
    require((row["source"], row["blob"]) == (src.NAME, src.BLOB)
            and _same(pos, ["indices", row["index"]]) and type(row["index"]) is int,
            "wrong opening address")
    doc = load(src.NAME, src.BLOB)
    require(_same(row["pattern_position"], ["patterns", _at(doc, pos)]), "wrong opening pattern")
    raw = _at(doc, row["pattern_position"])
    checks, groups, header, stop, change = raw
    n = len(groups) // 2
    selected = row["selected"]
    require(digest(raw) == row["trace"] and n > 0 and len(checks) == len(groups) == 2*n
            and all(type(i) is int for i in checks + groups) and _same(checks[:n], checks[n:])
            and _same(groups[:n], groups[n:]) and groups[:n-1] == [-1]*(n-1) and groups[-1] > 0
            and _same(selected, [checks[-1], groups[-1]]) and _same(row["physical_selected"], selected)
            and _same(header, row["header"]) and stop == row["stop"] == "return"
            and change is row["early_change"] is None and _same(row["roster"], []),
            "changed opening scan or effect")
    path = row["script"]
    owner = blocks[path, selected[0]]
    target = blocks[path, row["target"][0]]
    require(target["raw_type"] == "MESSAGE" and _same(target["event_number"], -1), "wrong MESSAGE target")
    return owner, target


def _opening(row, blocks, load):
    owner, target = _checked_opening(row, blocks, load)
    selected, header = row["selected"], row["header"]
    if owner["raw_type"] == "REQUEST":
        require(_same(owner["event_number"], 7) and _same(row["target"], [3, 1])
                and _same(selected, [1, 1]) and _same(header, [0, 12, 234]), "wrong REQUEST owner")
        result = "request"
    else:
        require(owner["raw_type"] == "MESSAGE" and _same(owner["event_number"], -1)
                and (header is None or _same(header, [0, 4, 231])), "wrong selected MESSAGE")
        result = "silent" if header is None else "reply"
    return dict(row, result=result, section=owner[openings.SECTION], target_section=target[openings.SECTION],
                selected_type=owner["raw_type"], number=owner["event_number"],
                redirected=not _same(selected, row["target"]))


def _transfer(w, expected):
    routes = controls.samples.routes
    t = routes.transfer
    require((w["source"], w["blob"]) == (routes.NAME, routes.BLOB)
            and w["script"] == t.PATHS[t.ORDER[0]] and _same(w["before"], _post(t.A)),
            "wrong transfer start")
    pos = w["position"]
    prefix = ["observation", "transfer"]
    if _same(pos, [*prefix, "main", 0]):
        expected.update(selected=[[1, 1], [1, 1], None], decline=True, headers=[[12, 234], [1, 231]],
                        replies=[4, 1], changes=[[1, [["create"], ["insert"], ["take", 7]]]],
                        requested=[2425], inserted=[6], post=_post(t.B))
        return "issued"
    cases = {c.tag: c for c in t.checks()}
    require(_same(pos, [*prefix, "controls", pos[-1]]) and pos[-1] in cases, "wrong transfer control")
    case = cases[pos[-1]]
    require(case.path == w["script"] and _same(_post(case.start), w["before"]) and _same(case.option, 4),
            "wrong transfer case")
    if case.drift is not None:
        require(case.fault is None and case.drift == (1, ()), "different input before reply")
        expected.update(selected=[[1, 1], [-1, -1], None], headers=[[12, 234], [1, 231]],
                        replies=[4, 1], post=[[], *w["before"][1:]])
        return "drift"
    require(case.fault in ("factory", "insert"), "unverified transfer fault")
    ops = [["create"]] if case.fault == "factory" else [["create"], ["insert"]]
    expected.update(selected=[[1, 1], [1, 1]], headers=[[12, 234]], replies=[4],
                    requested=[2425], changes=[[1, ops]])
    return case.fault


def _compare(row, trial, raw):
    require(row["source"] != trial["source"] and row["script"] == trial["script"]
            and _same(row["before"], trial["before"]) and trial["field30"] is None
            and _same(row["selected"], raw["selected"][0]) and digest(raw) == trial["trace"],
            "different trial input, address or selection")
    expected = dict(selected=[row["selected"]], decline=False, stop="return", headers=[], replies=[],
                    changes=[], requested=[], inserted=[], cleared=[], post=row["before"])
    kind = row["result"]
    if kind == "request":
        kind = _transfer(trial, expected)
    elif kind == "reply":
        expected.update(selected=[row["selected"], None], headers=[[4, 231]], replies=[4])
    else:
        require(kind == "silent", "unrecognized MESSAGE outcome")
    require(_same(raw, expected) and _same(row["header"], [0, *raw["headers"][0]] if raw["headers"] else None),
            "changed compact reply or effect")
    return dict(trial, kind=kind, **raw)


def _join(opening_rows, trials, blocks, load):
    by_input = defaultdict(list)
    for trial, raw in trials:
        by_input[trial["script"], serialize(trial["before"])].append((trial, raw))
    seen = set()
    for archive, row in opening_rows:
        address = _address(row)
        require(address not in seen, "duplicate opening address")
        seen.add(address)
        matches = by_input.get((row["script"], serialize(row["before"])))
        if matches:
            entry = _opening(dict(row, archive=archive, index=row["position"][1]), blocks, load)
            yield dict(entry, links=[_compare(entry, trial, raw) for trial, raw in matches])


def _unique(entries):
    witnesses = {}
    for row in entries:
        seen = set()
        for w in row["links"]:
            address = _address(w)
            require(address not in seen and _same(witnesses.setdefault(address, w), w), "conflicting reply address")
            seen.add(address)
    return list(witnesses.values())


@cache
def _public():
    load = cache(_load)
    routes = controls.samples.routes
    t = routes.transfer
    signature = digest([t.ORDER, [asdict(s) for s in t.SIDE], [asdict(c) for c in t.checks()]])
    require(signature == load(routes.NAME, routes.BLOB)["observation"]["transfer"]["inputs_sha256"],
            "different transfer inputs")
    scope = list(openings._ordinary())
    counts = Counter(tag for tag, _ in scope)
    trials = list(_candidates(_starts(), load))
    require(counts == dict(ordinary=1046, alternate=49) and len(trials) == 530, "different trial scope")
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    entries = list(_join(scope, trials, blocks, load))
    witnesses = _unique(entries)
    summary = dict(openings=dict(counts), controls=len(trials)-1, transfer_main=1, matched=len(entries),
                   redirected=sum(r["redirected"] for r in entries),
                   results=dict(Counter(r["result"] for r in entries)),
                   links=sum(len(r["links"]) for r in entries), addresses=len(witnesses),
                   kinds=dict(Counter(w["kind"] for w in witnesses)))
    return serialize(dict(schema="stoneage.quest.request-message-reply-links.r1", summary=summary,
                          entries=entries, witnesses=witnesses, sha256=digest(entries),
                          sources={t["source"]: t["blob"] for t, _ in trials},
                          limits=dict(exhaustive=False, same_trial=False, inferred_replies=False,
                                      natural_route=False, gameplay_enabled=False, player_write=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    doc = report()
    print(serialize({k: doc[k] for k in ("schema", "summary", "sha256")}))
