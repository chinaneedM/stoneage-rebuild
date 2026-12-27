"""Compare recorded multi-item conversations with ordered declarations and actual slots.

Rows are independent witnesses. A complete list of requests, a successful
insertion and a completion flag describe three different observations.
"""
import argparse
from collections import Counter
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_batch_openings as openings
from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_entrance as entrance
from tools import stoneage_quest_request_grant_operands as grants
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_other_debits as other
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SOURCES = {m.NAME: m.BLOB for m in (sequence, branches, quartet, routes, jaruga, other, poru)}
ROWS_SHA256 = "2fd374172d475fdf83b1bfb0e5590906cf50b05b3cb562d45dda83379d77ac9d"


def _samples():
    """Resolve each observation from its source, never from a matching result elsewhere."""
    data = {}

    def fetch(src, position):
        if src not in data:
            data[src] = src.collect() if src == other else src.load_report()
        x = data[src]
        for key in position:
            x = x[key]
        return x

    def trial(src, pos, script, state, *, fault=None, target=None, drift=None):
        before = _post(state)
        effective = _post(replace(state, ids=tuple(drift[1]))) if drift else before
        return dict(source=src.NAME, position=pos, script=script, before=before, effective=effective,
                    drift_phase=drift[0] if drift else None, fault=fault, target=target), fetch(src, pos)

    def following(src, pos, script):
        prior = fetch(src, [*pos[:-1], pos[-1]-1])
        require(pos[-1] > 0 and prior["stop"] == "return", "missing previous return")
        return dict(source=src.NAME, position=pos, script=script, before=prior["post"], effective=prior["post"],
                    prior_trace=digest(prior), drift_phase=None, fault=None, target=None), fetch(src, pos)

    base = ["observation", "entrance"]
    for name in entrance.BLOCKED:
        yield following(sequence, [*base, "chains", name, 1], entrance.SECOND)
    for c in entrance.controls():
        if c.path == entrance.SECOND and c.tag in ("one-occupied", "no-room", "mid-factory", "mid-insert"):
            yield trial(sequence, [*base, "controls", c.tag], c.path, c.start, drift=c.drift,
                        fault=c.fault, target=1 if c.fault else None)

    yield following(branches, ["observations", "6", "route", 1], branches.PATHS[62])
    for name, site, state, _, opts in branches.controls(6):
        if name in ("occupied_13", "occupied_14", "factory", "insert"):
            yield trial(branches, ["observations", "6", "controls", name], branches.PATHS[site],
                        state, fault=opts.get("fault"), target=1 if opts.get("fault") else None)

    for family in ("routes", "declined_10", "cancelled_10", "loaded"):
        for key in sorted(fetch(quartet, ["observations", family])):
            yield following(quartet, ["observations", family, key, 3], quartet.PATHS[12])
    for name, site, state, fault, n in quartet.controls():
        if site == 12 and fault:
            yield trial(quartet, ["observations", "controls", name], quartet.PATHS[12], state,
                        fault=fault, target=n)
    for checks in routes.interlock.checks():
        for c in checks:
            if c.tag in ("priority-12", "priority-12-reissue"):
                yield trial(routes, ["observation", "interlock", "controls", c.tag], c.path, c.start)

    for path in (["route"], ["loaded", "11"], ["loaded", "12"]):
        yield following(jaruga, ["observations", *path, 4], jaruga.PATHS[3])
    for name, site, state, fault, n in jaruga.controls():
        if name.startswith("4_"):
            yield trial(jaruga, ["observations", "controls", name], jaruga.PATHS[site], state, fault=fault, target=n)

    for c in other._cases():
        pos = ["observations", c.tag]
        if _same(fetch(other, pos)["selected"][0], [0, 1]):
            yield trial(other, pos, other.PATH, c.initial, drift=c.drift, fault=c.fault, target=c.target)

    for tag, path, state, _, _ in poru.controls(63):
        if tag == "refill":
            yield trial(poru, ["observations", "63", "controls", tag], path, state)


