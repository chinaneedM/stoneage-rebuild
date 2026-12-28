"""Compare the actual delivery inputs of unique REQUEST/ACCEPT pairs to isolated openings.

Read the archived steps used by handoff recovery before it builds any save
images. Repeated profiles remain separate, even when their final inputs match.
The eight held pairs point to their existing stops or flag conflict only.
"""
import argparse
from collections import Counter, defaultdict, namedtuple
from functools import cache
import json

from tools import stoneage_quest_request_opening_outcomes as openings
from tools import stoneage_quest_request_pair_status as status
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

pairs = status.pairs
fixed, recovery = pairs.fixed, pairs.recovery
Trace = namedtuple("Trace", "name steps")


def _traces():
    for name, blob, links in pairs._links():
        yield name, blob, links, "same_sequence"
    for name, n, _ in recovery.supplied._cases():
        yield name, recovery.supplied.BLOB, ((n, 0, 1),), "materials_preloaded"
    yield recovery.poru.NAME, recovery.poru.source.BLOB, ((65, 0, 1),), "materials_preloaded"


def _address(name, n, i, site):
    """Resolve each profile's local site number and its raw contact address together."""
    if name == "early-1":
        return fixed.first, fixed.first.PATHS[site], ["observations", "route", i]
    if name == "early-3-5":
        return fixed.chain, {1: fixed.chain.LEFT, 2: fixed.chain.RIGHT}[site], ["observation", "main", i]
    if name in ("transfer", "interlock"):
        inter = fixed.routes.interlock
        paths = fixed.routes.transfer.PATHS if name == "transfer" else {1: inter.FIRST, 2: inter.SECOND, 3: inter.THIRD}
        return fixed.routes, paths[site], ["observation", name, "main", i]
    if name == "relay":
        relay = pairs.census.relay
        return relay, {1: relay.FROM, 2: relay.TO}[site], ["observation", "main", i]
    if name == "jaruga-18-19":
        return fixed.jaruga, fixed.jaruga.PATHS[site], ["observations", "route", i]
    if name.startswith(("route-", "garuna-")):
        source = fixed.quartet if name.startswith("route-") else fixed.garuna
        return source, source.PATHS[site], ["observations", "routes", name.split("-", 1)[1], i]
    if name == recovery.poru.NAME:
        source = recovery.poru.source
        return source, source.GIVE[n], ["observations", str(n), ("preloaded", "independent")[i]]
    require(name in recovery.supplied.names(), "unknown supplied profile")
    source = recovery.supplied.SCRIPTS[n][0]
    return recovery.supplied, source.PATHS[site], ["trials", name, "complete", i, "result"]


def _actor(state, slots):
    require(tuple(v for _, v in slots) == state.ids, "lost physical slot order")
    return [list(map(list, slots)), list(state.now), list(state.end), state.level, state.field17]


def _contact(docs, trace, n, i, blob):
    step = trace.steps[i]
    source, script, path = _address(trace.name, n, i, step.site)
    require(source.BLOB == blob, "foreign contact receipt")
    if blob not in docs:
        docs[blob] = _load(source.NAME, blob)
    row = docs[blob]
    for key in path:
        row = row[key]
    require(row["stop"] == "return" and _same(row["post"], _actor(step.after, step.post_slots))
            and _same(row["headers"], list(map(list, step.headers)))
            and _same(row["replies"], list(step.replies)), "different contact or result")
    return dict(source=source.NAME, blob=blob, position=path, script=script,
                selected=row["selected"][0], trace=digest(row)), row


def _comparison(opening, delivery, before, raw):
    require(_same(delivery["selected"], [opening["ordinal"], opening["group"]])
            and delivery["script"] == opening["script"]
            and _same([0, *raw["headers"][0]], opening["header"]) and opening["field30"] is None,
            "different delivery selection or controlled field")
    differences = [k for k, a, b in zip(openings.FIELDS, [*before, None],
                                         [*opening["before"], opening["field30"]], strict=True) if not _same(a, b)]
    if opening["status"] == "opening_only":
        require(not opening["witnesses"] and differences, "unexpected exact pending input")
        return differences, None
    witness, = opening["witnesses"]
    require(witness["stop"] == "return" and "post" in witness, "expected a returned witness")
    same_source = all(_same(delivery[k], witness[k]) for k in ("source", "blob", "position"))
    same_trace = delivery["trace"] == witness["trace"]
    same_post = _same(raw["post"], witness["post"])
    require(not same_source or (same_trace and not differences), "changed input at the same address")
    return differences, dict(position=witness["position"], source=witness["source"], blob=witness["blob"],
                             same_address=same_source, same_trace=same_trace, same_post=same_post)


