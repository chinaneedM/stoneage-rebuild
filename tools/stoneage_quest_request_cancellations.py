"""Compare the recorded 232 prompts with their own input slots, flags and replies.

Only compact numeric receipts in SOURCES are in scope. A second reference
to an opening is not a second reply. Equal outcomes from separate histories
retain separate source positions. No inputs are loaded from player saves.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_branching as branching
from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_collections as collections
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_fullbag as fullbag
from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_minus_roster as minus
from tools import stoneage_quest_request_probe as probe
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_roster as roster
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_uncertain as uncertain
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_relay import serialize

SOURCES = (branching, chain, collections, first, fullbag, garuna, minus, quartet, quiz,
           relay, roster, routes, ruri, sequence, sink, stations, uncertain)
POSITIONS = "36280773cd13a1813045e058ddd40bda46ec3babdef9bdbc6b5c9db5ad80090d"


def _windows(value, path=()):
    if type(value) is dict:
        if [12, 232] in (value.get("headers") or []) or value.get("header") == [0, 12, 232]:
            yield path, value
        for key, child in value.items():
            yield from _windows(child, (*path, key))
    elif type(value) is list:
        for index, child in enumerate(value):
            yield from _windows(child, (*path, index))


def _state(start):
    return [probe.slots(probe.inventory(start.ids)), list(start.now), list(start.end),
            start.level, start.field17]


def _input(source, data, path):
    """Use the source's own fixture or a preceding callback in the same history."""
    tag = path[-1]
    if source is quartet:
        history = data["observations"][path[1]][path[2]]
        require(tag == 4 and _same(history[:4], quartet._expected_route(int(path[2]))[:4]),
                "missing quartet prefix")
        return 10, history[3]["post"], "sequence"
    if source is sequence and path[-2] == "reopen":
        rows = data["observation"]["origin"]["results"][path[3]]["reopen"]
        require(tag in (1, 2), "wrong origin contact")
        return int(path[3]), rows[tag-1]["post"], "sequence"
    if source is routes and path[-2:] == ("numbered_message", "follow"):
        index = routes.transfer.SIDE.index(routes.transfer.A)
        opening = data["observation"]["transfer"]["numbered_message"]["openings"][index]
        require(_same(opening, routes.transfer._expected_side()["openings"][index]),
                "missing no-window predecessor")
        return 7, opening[-1], "sequence"
    if source in (chain, relay, routes, sequence):
        if source is chain:
            cases = probe.checks()
        elif source is relay:
            cases = relay.controls()
        elif source is routes:
            cases = (routes.transfer.checks() if path[1] == "transfer" else
                     (c for group in routes.interlock.checks() for c in group))
        elif path[1] == "entrance":
            cases = sequence.entrance.controls()
        else:
            cases = sequence.origin.checks(int(path[3]))
        case, = (c for c in cases if c.tag == tag)
        require(not case.drift and not case.fault, "changed cancellation input")
        start = case.start
    elif source is collections:
        n = int(path[1])
        if path[2] == "matrix":
            start = collections.subset(n, int(tag))
        else:
            start, = (state for key, state, _ in collections.controls(n) if key == tag)
    elif source is garuna:
        n = int(path[2])
        start, = (state for key, _, state, _ in garuna._controls(n-2, n) if key == tag)
    elif source is roster:
        n, level, end, _, _ = next(case for case in roster.CASES if case[0] == int(path[1]))
        start = probe.Start(now=(n,), end=end, level=level)
    elif source is uncertain:
        require(path[1:3] == ("offers35", "223"), "wrong opening input")
        start = probe.Start(now=(35,))
    else:
        cases = source.controls(int(path[1])) if source is branching else source.controls()
        start, = (state for key, _, state, *_ in cases if key == tag)
    # The active-41 control may also be carrying the separate 42 flag.
    if source is routes and path[1] == "interlock":
        n = 41
    else:
        n, = start.now
    return n, _state(start), "fixture"


def _compare(n, before, row):
    bag, active, end, level, field = before
    require(all(type(v) is int for v in (n, level, field, *active, *end))
            and n in active and field == 20 and len(set(active+end)) == len(active+end)
            and all(type(k) is type(item) is int and 5 <= k <= 19 for k, item in bag)
            and len(dict(bag)) == len(bag), "unbound active request")
    selection = (row.get("section", row.get("selected")) if "header" in row else row["selected"][0])
    require(type(selection) is list and len(selection) == 2 and all(type(v) is int for v in selection)
            and selection[0] >= 0 and selection[1] >= 1, "invalid cancellation selection")
    if "header" in row:
        require(_same(row["header"], [0, 12, 232]) and _same(row["post"], before),
                "changed partial prompt")
        if n == 35:
            require(row["declined"] is False, "unobserved response")
            return "opened", [], row["selected"]
        require(n in (15, 16) and _same(row["declined_header"], [0, 1, 231]), "missing receipt")
        return "first_reply_only", [], row["section"]
    require(_same(row["headers"], [[12, 232], [1, 231]])
            and _same(row["selected"], [selection, selection, None])
            and row["stop"] == "return" and row["decline"] is False
            and row["requested"] == row["inserted"] == [], "unverified cancellation window")
    if _same(row["replies"], [8, 1]):
        require(row["changes"] == row["cleared"] == [] and _same(row["post"], before),
                "keep changed the actor")
        return "kept", [], selection
    slots = dict(bag)
    removed = []
    for index in row["cleared"]:
        require(type(index) is int and index in slots, "absent cancellation slot")
        removed.append([index, slots.pop(index)])
    operations = [["remove"]] * len(removed) + [["clear", n], ["field17", 19]]
    post = [list(map(list, sorted(slots.items()))), [v for v in active if v != n], end, level, 19]
    require(_same(row["replies"], [4, 1]) and _same(row["changes"], [[1, operations]])
            and _same(row["post"], post), "unexplained cancellation change")
    return "cancelled", removed, selection


