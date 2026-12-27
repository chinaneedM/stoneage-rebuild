"""Reconcile missing request-to-end intervals without splicing different trials.

A take, an independent reply and a continuous interval are separate facts.
Compare the last available inputs even when they coincide. A stopped service
never has a successor here. No carrier, saves or original client are needed.
"""
import argparse
from collections import Counter, defaultdict
from functools import cache
import json

from tools import stoneage_quest_request_delivery_revisits as revisits
from tools import stoneage_quest_request_event21_boundary as boundary
from tools import stoneage_quest_request_material_history as history
from tools import stoneage_quest_request_multiple_status as multiple
from tools import stoneage_quest_request_opening_outcomes as outcomes
from tools import stoneage_quest_request_pet_stops as pets
from tools import stoneage_quest_request_reply_variants as variants
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "0ba2d8022ae91f09fdceb2b8c8fd1adcabf5ec8a660ac80086cc6f622f64edd5"


def _take(n, path, before, row, source, position, *, next_input=None):
    """Require a fresh take, not merely an active flag at the end of a page."""
    ordinal, group = row["selected"][0]
    post = row["post"]
    replies = row["replies"]
    writes = [[i, op] for i, ops in row["changes"] for op in ops if op[0] == "take"]
    require(type(ordinal) is int and _same(group, 1) and row["stop"] == "return"
            and n not in before[1] + before[2] and _same(post[1], sorted([*before[1], n]))
            and _same(post[2:], before[2:]) and (_same(replies, [4, 1]) or _same(replies, [32, 4, 1]))
            and _same(writes, [[len(replies)-1, ["take", n]]])
            and _same(row["selected"][len(replies)-1], [ordinal, group]), "unverified request transition")
    last = post if next_input is None else next_input
    require(n in last[1] and n not in last[2], "different final activity")
    return dict(key=[path, ordinal], source=source, position=position, trace=digest(row), field30=None,
                before=before, replies=replies, after_take=post, comparison_state=last)


def _six(pet):
    source = multiple.sections.branches
    data = source.load_report()["observations"]
    six = data["6"]
    ask, grant = six["route"]
    require(_same(grant["post"], six["offers"]["2"]["post"])
            and six["offers"]["2"]["declined_header"] is None, "different early offer")
    yield _take(6, source.PATHS[61], _post(Start()), ask, source.NAME,
                ["observations", "6", "route", 0], next_input=grant["post"])
    follow = pets.follow.report()
    rows = follow["observations"]
    require(_same(rows["6"]["post"], pet["six"]["accepted"])
            and _same(rows["grant"]["post"], pet["six"]["carried"])
            and follow["offer"][-1][3] == outcomes.service.PET, "different carried stop")
    # This second source is a pinned expectation, not another receipt file.
    yield _take(6, source.PATHS[61], _post(pets.follow.prior.first.STATES[-1]), rows["6"], pets.follow.__name__,
                ["observations", "6"], next_input=rows["grant"]["post"])

    # Compare at the contact immediately after taking 6. In the two
    # six-first trials the next script belongs to 2, not to a 6 ending.
    for label, trial in sorted(data["cross"].items()):
        field, first = map(int, label.split("-"))
        i = 0 if first == 6 else 2
        rows, order = trial["rows"], trial["order"]
        require(_same(order[i:i+2], [61, 62]) and rows[i+1]["stop"] == "return"
                and (i == 0 or rows[i-1]["stop"] == "return"), "different crossover order")
        before = rows[i-1]["post"] if i else _post(Start())
        sample = _take(6, source.PATHS[61], before, rows[i], source.NAME,
                       ["observations", "cross", label, "rows", i], next_input=rows[i+1]["post"])
        following = None
        if i == 0:
            require(order[2] in (21, 22) and ["take", 2] in multiple._ops(rows[2]),
                    "unverified branch after taking 6")
            following = dict(script=source.PATHS[order[2]], index=2, trace=digest(rows[2]))
        # The direction encoded by the label belongs only to the two
        # event 2 contacts. Compare the input at the actual grant site.
        yield dict(sample, field30=source.field30_for_site(order[i+1], field),
                   event2_field30=field, following=following, last_post=rows[-1]["post"])


def _divergent():
    source = multiple.sections.split
    rows = source.load_report()["observations"]
    event = boundary.report()
    early = event["routes"]["initial"]
    stop = early[-1]
    require("post" not in stop and "selected" not in stop and stop["stop"] == outcomes.service.RANDOM
            and event["independent"]["event"] == 22 and _same(stop["before"], event["independent"]["before"]),
            "random stop cannot inherit a selection")
    paths = {"initial": early}
    cases = ("request27", "zero27", "exchange27", "exchange_both")
    paths.update({r["case"]: r["steps"] for r in history.report()["histories"]
                  if r["source"] == source.NAME and r["case"] in cases})
    for case in ("initial", *cases):
        steps = paths[case]
        n, i = (21, 4) if case == "initial" else (27, 0)
        take = steps[i]
        require(_same(take["position"], ["observations", case, i])
                and digest(rows[case][i]) == take["trace"]
                and _same(take["post"], steps[i+1]["before"]), "different request history")
        yield n, _take(n, take["script"], take["before"], rows[case][i], source.NAME, take["position"],
                       next_input=steps[i+1]["post"])