def _endpoint(docs, trace, n, start, end, blob, pair, opening):
    pairs._window(n, trace, start, end)
    request, _ = _contact(docs, trace, n, start, blob)
    previous, prior = _contact(docs, trace, n, end-1, blob)
    delivery, raw = _contact(docs, trace, n, end, blob)
    step = trace.steps[end]
    before = _actor(step.before, step.slots)
    require(_same(prior["post"], before) and n in step.before.now and n not in step.before.end,
            "handoff differs from preceding contact")
    require(request["script"] == pair["request"]["script"]
            and _same(request["selected"][0], pair["request"]["ordinal"]),
            "unrelated issuing section")
    differences, witness = _comparison(opening, delivery, before, raw)
    return dict(profile=trace.name, start=start, end=end, request=request, preceding=previous,
                delivery=delivery, before=before, differences=differences, witness=witness)


def _held():
    # Reuse the read-only boundary checks without running the disk-recovery lab.
    held = status.held.report()["entries"]
    teams = status.teams.report()["entries"]
    source = status.carried
    services = source._verify(_load(source.NAME, source.BLOB))["trials"]
    for row in held:
        n = row["number"]
        if n == 38:
            yield n, "flag_conflict", status._conflict(row)
        elif n in status.teams.CASES:
            cases = [r for r in teams if r["number"] == n]
            yield n, "service_stops", status._team_trials(row, cases)
        else:
            yield n, "service_stops", status._service_trials(row, services)


def _owners():
    groups = fixed.sites._groups(frozen_catalogue()["source_event_blocks"])
    windows = defaultdict(list)
    rows = openings.report()["entries"]
    openings._validate(rows)
    for row in rows:
        windows[row["number"]].append(row)
    owners, by_number = {}, {}
    for n, (ask, accept) in groups.items():
        def point(block):
            return dict(script=block["script_path"], ordinal=block["script_block_ordinal"],
                        section=block[status.held.base.SECTION])

        pair = dict(number=n, request=point(ask), accept=point(accept))
        owners[n] = pair
        if n in status.teams.CASES:
            require(not windows[n], "roster-only group acquired an array index")
            continue
        opening, = windows[n]
        require(all(_same(opening[k], v) for k, v in pair["accept"].items()), "unrelated opening")
        by_number[n] = opening
        pair.update(opening_index=opening["index"], opening_status=opening["status"])
    require(len(owners) == 28 and len(by_number) == 25, "changed unique pairs")
    return owners, by_number


def _summary(owners):
    classes = Counter(r["status"] for r in owners.values())
    cases = [e for r in owners.values() for e in r.get("endpoints", [])]
    exact = [n for n, r in owners.items() if any(not e["differences"] for e in r.get("endpoints", []))]
    witnesses = [e for e in cases if e["witness"]]
    require(classes == dict(same_sequence=16, materials_preloaded=4, service_stops=7, flag_conflict=1)
            and len(cases) == 30 and len(witnesses) == 8 and sorted(exact) == [1, 3, 40, 41],
            "changed pair comparison scope")
    return dict(pairs=len(owners), classes=dict(classes), delivery_endpoints=len(cases),
                profiles=len({e["profile"] for e in cases}),
                distinct_inputs=len({serialize([e["delivery"]["script"], e["delivery"]["selected"], e["before"]])
                                     for e in cases}),
                matching_inputs=sum(not e["differences"] for e in cases), matching_numbers=sorted(exact),
                same_source_positions=sum(e["witness"]["same_address"] for e in witnesses),
                other_input_same_post=sum(bool(e["differences"]) and e["witness"]["same_post"] for e in witnesses),
                different_inputs=sum(bool(e["differences"]) for e in cases),
                opening_only_comparisons=len(cases)-len(witnesses),
                differing_fields=dict(Counter(k for e in cases for k in e["differences"])),
                new_replies=0, service_returns=0)


@cache
def _archive():
    owners, by_number = _owners()
    docs = {}
    for name, blob, links, kind in _traces():
        # These are the same immutable steps used by recovery._plan.
        source, = (module for module in recovery.SOURCES if name in module.names())
        trace = Trace(name, source.route(name))
        for n, start, end in links:
            pair = owners[n]
            opening = by_number[n]
            require(pair.setdefault("status", kind) == kind, "mixed profile classes")
            pair["opening_before"] = opening["before"]
            result = _endpoint(docs, trace, n, start, end, blob, pair, opening)
            pair.setdefault("endpoints", []).append(result)
    for n, kind, boundary in _held():
        require("status" not in owners[n] and (n not in by_number or by_number[n]["status"] == "service_stop"),
                "held pair promoted to a returned profile")
        owners[n].update(status=kind, boundary=boundary)
    result = dict(schema="stoneage.quest.request-pair-inputs.r1", summary=_summary(owners),
                  entries=[owners[n] for n in sorted(owners)], openings_sha256=openings.ROWS_SHA256,
                  limits=dict(comparison_adds_witness=False, materials_earned=False, actual_travel=False,
                              transfer=False, conflict_repaired=False, player_write=False, gameplay_enabled=False))
    result["sha256"] = digest(result)
    return serialize(result)


def report():
    return json.loads(_archive())


def verify(document):
    require(_same(document, report()), "changed pair input comparison")
    return document


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else
                    {k: data[k] for k in ("schema", "summary", "sha256")}))
