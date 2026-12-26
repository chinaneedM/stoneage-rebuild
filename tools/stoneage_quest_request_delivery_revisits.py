"""Two actual contacts on the same disposable actor in each numeric PC trace.

The second opening sees the first callback's bag, flags and working fields.
Never use the second observation as a replacement for an incomplete first
transition. Neither result is an instruction to commit a player state.
"""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
from functools import cache
import json
from pathlib import Path
import struct

from tools import stoneage_quest_request_entrance as four
from tools import stoneage_quest_request_other_debits as material
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_stations as stations
from tools import stoneage_quest_request_time_windows as timed
from tools.stoneage_quest_exchange_audit import CARRIER, git_blob, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-DELIVERY-REVISITS-20261226.json"
BLOB = "6a568ca6e260ede5d2010f6cbc4de065641b0fec"
CLOCK_CASES = ("steady", "decline", "expires_last", "reopens", "allowed_change",
               "factory", "insert", "last_space")


@dataclass(frozen=True)
class _Case:
    key: str
    event: int
    path: str
    state: Start
    first: dict | list
    again: dict | list
    outcome: str
    fault: str | None = None
    drift: tuple | None = None
    target: int | None = None
    ordinal: int = 0
    second_plan: str | None = None


def _idle(post, selected, headers=(), replies=()):
    return dict(selected=selected, headers=list(headers), replies=list(replies), decline=False,
                stop="return", changes=[], cleared=[], requested=[], inserted=[], post=post)


def _numbered():
    source = sequence.load_report()
    sequence.verify(source)
    entrance = source["observation"]["entrance"]
    for tag in ("normal", "factory", "insert"):
        fault = None if tag == "normal" else tag
        first = entrance["controls"]["end-"+tag] if fault else entrance["chains"]["full_relay"][2]
        yield _Case("4-"+tag, 4, four.FIRST, Start(four.BAG, (4,)), first,
                    _idle(first["post"], [[2, 1]]), "no_retry", fault)

    rows = stations.load_report()["observations"]
    for tag in ("normal", "factory", "insert", "full"):
        fault = tag if tag in ("factory", "insert") else None
        state = Start(stations.REQUIRED, (28,), level=31)
        if tag == "normal":
            first = rows["chain"][6]
            again = dict(rows["chain"][7], decline=False)
            outcome = "next_request"
        else:
            if tag == "full":
                state = replace(state, ids=state.ids+(2479,)*10)
            first = rows["controls"]["finish_"+tag if fault else "full_finish"]
            again = _idle(first["post"], [[1, 1], None, [1, 1], None],
                          [[32, 234], [12, 234], [1, 231]], [32, 4, 1])
            outcome = "still_full"
            if fault:
                again.update(requested=[2517], inserted=[10],
                             changes=[[2, [["create"], ["insert"], ["take", 31]]]],
                             post=_post(Start(state.ids+(2517,), (31,), (28,), 31)))
                outcome = "replacement"
        yield _Case("28-"+tag, 28, stations.PATHS[24], state, first, again, outcome, fault)

    rows = material.collect()["observations"]
    for case in material._cases():
        row = rows[case.tag]
        if "effects" not in row:
            continue
        # The previous receipt recorded only the next opening. Bind the
        # returned response too, including every already-issued item.
        selected, header = row["reopen"]
        first = {k: v for k, v in row.items() if k not in ("reopen", "effects", "cancel_post")}
        again = _idle(first["post"], [selected, None], [header[1:]], [4])
        outcome = "no_top_up" if len(first["inserted"]) < 3 else "no_second_grant"
        yield _Case("53-"+case.tag, 53, material.PATH, case.initial, first, again, outcome,
                    case.fault, case.drift, case.target)