def _references(data):
    # Check both overlaps against their source and vector, not just the output.
    (key, summary), = _windows(data[fullbag])
    original = data[sequence]["observation"]["entrance"]["controls"]["fourteen"]
    require(key == ("quantity", "windows", 0) and data[fullbag]["quantity"]["sequence_blob"] == sequence.BLOB
            and _same(summary, dict(held=len(original["post"][0]), ordinal=original["selected"][0][0],
                 headers=original["headers"], replies=original["replies"], deletion=None,
                 requested=[], inserted=[], retired_new=[], grant=None, outer=None,
                 active=original["post"][1], completed=original["post"][2])), "changed quantity reference")
    yield (sequence, ("observation", "entrance", "controls", "fourteen")), (fullbag, key)

    (key, short), = _windows(data[minus])
    parent = data[minus]["entries"][key[1]]
    left = data[uncertain]["observations"]["offers35"]["223"]["left"]
    members = list(map(list, uncertain._rosters(223)["left"]))
    require(key == ("entries", 71, "short") and parent["script"] == uncertain.PET
            and _same(parent["roster"][:-1], members) and _same(parent["input"], left["post"])
            and short["status"] == "redirected" and short["stop"] == "return"
            and _same(short["selected"], left["selected"]) and _same(short["header"], left["header"]),
            "changed short roster input")
    yield (uncertain, ("observations", "offers35", "223", "left")), (minus, key)


def _location(source, path):
    return dict(file=source.NAME, blob=source.BLOB, path=path)


def _pair(entries):
    """Compare equal inputs without connecting two different histories."""
    def key(entry):
        source = entry["source"]
        # Two orders of taking 10/11 reach identical bags and flags.
        order = source["path"][2] if source["file"] == quartet.NAME else None
        return (source["blob"], entry["number"], entry["input_kind"], order,
                serialize(entry["selected"]), serialize(entry["before"]))

    kept = {}
    for entry in entries:
        if entry["outcome"] == "kept":
            identity = key(entry)
            require(identity not in kept, "ambiguous keep history")
            kept[identity] = entry["source"]["path"]
    for entry in entries:
        if entry["outcome"] == "cancelled":
            path = kept.pop(key(entry), None)
            if path is not None:
                entry["keep_path"] = path


def _join(data):
    entries, references = [], dict(_references(data))
    for source in SOURCES:
        if source in (fullbag, minus):
            continue
        for path, row in _windows(data[source]):
            n, before, kind = _input(source, data[source], path)
            outcome, removed, selection = _compare(n, before, row)
            entry = dict(number=n, source=_location(source, path), input_kind=kind, selected=selection,
                         outcome=outcome, before=before, removed=removed, post=row["post"])
            if (source, path) in references:
                entry["also"] = _location(*references.pop((source, path)))
            entries.append(entry)
    require(not references, "orphan cancellation reference")
    _pair(entries)
    require(probe.digest(entries) == POSITIONS, "changed cancellation positions")
    return entries


@cache
def _verified():
    entries = _join({s: _load(s.NAME, s.BLOB) for s in SOURCES})
    counts = Counter(r["outcome"] for r in entries)
    cancelled = [r for r in entries if r["outcome"] == "cancelled"]
    items = Counter("removed" if r["removed"] else "held" if r["before"][0] else "initially_empty"
                    for r in cancelled)
    removed = sum(len(r["removed"]) for r in cancelled)
    paired = sum("keep_path" in r for r in cancelled)
    require(counts == dict(kept=65, cancelled=27, opened=7, first_reply_only=10)
            and items == dict(removed=8, held=12, initially_empty=7) and removed == 9 and paired == 19,
            "changed cancellation coverage")
    return serialize(dict(schema="stoneage.quest.request-cancellations.r1",
                          sources=len(SOURCES), positions=sum(1+("also" in r) for r in entries),
                          entries=entries, paired_keeps=paired,
                          counts=dict(counts), cancelled_bags=dict(items), removed_slots=removed,
                          numbers=sorted({r["number"] for r in entries}),
                          limits=dict(all_routes=False, player_write=False, native_save=False,
                                      retake_inferred=False, gameplay_enabled=False)))


def report(*, details=False):
    result = json.loads(_verified())
    if not details:
        del result["entries"]
    return result


def lookup(number):
    require(type(number) is int, "expected integer event number")
    data = report(details=True)
    rows = [row for row in data["entries"] if row["number"] == number]
    require(rows, "no recorded cancellation prompt for this number")
    return dict(number=number, entries=rows, limits=data["limits"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--details", action="store_true")
    select.add_argument("--number", type=int)
    args = parser.parse_args()
    try:
        print(serialize(lookup(args.number) if args.number is not None else report(details=args.details)))
    except ValueError as exc:
        parser.error(str(exc))
