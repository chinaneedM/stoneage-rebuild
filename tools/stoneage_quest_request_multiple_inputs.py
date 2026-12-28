"""Compare the final inputs of 18 recorded intervals with the 178 ACCEPT openings.

Use the post immediately before the final contact within the same trial.
Field 30 comes from the branch fixture, never from a five-field post.
Repeated traces and independent controls retain their own receipt addresses.
"""
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_multiple_status as multiple
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize


def _addresses():
    """Resolve each interval by trial name and owner, including shared quartet trials."""
    s = multiple.sections
    for field in s.branches.ORDERS:
        yield (2, f"field-{field}"), (s.branches, ["observations", "2", "routes", str(field)], field)
    yield (4, "full_relay"), (s.sequence, ["observation", "entrance", "chains", "full_relay"], None)
    yield (7, "transfer"), (s.routes, ["observation", "transfer", "main"], None)
    for first in s.quartet.CASES:
        for n in (10, 11):
            yield (n, f"route-{first}"), (s.quartet, ["observations", "routes", str(first)], None)
    for site in s.branches.REWARDS:
        yield (17, f"supplied-{site}"), (s.branches, ["observations", "17", "routes", str(site)], None)
    yield (28, "stations"), (s.stations, ["observations", "chain"], None)
    yield (20, "initial"), (s.split, ["observations", "initial"], None)
    for tag in ("from39", "from40", "from42"):
        yield (46, tag), (s.split, ["observations", tag], None)


def _at(doc, position):
    for key in position:
        require((type(doc) is dict and type(key) is str and key in doc)
                or (type(doc) is list and type(key) is int and 0 <= key < len(doc)),
                "unknown raw receipt address")
        doc = doc[key]
    return doc


def _field(doc, field, paths, ask):
    """Check the route's controlled field against the separate first-contact matrix."""
    b = multiple.sections.branches
    require(type(field) is int and field in b.ORDERS, "unknown branch field")
    first, last = b.ORDERS[field]
    position = ["observations", "2", "matrix", str(field), first-21]
    cell = _at(doc, position)
    require(_same(paths, [b.PATHS[first], b.PATHS[last]])
            and _same(cell, [ask["selected"][0], [0, *ask["headers"][0]], "return", True])
            and _same(b.field30_for_site(last, field), field), "wrong branch direction or field")
    return dict(position=position, trace=digest(cell))


def _terminal(n, terminal, before, hand):
    """Check the exact flag delta, including the second completion on number 10."""
    selected = hand["selected"][0]
    flags = terminal["flags"]
    require(_same(selected, [terminal["key"][1], 1]) and _same(hand["selected"], [selected]*3)
            and _same(hand["headers"], [[12, 235], [1, 430]]) and _same(hand["replies"], [4, 1])
            and hand["stop"] == "return", "incomplete handoff")
    post = hand["post"]
    writes = [op for op in multiple._ops(hand) if op[0] in ("clear", "take", "finish", "field17")]
    increment = int(n in (11, 46))
    expected = [["clear", n], *[["finish", x] for x in flags]]
    if increment:
        expected.append(["field17", before[4]+1])
    require(_same(writes, expected) and n in before[1] and set(flags).isdisjoint(before[2])
            and _same(post[1:], [[x for x in before[1] if x != n], sorted(before[2]+flags),
                                 before[3], before[4]+increment]), "unexplained post fields or flag writes")
    return dict(post=post, now_removed=[n], end_added=flags, field17_delta=increment,
                requested=hand["requested"], cleared=hand["cleared"], inserted=hand["inserted"])


def _compare(e, before, field, ref, hand, load):
    diff = {k: a for k, a, b in zip(outcomes.FIELDS, [*before, field], [*e["before"], e["field30"]], strict=True)
            if not _same(a, b)}
    match = "different_input" if diff else "same_input"
    if list(diff) == ["field30"]:
        match = "field30_only"
    comparisons = []
    for w in e["witnesses"]:
        raw = _at(load(w["source"], w["blob"]), w["position"])
        require(digest(raw) == w["trace"] and _same(raw["post"], w["post"]), "changed terminal witness")
        same_address = all(_same(w[k], ref[k]) for k in ("source", "blob", "position"))
        if same_address:
            require(not diff and _same(raw, hand), "same receipt address with different input or result")
        comparisons.append(dict(source=w["source"], position=w["position"], trace=w["trace"], status=w["status"],
                                same_address=same_address, same_trace=w["trace"] == ref["trace"],
                                same_post=_same(w["post"], hand["post"]), same_input=not diff))
    alternative = any(_same(w, dict(**ref, differs=diff)) for w in e["alternatives"])
    return dict(index=e["index"], opening_status=e["status"], opening_before=e["before"],
                opening_field30=e["field30"], differs=diff, match=match, comparisons=comparisons,
                recorded_alternative=alternative)


