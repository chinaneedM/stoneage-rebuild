"""Isolated event 2 windows following event 1, with field 30 supplied separately.

Revisit and cancellation are independent forks. Only the first window is
inspected after delivery. No movement, character storage or CLEAN confirmation.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from tools import stoneage_quest_request_bidirectional_handoffs as hand
from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_first_alternatives as alternatives
from tools.stoneage_quest_exchange_audit import NPC, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_remaining import _selected
from tools.stoneage_quest_request_probe import Start, compact, digest, talk
from tools.stoneage_quest_request_relay import serialize

prior = alternatives.prior
PATHS = alternatives.TWO
OTHER = {21: 22, 22: 21}
MASK = {21: 2 | 4, 22: 1 | 8}
FAULTS = ("factory", "insert")
TRACE = "3af0ee165108868b4e9e59b1a8609e2b082525d9aafd79b951f3a21a6f2678b3"


def _measure_site(root, first, fresh):
    creation = "sainasu/event/event02.create"
    pin, = [(n, sha) for p, n, sha, *_ in read(NPC)["source_files"] if p == creation]
    checked(root, "data/npc/" + creation, pin)
    probe, scripts, initial, work = prior._finish(root, PATHS.values(), prior.first.load_report(),
                                                 branch.BranchProbe, {1, 2})
    last = OTHER[first]

    def fork(fields):
        return {} if fresh else deepcopy(fields)

    def contact(site, bag, fields, **kwargs):
        before = probe.state(bag)
        trace, post, carry = talk(probe, scripts[PATHS[site]], dict(bag), fork(fields), **kwargs)
        if trace["cancel"] is not None:
            cancelled = trace["cancel"]
            require(cancelled["response"] == 8 and cancelled["state"] == before and
                    not any(cancelled[k] for k in ("requested", "cleared", "inserted", "ops")),
                    "decline affected the actor")
        row = compact(trace)
        row["fields"] = [phase["fields"] for phase in trace["phases"]]
        return row, post, carry

    def revisit(bag, fields):
        rows = []
        for site in (first, last):
            before = probe.state(bag)
            phase, post, _ = probe.stage(scripts[PATHS[site]], dict(bag), fork(fields))
            require(phase["state"] == before and post == bag and
                    not any(phase[k] for k in ("ops", "cleared", "requested", "inserted")),
                    "revisit mutated inventory or actor")
            rows.append([site, _selected(phase), phase["header"], phase["stop"], phase["fields"]])
        return rows

    rows = []
    for value in branch.FIELD30:
        probe.field30 = value
        probe.start(prior.first.STATES[-1])
        ask, bag, fields = contact(first, initial, work, decline=bool(value & MASK[first]))
        row = dict(field30=value, origin=first, request=ask)
        rows.append(row)
        if not ask["headers"]:
            continue
        held, _, _ = contact(first, bag, fields, option=8)
        require(held["post"] == ask["post"] and not held["changes"], "same-site reply affected delivery")
        done, final, carry = contact(last, bag, fields, decline=True)
        row.update(keep=held, delivery=done, revisit=revisit(final, carry))
        # Return to precisely the accepted state for each independent control.
        active = Start((2427, hand.ITEM[first]), (2,), (1,))
        probe.start(active)
        require(probe.state(bag) == ask["post"], "invalid cancellation fork")
        row["cancel"] = contact(first, bag, fields, option=4)[0]
        faults = {}
        for fault in FAULTS:
            probe.start(prior.first.STATES[-1])
            failed = contact(first, initial, work, fault=fault)[0]
            probe.start(active)
            missed, remainder, after = contact(last, bag, fields, fault=fault)
            faults[fault] = dict(request=failed, delivery=missed, revisit=revisit(remainder, after))
        row["faults"] = faults
    return rows


def _repeat(group, active, cancel):
    next_state = Start((2427,), end=(1,), field17=19) if cancel else active
    return dict(selected=[[2, group], [2, group], None], headers=[[12, 232], [1, 231]],
                replies=[4 if cancel else 8, 1], decline=False, stop="return",
                fields=[[8, 30], [8, 17, 30] if cancel else [8, 30], []],
                changes=[[1, [["remove"], ["clear", 2], ["field17", 19]]]] if cancel else [],
                cleared=[6] if cancel else [], requested=[], inserted=[], post=branch._post(next_state))


def _revisit(site, group, reads):
    if group is not None:
        return [site, [0, group], [0, 12, 237], "return", [30]]
    return [site, [-1, -1], None, "_rand", [30] if reads else []]


def _case(value, first, group, other_group):
    if group is None:
        blocked = dict(selected=[[-1, -1]], headers=[], replies=[], decline=False, stop="_rand",
                       fields=[[8, 30]], changes=[], cleared=[], requested=[], inserted=[],
                       post=deepcopy(prior.POST))
        return dict(field30=value, origin=first, request=blocked)
    last = OTHER[first]
    issued, reward = hand.ITEM[first], hand.ITEM[last]
    active = Start((2427, issued), (2,), (1,))
    done = Start((2427, reward), end=(1, 2))
    missed = Start((2427,), end=(1, 2))

    def request(fault=None):
        result = hand._request(group, issued, prior.first.STATES[-1] if fault else active, 6, fault)
        return dict(result, fields=[[8, 30], [8, 30]] + ([] if fault else [[]]))

    def delivery(fault=None):
        result = hand._delivery(reward, missed if fault else done, [6], fault)
        return dict(result, fields=[[], [], []])

    # CLEAN at either station tests the opposite station's REQUEST bits
    # and the absence of the local item. It is never accepted here.
    def revisit(failed):
        return [_revisit(first, other_group, True), _revisit(last, group if failed else None, failed)]

    faults = {f: dict(request=request(f), delivery=delivery(f), revisit=revisit(True)) for f in FAULTS}
    return dict(field30=value, origin=first, request=request(), keep=_repeat(group, active, False),
                cancel=_repeat(group, active, True), delivery=delivery(), revisit=revisit(False), faults=faults)


def _expected():
    start = prior.first.load_report()
    require(start["observations"]["route"][-1]["post"] == prior.POST == branch._post(prior.first.STATES[-1]),
            "missing retained reward")
    evidence = branch.load_report()
    hand._sources(evidence)
    matrix = evidence["observations"]["2"]["matrix"]
    openings = [[v, site, *matrix[str(v)][i]] for v in branch.FIELD30 for i, site in enumerate(PATHS)]
    require(digest(openings) == alternatives.FIELD, "openings differ after event 1")
    groups = {(v, site): choice[1] if header else None for v, site, choice, header, *_ in openings}
    return [_case(v, site, groups[v, site], groups[v, OTHER[site]]) for site in PATHS for v in branch.FIELD30]


def _measure(root):
    # Each worker owns an isolated actor, including an independent event 1 run.
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as pool:
        calls = {(fresh, site): pool.submit(_measure_site, root, site, fresh)
                 for fresh in (False, True) for site in PATHS}
        return [[r for site in PATHS for r in calls[fresh, site].result()] for fresh in (False, True)]


def _check(expected, batches):
    require(digest(expected) == TRACE and len(batches) == 2 and all(digest(rows) == TRACE for rows in batches),
            "event 2 callback or restart mismatch")
    cases = batches[0]
    hits = [r for r in cases if "delivery" in r]
    dual = sorted({r["field30"] for r in hits if r["origin"] == 21} &
                  {r["field30"] for r in hits if r["origin"] == 22})
    faults = [f for r in hits for f in r["faults"].values()]
    summary = dict(openings=len(cases), selected=len(hits), dual_values=dual,
                   dual_deliveries=sum(r["field30"] in dual for r in hits),
                   declines=sum(r[k]["decline"] for r in hits for k in ("request", "delivery")),
                   cancellations=sum(r["cancel"]["cleared"] == [6] for r in hits),
                   success_clean_offers=sum(bool(v[2]) for r in hits for v in r["revisit"]),
                   request_failures=sum(f["request"]["post"] == prior.POST for f in faults),
                   ended_without_return_item=sum(f["delivery"]["post"] == [[[5, 2427]], [], [1, 2], 1, 20]
                                                 for f in faults),
                   failure_clean_offers=sum(bool(v[2]) for f in faults for v in f["revisit"]))
    return dict(summary=summary, cases=cases)


def report(root=None):
    expected = _expected()
    batches = _measure(Path(root).resolve()) if root is not None else [expected, expected]
    return dict(schema="stoneage.quest.request-two-windows.r1", carrier_sha256=prior.first.CARRIER,
                first_blob=prior.first.BLOB, branching_blob=branch.BLOB, openings_sha256=alternatives.FIELD,
                cases_sha256=TRACE, initial=deepcopy(prior.POST), balance=99,
                revisit_columns=["site", "selection", "header", "stop", "fields"],
                **_check(expected, batches),
                limits=dict(natural_field30=False, field30_persisted=False, player_write=False,
                            travel=False, natural_completion=False, native_inventory=False,
                            clean_confirmed=False, field17_meaning=False, random_result=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