def _stations(station_pairs):
    station = multiple.sections.stations
    observations = station.load_report()["observations"]
    chain = observations["chain"]
    path = station.PATHS[24]
    yield _take(31, path, chain[6]["post"], chain[7], station.NAME, ["observations", "chain", 7])
    for tag, site, actor, _ in station.controls():
        if tag == "replace":
            require(site == 24, "different replacement station")
            yield _take(31, path, _post(actor), observations["controls"][tag], station.NAME,
                        ["observations", "controls", tag])
    rows = revisits.report()["entries"]
    for ref in station_pairs:
        pair = rows[ref["index"]]
        again = pair["again"]
        require(pair["script"] == path and pair["key"] == ref["case"]
                and _same([digest(pair[k]) for k in ("first", "again")], [ref["first"], ref["again"]]),
                "different station pair")
        if ref["insertion_step"] is None:
            require(not again["changes"] and not again["post"][1], "review full-bag follow-up")
            continue
        # Addresses refer to the checked projection. The receipt contains pair hashes.
        yield _take(31, path, pair["first"]["post"], again, revisits.__name__,
                    ["entries", ref["index"], "again"])


def _requests(pet, station_pairs):
    grouped = defaultdict(list)
    for sample in _six(pet):
        grouped[6, *sample["key"]].append(sample)
    for n, sample in _divergent():
        grouped[n, *sample["key"]].append(sample)
    for sample in _stations(station_pairs):
        grouped[31, *sample["key"]].append(sample)
    return grouped


def _opening(n, terminal, by_key):
    key = (n, *terminal["key"])
    matches = by_key.get(key, [])
    require(len(matches) == 1, "missing or ambiguous opening")
    row, = matches
    require(_same([row["number"], row["script"], row["ordinal"]], list(key))
            and row["section"] == terminal["section"] and n in terminal["flags"]
            and _same([row["group"], row["header"], row["field30"]], [1, [0, 12, 235], None]),
            "different terminal opening")
    return row


def _independent(row, calls):
    if row["status"] == "opening_only":
        require(not row["witnesses"], "unexpected new reply")
        return None
    require(len(row["witnesses"]) == 1, "review independent evidence")
    ref, = row["witnesses"]
    require(ref["status"] == row["status"] and _same(ref["replies"], [4, 1]), "different confirmation")
    if row["status"] == "service_stop":
        caller = calls.get((row["script"], row["ordinal"]))
        require(caller and _same([caller[k] for k in ("number", "section", "group", "before", "stop")],
                                 [row["number"], row["section"], 1, row["before"], outcomes.service.PET])
                and _same(ref["position"], ["trials", caller["index"]])
                and ref["blob"] == outcomes.service.BLOB and ref["source"] == outcomes.service.NAME
                and ref["stop"] == caller["stop"] and "post" not in ref, "different service owner or return")
    else:
        require(row["status"] == "changed" and row["number"] == 4 and ref["stop"] == "return"
                and ref["blob"] == outcomes.sequence.BLOB and ref["source"] == outcomes.sequence.NAME
                and _same(ref["position"], ["observation", "entrance", "chains", "relay_first", 0])
                and _same(row["before"], [[], [], [], 30, 20])
                and _same(ref["post"], [[], [], [4], 30, 20]), "not the independent first contact")
    return ref


def _delta(actual, target, fields):
    return [key for key, a, b in zip(fields, actual, target, strict=True) if not _same(a, b)]


def _near(row, gaps, comparisons):
    if row["status"] != "opening_only":
        return [], 0
    i = row["index"]
    gap = gaps[i]
    require(all(_same(gap[k], row[k]) for k in ("number", "section", "group", "before", "field30")),
            "mismatched pending index")
    match = comparisons.get(i)
    if not match:
        require(not gap["comparisons"] and gap["other_selections"], "missing same-script review")
        return [], len(gap["other_selections"])
    target = [*row["before"], row["field30"]]
    require(_same(target, match["target_before"]) and match["section"] == row["section"],
            "different comparison target")
    records = []
    for c in match["positions"]:
        changed = _delta(c["before"], target, outcomes.FIELDS)
        require(changed and c["category"] == "ordinary", "review new matching reply")
        records.append(dict(differences=changed, **{k: c[k] for k in
                            ("source", "blob", "position", "trace", "before", "post")}))
    return records, 0


def _missing(owner):
    n = owner["number"]
    asks = owner["requests"]
    ends = [t["key"] for t in owner["accepts"] if n in t["flags"]]
    for w in owner["windows"]:
        require(any(_same(w["request"], k) for k in asks) and any(_same(w["accept"], k) for k in ends)
                and any(_same(n, v) for v in w["completed_flags"]), "foreign interval or intermediate section")
    requests = [k for k in owner["requests"] if not any(_same(k, w["request"]) for w in owner["windows"])]
    terminals = [t for t in owner["accepts"] if n in t["flags"]
                 and not any(_same(t["key"], w["accept"]) for w in owner["windows"])]
    return requests, terminals