def _verify_sample(meta, row, declaration):
    """Check the prefix that was actually attempted, including a failed last request."""
    script, n = meta["script"], declaration["number"]
    selected = [declaration["ordinal"], 1]
    require(script == declaration["script"] and _same(row["selected"][0], selected)
            and row["stop"] == "return" and _same(row["cleared"], []), "unexpected section, stop or removal")
    message = declaration["role"] == "MESSAGE"
    notice = _same(row["replies"], [4, 1, 1])
    redirected = any(s is not None and not _same(s, selected) for s in row["selected"])
    if message:
        expected = [[selected, None], [[4, 231]], [4]]
    else:
        selections = [selected] * 3
        if redirected:
            phase = meta["drift_phase"]
            require(n == 53 and phase in (1, 2), "unexpected change of selection")
            selections[phase:] = [[7, 1]] * (3-phase)
        expected = [selections + ([None] if notice else []),
                    [[12, 235], [1, 430]] + ([[1, 231]] if notice else []), [4, 1, 1] if notice else [4, 1]]
    require(_same([row["selected"], row["headers"], row["replies"]], expected), "different reply sequence")
    before, post = meta["effective"], row["post"]
    fault, target = meta["fault"], meta["target"]
    wanted, slots = row["requested"], row["inserted"]
    amount, placed = len(wanted), len(slots)
    ordered = [code for code, qty in declaration["terms"] for _ in range(qty if qty is not None else 1)]
    require(len(ordered) > 1 and _same(wanted, ordered[:amount]) and placed <= amount <= placed+1,
            "wrong request prefix")
    require(all(type(pair) is list and len(pair) == 2 and all(type(v) is int for v in pair)
                and pair[0] == i and pair[1] > 0 for i, pair in enumerate(before[0], 5))
            and len(before[0]) <= 15, "invalid input slots")
    used = dict(before[0])
    free = [k for k in range(5, 20) if k not in used]
    require(_same(slots, free[:placed]) and len(before[0]) == len(used), "different physical slots")
    require(not notice or (n in (4, 6, 12) and len(free) < len(ordered)) or (n == 18 and not free),
            "unexplained inventory notice")
    if fault is not None:
        require(fault in ("factory", "insert") and _same(target, amount)
                and amount == placed+1 and amount <= len(free), "wrong failure position")
    elif notice or redirected:
        require(not wanted and not row["changes"] and _same(before, post), "changed blocked input")
    elif amount != placed:
        require(placed == len(free), "missing insertion despite available slot")
    else:
        require(placed == len(ordered), "incomplete successful batch")

    issued = [[slot, item] for slot, item in zip(slots, wanted[:placed], strict=True)]
    used.update(issued)
    require(_same(post[0], [list(v) for v in sorted(used.items())]), "different returned inventory")
    completed = n in post[2] and n not in before[2]
    require(completed == (n in (18, 53) and amount > 0), "different completion write")
    actions = [["create"], ["insert"]] * amount
    if fault == "factory":
        actions.pop()
    if completed:
        require(n in (18, 53), "unexpected completion")
        actions.extend([["clear", n], ["finish", n]])
        if n == 53:
            actions.append(["field17", 21])
    require(_same(row["changes"], [[0 if message else 2, actions]] if actions else []),
            "actions disagree with the recorded requests")
    if completed:
        require(_same(post[1:], [[x for x in before[1] if x != n], sorted([*before[2], n]),
                                 before[3], 21 if n == 53 else before[4]]), "different completion state")
    else:
        require(_same(post[1:], before[1:]), "different actor or flags")

    status = "redirected" if redirected else "no_request" if not amount else (
        "complete_batch" if placed == len(ordered) else "partial_batch" if placed else "no_insertion")
    principal, = declaration["openings"]
    require(principal["status"] == "selected" and not principal["roster"]
            and _same(principal["selected"], selected) and _same(principal["header"], [0, *row["headers"][0]]),
            "unrelated principal opening")
    diff = [name for name, v, w in zip(("slots", "active", "ended", "level", "field17"),
                                      meta["before"], principal["before"], strict=True) if not _same(v, w)]
    return dict(**meta, grant_index=declaration["index"], opening_source=principal["source"],
                opening_position=principal["position"], opening_trace=principal["trace"], differs=diff, trace=digest(row), ordinal=selected[0], group=selected[1], section=declaration["section"],
                number=n, header=row["headers"][0], replies=row["replies"], selected=row["selected"],
                requested=wanted, issued=issued, post=post, completed=completed, status=status)


