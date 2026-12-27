"""Bind observed random-service prefixes to their actual section, input and history."""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_flag_71 as flag
from tools import stoneage_quest_request_keyword_forks as forks
from tools import stoneage_quest_request_service_variants_lab as variants
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

OWNER = variants.OWNER
service = variants.base


def _prefix(source, *, carried=None):
    """Only the final reply may have an inventory effect. The outer call is pending."""
    if carried is not None:
        # The 71 traces vary by their actual preceding steps. Only their
        # observed boundary fields can replace those of the base decision.
        routes = _load(flag.NAME, flag.BLOB)["routes"]
        require(carried in routes and service._key(source) == (flag.C, 3, 1), "unknown carried input")
        expected = dict(service.verified_row(source), **routes[carried]["boundary"])
        require(_same(source, expected), "different carried service evidence")
    elif "control" in source:
        variants.check_observation(source)
    else:
        service.check_observation(source)
    scans = source["scans"]
    decline, = [i for i, scan in enumerate(scans) if scan[0] == 8]
    require(0 < decline < len(scans)-2 and scans[decline-1][3] == service.OFFER
            and scans[decline] == [8, [], {}, None, "return", [], [], []]
            and scans[decline+1][0] == 4 and scans[-2][3] == service.FINAL
            and all(s[4] == "return" and not any(s[5:]) for s in scans[:-1]),
            "changed offer or pre-confirmation effects")
    reply, checks, results, header, stop, ops, cleared, retired = scans[-1]
    require(reply == 1 and header is None and stop == service.RANDOM
            and "AcceptDel" not in results and results.get("EventFile") == [source["group"]]
            and [checks[-1], results["ExChangeManEventCheck"][-1]] ==
            [source["ordinal"], source["group"]], "wrong confirmed service owner")
    called = "EventDelItem" in results
    require((not called or results["EventDelItem"] == [1]) and (called or not cleared)
            and ops == [["remove"]] * len(cleared) and retired == [1000+s for s in cleared],
            "unsupported debit prefix")
    return cleared, called, digest([scans, source["reads_sha256"]])


def _record(kind, control, source, cleared, called, observation, **history):
    before = source["before"]
    physical = [slot for slot, _ in before[0]]
    require(physical == sorted(set(physical)) and len(set(cleared)) == len(cleared)
            and set(cleared) <= set(physical), "missing or duplicate physical slot")
    remaining = [pair for pair in before[0] if pair[0] not in cleared]
    return dict(kind=kind, control=control, **{k: source[k] for k in OWNER},
                before=before, cleared=cleared, debit_called=called, remaining=remaining,
                stop=service.RANDOM, observation_sha256=observation, **history)


def _observations():
    _, rows = service.collect()
    baselines = [r for r in rows if r["stop"] == service.RANDOM]
    for r in baselines:
        require(r["service"] == "GetRandItem" and r["status"] == "service_stop"
                and not r["roster"], "unexpected baseline")
        yield _record("baseline", r["source"], r, *_prefix(r))
    for _, raw in variants._plans().values():
        r = json.loads(raw)
        row = _record("variant", r["control"], r, *_prefix(r))
        require(row["cleared"] == r["cleared"] and row["remaining"] == r["observed_remaining"]
                and row["observation_sha256"] == r["scan_sha256"], "variant differs")
        yield row

    _, edges, classified = forks._verified()
    for edge, trial in zip(edges, classified, strict=True):
        if edge["status"] != "random_stop":
            require(edge["status"] == "debit_only" and edge["completed_callback"], "unknown fork")
            continue
        require(all(edge[k] == trial[k] for k in (*OWNER, "before", "cleared", "stop"))
                and trial["selected"] == [edge["ordinal"], edge["group"]]
                and not edge["completed_callback"] and trial["stop"] == service.RANDOM
                and trial["outer"] is None and trial["grant"] is None and trial["debit"] == 1
                and not trial["credit"] and not trial["inserted"] and trial["ops"] == [["remove"]]
                and trial["cleared"] == [5], "unverified fork prefix")
        row = _record("fork", "keyword", edge, edge["cleared"], True, edge["observation_sha256"],
                      start=edge["start"], step=edge["step"])
        require(row["remaining"] == edge["observed_slots"]
                and trial["post"] == [row["remaining"], *row["before"][1:]], "changed fork draft")
        yield row

    control, = [r for r in baselines if (r["script"], r["ordinal"], r["group"]) == (flag.C, 3, 1)]
    for tag, route in flag.collect()["routes"].items():
        boundary = route["boundary"]
        require(route["rows"][-1]["post"] == boundary["before"]
                and all(control[k] == boundary[k] for k in ("scans", "reads_sha256")),
                "wrong 71 continuation")
        r = dict(control, **boundary)
        yield _record("carried", tag, r, *_prefix(r, carried=tag), history_sha256=digest(route["rows"]))


def identity(row):
    return tuple(row[k] for k in OWNER) + (serialize(row["before"]),)


@cache
def _records():
    records, seen = {}, {}
    for row in _observations():
        key = digest(row)
        require(key not in records, "duplicate source")
        records[key] = serialize(row)
        token = identity(row)
        evidence = serialize([row[k] for k in ("debit_called", "cleared", "remaining", "observation_sha256")])
        require(seen.setdefault(token, evidence) == evidence, "same input has inconsistent evidence")
    require(len(records) == 232 and len(seen) == 226, "incomplete random-service inputs")
    return MappingProxyType(records)


def cases():
    return {key: json.loads(raw) for key, raw in _records().items()}


def summary():
    rows = list(cases().values())
    unique = {identity(r): r for r in rows}
    return dict(sources=dict(Counter(r["kind"] for r in rows)),
                sections=len({k[:2] for k in unique}), groups=len({k[:3] for k in unique}),
                inputs=len(unique), cleared_inputs=sum(bool(r["cleared"]) for r in unique.values()),
                slots=sum(len(r["cleared"]) for r in unique.values()),
                returned_without_clear=sum(r["debit_called"] and not r["cleared"] for r in unique.values()),
                no_debit=sum(not r["debit_called"] for r in unique.values()))


if __name__ == "__main__":
    print(serialize(summary()))