def _audit():
    multi, pet = multiple.report(), pets.report()
    calls = {(c["script"], c["ordinal"]): c for c in pet["calls"]}
    require(len(calls) == len(pet["calls"]), "ambiguous pet trial")
    station_pairs = outcomes.station.handoff()["pairs"]
    source = _requests(pet, station_pairs)
    blocks = {multiple._key(b): b for b in frozen_catalogue()["source_event_blocks"]}
    openings = defaultdict(list)
    for row in outcomes.report()["entries"]:
        openings[row["number"], row["script"], row["ordinal"]].append(row)
    gaps = {e["index"]: e for e in variants.gaps.report()["entries"]}
    comparisons = {e["index"]: e for e in variants.report()["entries"]}
    for owner in multi["entries"]:
        n = owner["number"]
        missing, terminals = _missing(owner)
        if not (missing or terminals):
            continue
        requests, ends = [], []
        for key in missing:
            block = blocks[tuple(key)]
            samples = source.pop((n, *key), None)
            require(samples and block["event_number"] == n and block["raw_type"] == "REQUEST",
                    "missing request proof")
            requests.append(dict(key=key, section=block[multiple.SECTION], samples=samples))
        for terminal in terminals:
            row = _opening(n, terminal, openings)
            witness = _independent(row, calls)
            near, others = _near(row, gaps, comparisons)
            # Each cell is a comparison, never an edge in a route. Even an
            # empty difference list cannot bridge independent provenance.
            cells = []
            for i, request in enumerate(requests):
                for j, sample in enumerate(request["samples"]):
                    delta = _delta([*sample["comparison_state"], sample["field30"]],
                                   [*row["before"], row["field30"]], outcomes.FIELDS)
                    cells.append(dict(request=i, sample=j, differences=delta))
            ends.append(dict(key=terminal["key"], section=terminal["section"], index=row["index"],
                             flags=terminal["flags"], before=row["before"], status=row["status"],
                             witness=witness, near=near, other_selections=others, comparisons=cells))
        result = dict(number=n, requests=requests, terminals=ends, covered_intervals=owner["windows"])
        if n == 6:
            result["boundary"] = dict(early="decline", carried=outcomes.service.PET,
                                      carried_input=pet["six"]["carried"], service_return=False)
        elif n == 21:
            event = boundary.report()
            result["boundary"] = dict(stop=event["routes"]["initial"][-1],
                                      independent=event["independent"])
        elif n == 27:
            result["boundary"] = history.report(item=2533)["item_balance"]
        elif n == 31:
            result["boundary"] = dict(declines=owner["boundary"]["declined"], service_return=False,
                                      excluded_full=station_pairs[-1]["case"])
        yield result
    require(not source, "request evidence outside missing sections")


def _summary(rows):
    requests = [r for e in rows for r in e["requests"]]
    ends = [t for e in rows for t in e["terminals"]]
    cells = [c for t in ends for c in t["comparisons"]]
    return dict(numbers=len(rows), request_numbers=sum(bool(e["requests"]) for e in rows),
                requests=len(requests), request_samples=sum(len(r["samples"]) for r in requests),
                terminals=len(ends), independent=dict(Counter(t["status"] for t in ends)),
                other_intervals=sum(len(e["covered_intervals"]) for e in rows),
                comparisons=len(cells), equal_inputs=sum(not c["differences"] for c in cells),
                only_field30=sum(c["differences"] == ["field30"] for c in cells),
                nearby_replies=sum(len(t["near"]) for t in ends))


@cache
def _public():
    rows = list(_audit())
    fingerprint = digest(rows)
    require(fingerprint == ROWS_SHA256, "changed endpoint evidence")
    modules = multiple.sections
    sources = {m.NAME: m.BLOB for m in (modules.branches, modules.split, modules.stations,
                                       outcomes.service, outcomes.sequence, revisits)}
    return serialize(dict(schema="stoneage.quest.request-multiple-gaps.r1", entries=rows,
                          sha256=fingerprint, summary=_summary(rows), catalogue=modules.CATALOGUE_BLOB,
                          sources=sources, expected_followup=pets.follow.TRACE,
                          openings_sha256=outcomes.ROWS_SHA256, variants_sha256=variants.ROWS_SHA256,
                          limits=dict(independent_inputs_joined=False, service_return=False,
                                      new_intervals=False, player_write=False)))


def report(*, number=None):
    doc = json.loads(_public())
    if number is None:
        return doc
    rows = [e for e in doc["entries"] if _same(number, e["number"])]
    require(rows, "no such number with missing intervals")
    doc.update(entries=rows, scope_sha256=doc["sha256"], sha256=digest(rows), summary=_summary(rows))
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--number", type=int)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    try:
        result = report(number=args.number)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.details or args.number is not None else result["summary"]))
