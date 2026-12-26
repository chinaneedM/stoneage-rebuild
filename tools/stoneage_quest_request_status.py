"""Look up the evidence boundary for every indexed REQUEST, without a game.

All 81 sections have a selection witness. Keep the 23 negative-ID sections
out of the 52-number index. Do not count a shared flag collision twice.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_multiple_status as multiple
from tools import stoneage_quest_request_pair_status as paired
from tools import stoneage_quest_request_section_coverage as sections
from tools import stoneage_quest_request_unpaired_status as unpaired
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_relay import serialize


@cache
def _sources():
    catalogue = sections.request_index()
    baseline = sections.report()
    negative = sections.anon.load_report()
    require(baseline["rows_sha256"] == sections.ROWS_SHA256, "different request sections")
    return serialize(dict(groups=catalogue["groups"], witnesses=baseline["rows"],
                          no_grant=negative["no_grant"], cleared=negative["cleared_debit"],
                          retained=negative["held_debit"],
                          results=dict(one_each=paired.report(), multiple=multiple.report(),
                                       no_same_number_accept=unpaired.report())))


def _rows(groups):
    cases = {}
    for kind, group in groups.items():
        require(group["catalogue"] == sections.CATALOGUE_BLOB and not any(group["limits"].values())
                and group["denominator"] == len(group["entries"]), "unsupported evidence scope")
        for row in group["entries"]:
            n = row["number"]
            require(type(n) is int and n > 0 and n not in cases
                    and n in group["classes"][row["status"]], "duplicate or misclassified number")
            cases[n] = (kind, row)
    return cases


def _join(data):
    cases = _rows(data["results"])
    assigned, anonymous = {}, []
    for p, i, n, kind, outcome, section, receipt in data["witnesses"]:
        row = dict(key=[p, i], section=section, receipt=receipt, selection=outcome)
        if n == -1:
            name = f"{p}#{i}"
            require(kind == "minus_one" and receipt == sections.anon.BLOB
                    and (outcome == "no_issue") == (name in data["no_grant"]), "wrong unnumbered input")
            row["debit"] = ("retained" if name in data["retained"] else
                            "cleared" if name in data["cleared"] else "none")
            anonymous.append(row)
        else:
            require((p, i) not in assigned and kind == cases[n][0], "wrong request owner")
            assigned[p, i] = (n, row)

    numbers, counts = [], Counter()
    for group in data["groups"]:
        n = group["event_number"]
        require(n in cases, "missing or duplicate review")
        kind, review = cases.pop(n)
        require(kind == group["status"], "different endpoint multiplicity")
        asks = []
        for key in group["request_keys"]:
            require(tuple(key) in assigned, "unobserved request")
            number, source = assigned.pop(tuple(key))
            require(number == n, "request assigned to wrong number")
            asks.append(source)
        endpoints = group["accept_keys"]
        if kind == "one_each":
            require(len(asks) == len(endpoints) == 1 and asks[0]["receipt"] == review["blob"],
                    "unbound one-to-one source")
        elif kind == "multiple":
            require(_same(group["request_keys"], review["requests"])
                    and _same(endpoints, [r["key"] for r in review["accepts"]]), "lost section")
            owners = {tuple(r["key"]): r["receipt"] for r in asks}
            require(all(owners[tuple(w["request"])] == w["blob"] for w in review["windows"]),
                    "mismatched trace origin")
        else:
            require(not endpoints and len(asks) == 1 and _same(asks[0]["key"], review["request"])
                    and asks[0]["section"] == review["request_section"], "foreign unpaired request")
        counts[kind] += 1
        numbers.append(dict(number=n, group=kind, status=review["status"],
                            requests=asks, same_number_accepts=endpoints, review=review))

    require(not assigned and not cases and counts == dict(one_each=28, multiple=13, no_same_number_accept=11)
            and sum(len(r["requests"]) for r in numbers) == 58
            and sum(len(r["same_number_accepts"]) for r in numbers) == 134,
            "unaccounted numbered sections")
    require(len(anonymous) == 23 and Counter(x["selection"] for x in anonymous) == dict(issued=18, no_issue=5)
            and Counter(x["debit"] for x in anonymous) == dict(none=16, retained=5, cleared=2),
            "unaccounted anonymous sections")
    # The reused 37/0 check is exactly the 38 conflict, not a sixth history.
    by_number = {r["number"]: r for r in numbers}
    writer, = by_number[37]["review"]["writers"]
    request, = by_number[38]["requests"]
    require([writer["path"], writer["ordinal"]] == request["key"]
            and writer["section_sha256"] == request["section"] and writer["overlap"] == [37]
            and by_number[38]["review"]["evidence"]["overlap"] == [37], "shared conflict mismatch")
    require(serialize(data) == _sources(), "changed receipt")
    return dict(schema="stoneage.quest.request-status.r1", catalogue=sections.CATALOGUE_BLOB,
                sections=81, numbered_sections=58, unique_numbers=len(numbers), groups=dict(counts),
                anonymous_sections=len(anonymous), status_by_group={k: v["classes"]
                    for k, v in data["results"].items()}, shared_conflict=[37, 38],
                limits=dict(complete_quests=False, all_routes=False, materials_obtained=False,
                            service_returns_inferred=False, gameplay_enabled=False, player_write=False),
                entries=numbers, anonymous=anonymous)


@cache
def _verified():
    return serialize(_join(json.loads(_sources())))


def report():
    return json.loads(_verified())


def lookup(number):
    require(type(number) is int, "expected integer event number")
    doc = report()
    for row in doc["entries"]:
        if row["number"] == number:
            return dict(catalogue=doc["catalogue"], limits=doc["limits"], **row)
    raise ValueError("no numbered REQUEST in the pinned catalogue")


def summary():
    doc = report()
    del doc["entries"], doc["anonymous"]
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group()
    select.add_argument("--details", action="store_true")
    select.add_argument("--number", type=int)
    args = parser.parse_args()
    if args.number is not None:
        try:
            result = lookup(args.number)
        except ValueError as exc:
            parser.error(str(exc))
    else:
        result = report() if args.details else summary()
    print(serialize(result))