def _timed_expected(prior, before, failure=None):
    # Start with the independently checked clock scans. Only the physical
    # inventory, failed call and return value can differ for these inputs.
    phases = deepcopy(prior["phases"])
    for row in phases:
        row[9] = deepcopy(before)
        row.append(0)  # retired handles
    last = phases[-1]
    if prior["outcome"] == "credit_without_debit":
        require(last[7] == [prior["credit"]] and last[8] == [7], "unverified timed grant")
        if failure:
            last[2]["EventAddItem"], last[8] = [0], []
            if failure == "factory":
                last[5] = [["create"]]
            else:
                last[-1] = 1
        else:
            slot = 5+len(before[0])
            require(slot < 20, "timed reward past last slot")
            last[8] = [slot]
            last[9][0].append([slot, prior["credit"]])
    return phases


def _timed_cases():
    table = {(r["ordinal"], r["case"]):r for r in timed.report()["entries"] if r["case"] != "open"}
    require(len(table) == 54, "missing clock baseline")
    for i in range(9):
        baseline = table[i, "steady"]
        for tag in CLOCK_CASES:
            fault = tag if tag in ("factory", "insert") else None
            pad = (2479,)*12 if tag == "last_space" else ()
            ids = tuple(item for _, item in baseline["before"][0])
            state = Start(ids+pad)
            first = _timed_expected(baseline, _post(state), fault)
            plan = tag if tag in timed.PLANS else "steady"
            second = table[i, plan]
            require(second["section"] == baseline["section"] and second["credit"] == baseline["credit"],
                    "unrelated timed controls")
            again = _timed_expected(second, first[-1][9], "full" if pad else None)
            outcome = {"decline":"cancelled", "expires_last":"expired", "last_space":"now_full",
                       "factory":"retry", "insert":"retry"}.get(tag, "second_grant")
            yield _Case(f"time-{i}-{tag}", -1, baseline["script"], state, first, again, outcome,
                        fault, ordinal=i, second_plan=plan)


@cache
def _cases():
    cases = (*_numbered(), *_timed_cases())
    require(len(cases) == len({c.key for c in cases}) == 117, "revisit coverage")
    return cases


def _clock_visit(probe, script, bag, work, plan, fault=None):
    header, rows = None, []
    for offset, reply in timed.PLANS[plan]:
        require((header, reply) in ((None, None), (timed.OFFER, 4), (timed.OFFER, 8),
                                    (timed.CONFIRM, 1)), "unoffered timed response")
        probe.second = timed.clock.START+offset
        probe.output = probe.end_check = None
        probe.phases = []
        probe.cpu.mem_write(0x6bf390, struct.pack("<I", probe.second))
        row, bag, work = probe.stage(script, bag, work, header, reply, fault if reply == 1 else None)
        require(probe.output is probe.end_check is None, "unfinished clock scan")
        header = row["header"]
        rows.append([probe.phases, row["checks"], row["returns"], header, row["stop"], row["ops"],
                     row["cleared"], row["requested"], row["inserted"], row["state"], len(row["retired"])])
    require(header is None, "timed dialog still open")
    return rows, bag, work


def _measure(root):
    cases = _cases()
    raw, scripts = sources(root, [c.path for c in cases])
    syms = symbols(raw)
    probes = {4:four.EntranceProbe(raw, syms), 28:stations.StationProbe(raw, syms),
              53:material.JarugaProbe(raw, syms), -1:timed._Timed(raw, syms)}
    probes[53].allowed_flags = frozenset(range(48, 54))
    observed = []
    for case in cases:
        p, script = probes[case.event], scripts[case.path]
        bag, work = p.start(case.state)
        if case.second_plan:
            a, bag, work = _clock_visit(p, script, bag, work, "steady", case.fault)
            b, _, _ = _clock_visit(p, script, bag, work, case.second_plan)
        else:
            if case.event == 53:
                p.fail_at = case.target
            first, bag, work = talk(p, script, bag, work, decline=case.first["decline"],
                                    fault=case.fault, drift=case.drift)
            a = four._detail(first) if case.event == 4 else compact(first)
            if case.event == 53:
                p.fail_at = None
            second, _, _ = talk(p, script, bag, work)
            b = compact(second)
        observed.append([a, b])
    return observed


