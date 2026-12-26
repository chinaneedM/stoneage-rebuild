"""Bind the prior 51 item-only observations to the frozen -1 ACCEPT index.

An opening, a final confirmation, an AcceptDel call, a complete simulated
grant and an eligible isolated replay are separate observations. Count each
section once at each stage. Never apply an input or modify a player save.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import json

from tools import stoneage_quest_exchange_debit as debit
from tools import stoneage_quest_exchange_handoff as handoff
from tools import stoneage_quest_exchange_pending as pending
from tools import stoneage_quest_exchange_reconcile as legacy
from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_ticket as ticket
from tools import stoneage_quest_request_accept_index as accept
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_exchange_outcomes import load_outcomes
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_sites import audit_sites


CLASSIFICATION = "ITEM_ONLY_ACCEPT_REVIEW"
LEDGER_SHA = "262e03c7939bdf5e15723890253eef76892956a2bb8c95671765e1f16009ad07"
REPLAY_SHA = "cf7a1752102480b9e50ff6bfbc836687292a40783fe4466a6812c42184654b8d"


def _key(source):
    return source["path"], source["ordinal"]


def _join(table, ledger, sites):
    """Only the original raw CREATE ordinals and independently fixed sites bind."""
    part = [r for r in table if r["classification"] == CLASSIFICATION]
    indexed = {(r["script"], r["ordinal"]): r for r in part}
    previous = {_key(r): r for r in ledger["rows"]}
    require(len(previous) == len(ledger["rows"]) == len(part) == 51
            and indexed.keys() == previous.keys() == sites.keys(), "duplicate or missing section")
    for key, row in indexed.items():
        source = previous[key]
        require(type(row["ordinal"]) is int and type(source["ordinal"]) is int
                and row["group"] == "minus_one" and row["number"] == -1
                and row["section"] == source["section_sha256"], "ACCEPT identity")
        require(digest(row["fixed"]) == digest([asdict(s) for s in sites[key]])
                and digest(source["sites"]) == digest([s.key for s in sites[key]])
                and bool(row["fixed"]) == (source["decision"] != "centre_only"),
                "CREATE binding")
    require(digest(ledger) == LEDGER_SHA, "prior exchange ledger")
    return indexed, previous


def _windows(previous):
    """Use original choices only. A re-selection cannot confirm the opening."""
    observed = defaultdict(list)
    bound = set()

    def bind(record, evidence, status):
        key = _key(record)
        source = previous.get(key)
        require(source and key not in bound and source["evidence"] == evidence
                and source["decision"] == status and type(record["ordinal"]) is int
                and source["section_sha256"] == record["section_sha256"], "window origin")
        bound.add(key)
        return key

    records, samples = legacy.reconcile()
    for record in records:
        if record["windows"]:
            bind(record, "site_checks", record["decision"])
    for (path, _), outcome in load_outcomes().items():
        key = path, outcome.ordinal
        require(key in bound, "unbound initial selection")
        observed[key].append((outcome.branch, outcome.kind != "ack_only",
                              outcome.kind == "accepted", outcome.grant == outcome.outer == 1))

    # The baseline retains the exact branch. Exclude altered Break controls.
    data = handoff.load_report()
    handoff.verify(data)
    for window in data["windows"]:
        key = bind(window, "handoff", legacy.CONFLICT)
        phases = window["baseline"]["phases"]
        first = remaining._selected(phases[0])
        require(first[0] == key[1] and remaining._selected(phases[-1]) == first, "handoff choice")
        last = phases[-1]["returns"]
        observed[key].append((first[1], phases[-1]["response"] == 1,
                              last["AcceptDel"] == [1], last["EventAddItem"] == [1]))

    data = remaining.load_report()
    pairs = remaining.verify(data)
    targets = {bind(s, "remaining", s["decision"]) for s in data["sections"]}
    for window in data["windows"]:
        for raw in window["rows"]:
            row = remaining._fields(raw)
            first = row["selection"][0]
            key = window["path"], first[0]
            if key not in targets:
                continue
            require(row["masks"][:2] == [12, 1], "missing exchange window")
            stable = row["selection"][:3] == [first] * 3
            observed[key].append((first[1], stable, stable and row["outer"] is not None,
                                  stable and row["outer"] == row["grant"] == 1))
    for section in data["sections"]:
        rows = observed[_key(section)]
        require(len(rows) == section["initial"]
                and sum(r[3] for r in rows) == section["inserted_same_selection"], "window counts")
    require(observed.keys() == bound == previous.keys(), "observation coverage")
    old = [(s, 0) for s in samples.values() if s.decision == legacy.REPLAY]
    return observed, old + list(pairs)


def _replays(indexed, previous, pairs):
    # Identical bags can require different keywords. Keep all bound sites
    # without counting a second placement as another observed input.
    bags = defaultdict(lambda: defaultdict(set))
    for sample, keyword in pairs:
        result = sample.outcome
        key = sample.path, result.ordinal
        require(key in indexed and sample.decision == previous[key]["decision"] == legacy.REPLAY
                and result.kind == "accepted" and result.grant == result.outer == 1
                and asdict(sample.site) in indexed[key]["fixed"], "replay provenance")
        seen = bags[key][sample.ids, keyword]
        require(sample.site.key not in seen, "duplicate replay")
        seen.add(sample.site.key)
    require(digest([(asdict(s), k) for s, k in pairs]) == REPLAY_SHA, "ordered replay inputs")
    for key, inputs in bags.items():
        sites = {s["key"] for s in indexed[key]["fixed"]}
        require(all(bound == sites for bound in inputs.values()), "incomplete site replay")

    # Paid observations belong to a separate lab, strictly the third section
    # of four offices. They never enter the bag-only candidate set.
    paid = Counter()
    tickets = ticket.replay_candidates()
    require(digest(tickets) == ticket.load_report()["paid_sha256"], "paid inputs")
    for item in tickets:
        key = item["path"], 2
        require(key in indexed and previous[key]["decision"] == "currency"
                and [(s["floor"], s["x"], s["y"]) for s in indexed[key]["fixed"]]
                == [(item["map"], item["x"], item["y"])], "paid site")
        paid[key] += 1
    return bags, paid


def _entries(indexed, previous, observations, bags, paid):
    conflicts = debit.load_report()
    debit.verify(conflicts)
    checks = {_key(r): r for r in conflicts["sections"]}
    entries = []
    for key, row in sorted(indexed.items()):
        prior = previous[key]
        status = prior["decision"]
        branches, confirmations, calls, grants = zip(*observations[key], strict=True)
        parsed = row["syntax"] == "parsed"
        groups = set(range(1, 1 + len(row["group_sizes"])))
        opened = set(branches) if parsed else set()
        require(opened <= groups and (not parsed) == (status == "unresolved_dr")
                and all(type(b) is int and b > 0 for b in branches), "opening group")
        require(any(confirmations) == (status != "ack_only")
                and any(calls) == (status not in ("ack_only", "no_accept"))
                and (key in bags) == (status == legacy.REPLAY)
                and (key in paid) == (status == "currency")
                and (key in checks) == (status == legacy.CONFLICT), "exchange disposition")
        if key in checks:
            check = checks[key]
            original = dict(zip(debit.COLUMNS, check["effects"][0], strict=True))
            require(check["section_sha256"] == row["section"] and check["branch"] in opened
                    and original["mode"] == "original" and not original["cleared"]
                    and bool(original["grant"]) == any(grants), "debit observation")
        inputs = bags.get(key, {})
        entries.append(dict(script=key[0], ordinal=key[1], section=row["section"],
                            condition=row["condition"], status=status, evidence=prior["evidence"],
                            review=prior.get("review"), sites=prior["sites"], syntax=row["syntax"],
                            opened_groups=sorted(opened), missing_groups=sorted(groups - opened),
                            opened=bool(branches), confirmed=any(confirmations), accepted=any(calls),
                            full_grant=any(grants), replay_inputs=len(inputs),
                            site_replays=sum(map(len, inputs.values())), paid_lab_inputs=paid[key]))
    return entries


def report():
    document, table = accept.collect()
    ledger = pending.catalogue()
    require(document["carrier_sha256"] == CARRIER and digest(table) == document["table_sha256"]
            and sum(r["group"] == "minus_one" for r in table) == 350,
            "ACCEPT origin")
    indexed, previous = _join(table, ledger, audit_sites())
    observations, pairs = _windows(previous)
    entries = _entries(indexed, previous, observations, *_replays(indexed, previous, pairs))
    totals = {k: sum(e[k] for e in entries) for k in (
        "opened", "confirmed", "accepted", "full_grant", "replay_inputs", "site_replays", "paid_lab_inputs")}
    require(totals["replay_inputs"] == ledger["replay_inputs"]
            and totals["site_replays"] == ledger["site_replays"], "replay scope")
    summary = dict(sections=len(entries), scripts=len({e["script"] for e in entries}),
                   counts=ledger["counts"], parsed_groups=sum(len(r["group_sizes"]) for r in indexed.values()),
                   opened_groups=sum(len(e["opened_groups"]) for e in entries),
                   missing_groups=sum(len(e["missing_groups"]) for e in entries), **totals)
    return dict(schema="stoneage.quest.request-prior-exchange.r1", carrier_sha256=CARRIER,
                sources=dict(accept=accept.BLOB, table_sha256=document["table_sha256"],
                             ledger_sha256=LEDGER_SHA, site_checks=handoff.SITE_BLOB,
                             handoff=remaining.load_report()["previous_blob"], remaining=remaining.BLOB,
                             pending=pending.BLOB, ticket=ticket.BLOB, debit=debit.BLOB,
                             replay_sha256=REPLAY_SHA),
                summary=summary, entries=entries, entries_sha256=digest(entries),
                limits={**ledger["limits"], **pending.LIMITS, **handoff.LIMITS, **ticket.LIMITS,
                        **debit.LIMITS, "general_rule": False, "new_observations": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    result = report()
    print(json.dumps(result if parser.parse_args().details else result["summary"], sort_keys=True, indent=1))
