"""Compare the 28/31 ACCEPT opening inputs with recorded replies, by physical slot.

An equal input is a comparison, not evidence that one observation followed
another. Only the original station chain carries its state to the next row.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_accept_openings as openings
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest
from tools.stoneage_quest_request_relay import serialize

ROWS_SHA256 = "e49bf5aec9c90941b80278bb463206dbaacffa169f5304bfbe3d107931309b6b"


def _windows(doc):
    table = openings._targets(openings.index.collect()[1])
    refs = {(site, i): (n, sha) for site, i, n, kind, *_, sha in doc["sections"] if kind == "ACCEPT"}
    observed = openings.collect()
    vectors = openings._vectors(table, observed["inputs"])
    for index, ((path, i, j, state), scan) in enumerate(zip(vectors, observed["openings"], strict=True)):
        if path not in stations.PATHS:
            continue
        site = stations.PATHS.index(path)
        target = table[path, i]
        require(refs[site, i] == (target["number"], target["section"])
                and _same(scan[:2], [[i, j], service.OFFER]) and j == 1, "station opening owner")
        yield dict(index=index, number=target["number"], site=site, point=doc["points"][site][1:4],
                   script=path, ordinal=i, group=j, section=target["section"], before=_post(state),
                   witnesses=[])


def _station_rows(doc):
    data = doc["observations"]
    for pos, (site, i, ids, item, slot, fingerprint) in enumerate(data["matrix"]):
        before = _post(Start(tuple(ids), (28,), level=31))
        # Decode the pinned matrix only. An unnumbered section has no grant to project.
        if item is None:
            require((site, i) == (21, 2) and slot is None, "unexpected unconfirmed station")
            row = stations._declined(i, before)
        else:
            row = stations._accept(i, tuple(ids), item)
            require(_same(row["inserted"], [slot]), "different matrix slot")
        require(digest(row) == fingerprint, "different station observation")
        yield "matrix", pos, site, before, row

    before = _post(Start(level=31))
    for pos, (site, row) in enumerate(zip(doc["order"], data["chain"], strict=True)):
        if row["headers"][0] == [12, 235]:
            yield "chain", pos, site, before, row
        before = row["post"]
    # Five independent choices from the same final carried inventory.
    for pos, (site, row) in enumerate(zip(doc["offer_sites"], data["offers"], strict=True)):
        yield "offers", pos, site, before, row
    for tag, site, actor, _ in stations.controls():
        row = data["controls"][tag]
        if row["headers"][:1] == [[12, 235]]:
            yield "controls", tag, site, _post(actor), row


def _returned(site, before, row):
    selected = row["selected"][0]
    require(row["stop"] == "return" and not row["cleared"] and _same(selected, [selected[0], 1])
            and type(selected[0]) is int, "unreturned station or debit")
    if _same(row["replies"], [8]):
        require(_same(row, stations._declined(selected[0], before)), "changed station refusal")
        return "declined"
    require(1 <= site <= 24 and 0 <= selected[0] <= 2 and _same(before[1:], [[28], [], 31, 20]),
            "unobserved station confirmation")
    _, kind, _, _, item, _ = list(stations._rules(site))[selected[0]]
    notice = not row["requested"]
    require(_same(row["replies"], [4, 1]+([1] if notice else []))
            and _same(row["headers"], [[12, 235], [1, 430]]+([[1, 231]] if notice else []))
            and _same(row["selected"], [selected]*3+([None] if notice else [])),
            "wrong station confirmation")
    # Preserve any existing slots, including the materials at the final handoff.
    require(kind == "ACCEPT" and item is not None and _same(row["requested"], [] if notice else [item])
            and (not notice or (site, selected[0], len(before[0])) == (5, 2, 15)), "wrong station request")
    empty = next((s for s in range(5, 20) if s not in dict(before[0])), None)
    added = []
    if row["inserted"]:
        require(not notice and empty is not None and _same(row["inserted"], [empty]), "wrong station grant")
        added.append([empty, item])
    tail = [[], [28], 31, 20] if site == 24 else before[1:]
    require(_same(row["post"], [before[0]+added, *tail]), "unexplained station inventory or flag")
    if added:
        return "returned"
    return "missing_item" if row["requested"] else "no_request"


def _stop(entry, row, *, position=None):
    # The response 8 is an independent fork of the offer. The confirmation
    # uses 4 then 1 and never receives a result from the service.
    service.check_observation(row, position=position)
    scans = row["scans"]
    require(_same([row["script"], row["ordinal"], row["group"], row["section"], row["before"]],
                  [entry["script"], entry["ordinal"], entry["group"], entry["section"], entry["before"]])
            and entry["number"] == 31 and _same([s[0] for s in scans], [None, 8, 4, 1])
            and _same([s[3] for s in scans], [service.OFFER, None, service.FINAL, None])
            and row["stop"] == scans[-1][4] == service.PET and row["debit"] == "not_entered"
            and _same(scans[-1][5:], [[], [], []]) and "post" not in row, "different station service")


def _key(path, selection, before):
    return serialize([path, selection, before])


def _compare(entries, observations, calls):
    by_input = {_key(e["script"], [e["ordinal"], e["group"]], e["before"]): e for e in entries}
    require(len(entries) == len(by_input) == 121, "duplicate or incomplete opening inputs")
    other = []
    for tag, pos, site, before, row in observations:
        path = stations.PATHS[site]
        selected = row["selected"][0]
        witness = dict(source=tag, position=pos, status=_returned(site, before, row), replies=row["replies"],
                       side_decline=row["decline"], requested=row["requested"], inserted=row["inserted"],
                       post=row["post"], trace=digest(row))
        entry = by_input.get(_key(path, selected, before))
        if entry is None:
            other.append(dict(site=site, script=path, selected=selected, before=before, **witness))
        else:
            entry["witnesses"].append(witness)
    for pos, row in enumerate(calls):
        if row["script"] not in stations.PATHS:
            continue
        key = _key(row["script"], [row["ordinal"], row["group"]], row["before"])
        require(key in by_input, "unmatched station service")
        entry = by_input[key]
        _stop(entry, row, position=pos)
        entry["witnesses"].append(dict(source="service", position=pos, status="service_stop",
                                       replies=[4, 1], side_decline=True, stop=row["stop"],
                                       debit=row["debit"], trace=digest(row)))
    for entry in entries:
        results = {w["status"] for w in entry["witnesses"]}
        # Faults at the terminal do not erase the normal return or prove it
        # occurred after a failure. Keep all three observations separate.
        require(results in (set(), {"declined"}, {"service_stop"}, {"returned"},
                            {"returned", "missing_item"}), "conflicting station outcomes")
        entry["status"] = next(iter(results - {"missing_item"}), "opening_only")
    return other


def _summary(entries, other):
    witnesses = [w for entry in entries for w in entry["witnesses"]]
    counts = Counter(e["status"] for e in entries)
    return dict(inputs=len(entries), sections=len({(e["site"], e["ordinal"]) for e in entries}),
                outcomes=dict(counts), matched_observations=len(witnesses),
                multiple=[e["index"] for e in entries if len(e["witnesses"]) > 1],
                failed_grants=sum(w["status"] == "missing_item" for w in witnesses),
                different_inputs=len(other))


def _validate(entries, other):
    summary = _summary(entries, other)
    fingerprint = digest([entries, other])
    require(fingerprint == ROWS_SHA256, "changed station witness or source position")
    require(summary == dict(inputs=121, sections=75,
                            outcomes=dict(opening_only=45, declined=1, service_stop=5, returned=70),
                            matched_observations=79, multiple=[82, 177], failed_grants=2, different_inputs=12),
            "changed station comparison scope")
    return summary


@cache
def _public():
    doc = stations.load_report()
    entries = list(_windows(doc))
    other = _compare(entries, _station_rows(doc), service.report()["entries"])
    summary = _validate(entries, other)
    return serialize(dict(schema="stoneage.quest.request-station-outcomes.r1",
                          sources=dict(openings=openings.BLOB, sections=openings.index.BLOB,
                                       stations=stations.BLOB, service=service.BLOB),
                          sha256=ROWS_SHA256, summary=summary, entries=entries, different_inputs=other,
                          limits=dict(inputs_joined=False, service_return=False, end31_confirmed=False,
                                      player_write=False, travel=False, gameplay_enabled=False)))


def report(*, site=None, index=None):
    """Use the original zero-based opening index, or the CREATE station number."""
    doc = json.loads(_public())
    if site is None and index is None:
        return doc
    require((site is None) != (index is None), "select one station or opening")
    field, value = ("site", site) if site is not None else ("index", index)
    entries = [e for e in doc["entries"] if _same(e[field], value)]
    require(entries, "unknown station or opening")
    other = [r for r in doc["different_inputs"] if r["site"] == site]
    doc["scope_summary"] = doc.pop("summary")
    doc["scope_sha256"] = doc["sha256"]
    doc["entries"], doc["different_inputs"] = entries, other
    doc["sha256"] = digest([entries, other])
    doc["summary"] = _summary(entries, other)
    return doc


def _origin(row):
    """A matching final bag cannot say which contact inserted the item."""
    first, again = row["first"], row["again"]
    bag = row["before"][0]
    require(not any(item == 2517 for _, item in bag), "preexisting station item")
    origin = None
    for step, contact in enumerate((first, again)):
        require(contact["stop"] == "return" and not contact["cleared"]
                and contact["requested"] in ([], [2517]), "different station contact")
        if contact["inserted"]:
            require(origin is None and _same(contact["inserted"], [10])
                    and _same(contact["requested"], [2517]) and len(bag) == 5, "different station slot")
            origin = step
            bag = [*bag, [10, 2517]]
        require(_same(contact["post"][0], bag), "unexplained station transfer")
    require(_same(first["post"][1:], [[], [28], 31, 20])
            and _same(again["post"][1:], [[31] if origin is not None else [], [28], 31, 20]),
            "missing or premature follow-up")
    return origin


def handoff():
    """Compare the four two-contact trials, one isolated replacement and five offer sites."""
    from tools import stoneage_quest_request_delivery_revisits as revisits

    station = report()
    offers = {r["site"]: r for r in station["different_inputs"] if r["source"] == "offers"}
    stops = {r["site"]: r for r in station["entries"] if r["number"] == 31}
    require(offers.keys() == stops.keys() == set(range(25, 30)), "incomplete station alternatives")
    fields = ("slots", "active", "completed", "level", "field17")

    def compare(after):
        rows = []
        for site, opening in sorted(stops.items()):
            offer = offers[site]
            witness, = opening["witnesses"]
            require(offer["script"] == opening["script"] and offer["replies"] == [8]
                    and offer["before"] == offer["post"] and witness["status"] == "service_stop",
                    "wrong station alternative")
            rows.append(dict(site=site, offer=offer["position"], trial=witness["position"],
                             same_decline_input=_same(after, offer["before"]),
                             confirmation_differences=[k for k, x, y in zip(fields, after, opening["before"],
                                                                             strict=True) if not _same(x, y)]))
        return rows

    pairs = []
    for index, row in enumerate(revisits.report()["entries"]):
        if row["event"] != 28:
            continue
        step = _origin(row)
        after = row["again"]["post"]
        pairs.append(dict(index=index, case=row["key"], outcome=row["outcome"], insertion_step=step,
                          first=digest(row["first"]), again=digest(row["again"]), after=after,
                          comparisons=compare(after)))
    require([(r["case"], r["insertion_step"]) for r in pairs] ==
            [("28-normal", 0), ("28-factory", 1), ("28-insert", 1), ("28-full", None)],
            "different insertion origin")
    replacement = stations.load_report()["observations"]["controls"]["replace"]
    isolated = dict(after=replacement["post"], comparisons=compare(replacement["post"]))
    for row in pairs:
        full = row["insertion_step"] is None
        require(all(c["same_decline_input"] == (not full) and c["confirmation_differences"] ==
                    (["slots", "active", "level"] if full else ["slots", "level"]) for c in row["comparisons"]),
                "station continuation changed")
    require(all(not c["same_decline_input"] and c["confirmation_differences"] == ["level"]
                for c in isolated["comparisons"]), "different isolated replacement")
    return dict(schema="stoneage.quest.request-station-handoff.r1",
                sources=dict(stations=stations.BLOB, service=service.BLOB, revisits=revisits.BLOB),
                pairs=pairs, isolated=isolated, limits=dict(trials_joined=False, completion_observed=False,
                                                           service_return=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--details", action="store_true")
    mode.add_argument("--handoff", action="store_true", help="compare station 28/31 item origins and subsequent inputs")
    mode.add_argument("--site", type=int, help="CREATE station (1 to 29)")
    mode.add_argument("--index", type=int, help="zero-based ACCEPT opening index")
    args = parser.parse_args()
    try:
        result = handoff() if args.handoff else report(site=args.site, index=args.index)
    except ValueError as error:
        parser.error(str(error))
    print(serialize(result if args.handoff or args.details or args.site is not None or args.index is not None
                    else result["summary"]))