def _summary(case, rows):
    if case.event != -1:
        return rows
    changes = [[i, row[5]] for i, row in enumerate(rows) if row[5]]
    final = rows[-1]
    return dict(stop=final[4], changes=changes, cleared=final[6], requested=final[7],
                inserted=final[8], post=final[9], retired=final[10])


def _join(case, pair):
    require(serialize(pair) == serialize([case.first, case.again]), "changed contact: "+case.key)
    first, again = (_summary(case, rows) for rows in pair)
    require(first["stop"] == again["stop"] == "return" and first["requested"]
            and not first["cleared"] and not again["cleared"], "unexpected return or removal")
    prior, post = first["post"][0], again["post"][0]
    require(len(again["inserted"]) <= len(again["requested"])
            and post[:len(prior)] == prior and post[len(prior):] ==
            [[pos, item] for pos, item in zip(again["inserted"], again["requested"])],
            "second encounter changed existing slots")
    if case.event == -1:
        require(len(prior) == len(case.state.ids)+len(first["inserted"])
                and prior[:len(case.state.ids)] == _post(case.state)[0]
                and first["post"][1:] == again["post"][1:] == _post(case.state)[1:],
                "timed state not carried")
    return dict(key=case.key, event=case.event, script=case.path, ordinal=case.ordinal,
                drift=case.drift, fault=case.fault, target=case.target, second_plan=case.second_plan,
                before=_post(case.state), first=first, again=again, outcome=case.outcome)


def _package(observed):
    # Public data keeps the exact two-contact digest plus the physical outcome.
    # Rebuild details from the pinned controls only after comparing that digest.
    entries, checks = [], []
    for case, pair in zip(_cases(), observed, strict=True):
        entry = _join(case, pair)
        entries.append(entry)
        calls = [entry["first"], entry["again"]]
        checks.append([case.key, digest(pair), *[[c["requested"], c["inserted"], c["post"]] for c in calls]])
    counts = dict(Counter(e["outcome"] for e in entries))
    require(counts == dict(no_retry=3, next_request=1, still_full=1, replacement=2, no_top_up=15,
                           no_second_grant=23, cancelled=9, expired=9, now_full=9, retry=18, second_grant=27),
            "revisit outcomes")
    profile = [(c.key, c.event, c.path, c.ordinal, _post(c.state), c.drift, c.fault, c.target,
                timed.PLANS[c.second_plan] if c.second_plan else None) for c in _cases()]
    receipt = dict(schema="stoneage.quest.request-delivery-revisits.r1", carrier=CARRIER,
                   sources=[m.BLOB for m in (sequence, stations, material, timed)],
                   inputs_sha256=digest(profile), entries_sha256=digest(entries), outcomes=counts,
                   columns=["case", "pair_sha256", "first_request_slots_state", "second_request_slots_state"],
                   checks=checks, limits=dict(real_items=False, original_storage=False,
                   player_write=False, gameplay_enabled=False))
    return receipt, entries


def _verified(root=None):
    if root is None:
        doc = _load(NAME, BLOB)
        observed = []
        for case, check in zip(_cases(), doc["checks"], strict=True):
            pair = [case.first, case.again]
            require(check[:2] == [case.key, digest(pair)], "unbound pair: "+case.key)
            observed.append(pair)
        receipt, entries = _package(observed)
        require(serialize(doc) == serialize(receipt), "revisit receipt fields")
    else:
        receipt, entries = _package(_measure(root))
    require(git_blob((serialize(receipt)+"\n").encode()) == BLOB, "revisit receipt identity")
    return receipt, entries


@cache
def _public():
    doc, entries = _verified()
    return serialize(dict(source=BLOB, outcomes=doc["outcomes"], entries=entries, limits=doc["limits"]))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    doc, entries = _verified(args.root)
    print(serialize(dict(doc, entries=entries) if args.details else
                    dict(source=BLOB, outcomes=doc["outcomes"], pairs=len(entries), limits=doc["limits"])))