def _entry(owner, window, sample, address, openings, load):
    n, blob, tag, paths, rows, first, last = sample
    source, prefix, field = address
    doc = load(source.NAME, source.BLOB)
    require(blob == source.BLOB and _same(_at(doc, prefix)[:len(rows)], rows)
            and _same(window, multiple._window(owner, blob, tag, paths, rows, first, last)),
            "different source interval")
    previous, hand = rows[last-1], rows[last]
    require(previous["stop"] == "return", "missing preceding return")
    before = previous["post"]
    matrix = _field(doc, field, paths, rows[first]) if n == 2 else None
    require((n == 2) == (field is not None), "misplaced field input")
    terminal, = (a for a in owner["accepts"] if _same(a["key"], window["accept"]))
    identity = dict(number=n, script=paths[last], ordinal=hand["selected"][0][0], group=hand["selected"][0][1],
                    section=terminal["section"], header=[0, *hand["headers"][0]])
    targets = [e for e in openings if all(_same(e[k], v) for k, v in identity.items())]
    require(len(targets) == 1, "ambiguous or missing terminal opening")
    ref = dict(source=source.NAME, blob=blob, position=[*prefix, last], trace=digest(hand))
    return dict(**identity, **ref, name=tag, interval=window["interval"], request=window["request"],
                request_position=[*prefix, first], request_trace=digest(rows[first]),
                previous_position=[*prefix, last-1], previous_trace=digest(previous),
                before=before, field30=field, request_matrix=matrix, owner_status=owner["status"],
                **_terminal(n, terminal, before, hand),
                **_compare(targets[0], before, field, ref, hand, load))


def _summary(rows):
    traces = defaultdict(list)
    for r in rows:
        traces[r["trace"]].append(r)
    repeated = []
    for group in traces.values():
        if len(group) == 1:
            continue
        a, b = group
        require(a["index"] == b["index"] and _same(a["before"], b["before"])
                and _same(a["post"], b["post"]), "unexpected shared terminal trace")
        repeated.append(dict(index=a["index"], names=[a["name"], b["name"]],
                             same_field30=_same(a["field30"], b["field30"])))
    comparisons = [w for r in rows for w in r["comparisons"]]
    require(len({(r["source"], serialize(r["position"])) for r in rows}) == len(rows),
            "duplicate terminal position")
    return dict(windows=len(rows), numbers=len({r["number"] for r in rows}),
                openings=len({r["index"] for r in rows}), traces=len(traces), repeated=repeated,
                matches=dict(Counter(r["match"] for r in rows)),
                same_address=sum(w["same_address"] for w in comparisons),
                other_witnesses_same_input=sum(w["same_input"] and not w["same_address"] for w in comparisons),
                same_post_different_input=sum(w["same_post"] and not w["same_input"] for w in comparisons),
                recorded_alternatives=sum(r["recorded_alternative"] for r in rows),
                different_fields=dict(Counter(k for r in rows for k in r["differs"])))


@cache
def _public():
    baseline = outcomes.report()
    outcomes._validate(baseline["entries"])
    portfolio = multiple.report()
    owners = {e["number"]: e for e in portfolio["entries"]}
    declared = {(n, w["name"]): w for n, e in owners.items() for w in e["windows"]}
    addresses = dict(_addresses())
    require(declared.keys() == addresses.keys() and len(declared) == portfolio["counts"]["windows"] == 18,
            "incomplete interval set")
    load = cache(_load)
    rows = []
    for sample in multiple._windows(json.loads(multiple._inputs())):
        n, _, name, *_ = sample
        key = n, name
        require(key in declared, "unowned or repeated window")
        rows.append(_entry(owners[n], declared.pop(key), sample, addresses[key], baseline["entries"], load))
    require(not declared, "missing window")
    summary = dict(portfolio=len(owners), without_windows=sorted(n for n, e in owners.items() if not e["windows"]),
                   **_summary(rows))
    sources = dict(catalogue=portfolio["catalogue"], openings=baseline["openings"], outcomes=outcomes.ROWS_SHA256,
                   receipts={r["source"]: r["blob"] for r in rows})
    return serialize(dict(schema="stoneage.quest.request-multiple-inputs.r1", sources=sources,
                          summary=summary, entries=rows, sha256=digest(rows),
                          limits=dict(intervals_joined=False, new_replies=False, post_field30=False,
                                      service_return=False, actual_travel=False, player_write=False,
                                      gameplay_enabled=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    result = report()
    print(serialize({k: result[k] for k in ("schema", "summary", "sha256")}))