def _rows():
    declarations = {(e["script"], e["ordinal"]): e for e in openings.report()["entries"]}
    for meta, row in _samples():
        yield _verify_sample(meta, row, declarations[meta["script"], row["selected"][0][0]])


def _summary(rows):
    return dict(records=len(rows), same_start=sum(not r["differs"] for r in rows),
                unmodified_start=sum(not r["differs"] and not r["fault"] and r["drift_phase"] is None for r in rows),
                sections=len({r["section"] for r in rows}),
                requests=sum(len(r["requested"]) for r in rows), insertions=sum(len(r["issued"]) for r in rows),
                status=dict(Counter(r["status"] for r in rows)), completion_writes=sum(r["completed"] for r in rows),
                completed_short=sum(r["completed"] and r["status"] != "complete_batch" for r in rows),
                faults=sum(r["fault"] is not None for r in rows), drift=sum(r["drift_phase"] is not None for r in rows))


@cache
def _public():
    rows = list(_rows())
    require(len({(r["source"], tuple(r["position"])) for r in rows}) == len(rows)
            and digest(rows) == ROWS_SHA256, "changed batch or source position")
    return serialize(dict(schema="stoneage.quest.request-batch-deliveries.r1", sources=SOURCES,
                          transfers=grants.BLOB, openings_sha256=openings.ROWS_SHA256, entries=rows, summary=_summary(rows), sha256=ROWS_SHA256,
                          limits=dict(trials_joined=False, player_write=False, gameplay=False, native_cause=False)))


def report(*, number=None):
    doc = json.loads(_public())
    if number is not None:
        rows = [r for r in doc["entries"] if _same(r["number"], number)]
        require(rows, "unknown event number")
        doc.update(scope_sha256=doc["sha256"], entries=rows, summary=_summary(rows), sha256=digest(rows))
    return doc


def coverage(*, index=None):
    """Keep bag-only evidence distinct from complete actor snapshots."""
    from tools import stoneage_quest_request_batch_exchanges as exchanges

    opening, delivered, exchange = openings.report(), report(), exchanges.report()
    entries = []
    for target, bag in zip(opening["entries"], exchange["entries"], strict=True):
        require(all(_same(target[k], bag[k]) for k in ("script", "ordinal", "section", "line", "terms")),
                "different batch declaration")
        matches = [r for r in delivered["entries"] if r["grant_index"] == target["index"]]
        records = bag["observations"]
        kind = "actor" if matches else "inventory" if records else "opening_only"
        require(not (matches and records), "review overlapping evidence before classification")
        same = [r for r in matches if not r["differs"] and not r["fault"] and r["drift_phase"] is None]
        entries.append(dict(index=target["index"], script=target["script"], ordinal=target["ordinal"],
                            section=target["section"], number=target["number"], terms=target["terms"],
                            kind=kind, openings=len(target["openings"]), controls=len(target["controls"]),
                            conversations=len(matches), comparable=len(same), inventory=len(records)))
    require(len(entries) == 31 and sum(e["conversations"] for e in entries) == len(delivered["entries"]),
            "batch coverage")
    if index is not None:
        selected = [r for r in entries if _same(r["index"], index)]
        require(len(selected) == 1, "not a batch grant index")
        return selected[0]
    return dict(entries=entries, openings=opening["sha256"], exchanges=exchange["sha256"],
                deliveries=delivered["sha256"], summary=dict(sections=len(entries),
                    kinds=dict(Counter(r["kind"] for r in entries)),
                    comparable_sections=sum(bool(r["comparable"]) for r in entries),
                    opening_indices=[r["index"] for r in entries if r["kind"] == "opening_only"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--number", type=int)
    mode.add_argument("--coverage", action="store_true")
    mode.add_argument("--index", type=int, help="zero-based index in the direct grant table")
    args = parser.parse_args()
    result = coverage(index=args.index) if args.coverage or args.index is not None else report(number=args.number)
    print(serialize(result if args.details or args.index is not None else result["summary"]))
