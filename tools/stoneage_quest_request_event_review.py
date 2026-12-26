"""Join the previous gap list to independent positional and priority evidence.

This view retains the immutable baseline. Every prior gap must have exactly
one disposition, even if it has several controls or no parsable predicate.
"""
import argparse
from collections import Counter

from tools import stoneage_quest_request_accept_redirects as accepts
from tools import stoneage_quest_request_event_coverage as baseline
from tools import stoneage_quest_request_message_ordinals as ordinal
from tools import stoneage_quest_request_message_redirects as messages
from tools.stoneage_quest_exchange_audit import CARRIER, require
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

REVIEW_SHA256 = "7a18c172dfed66fe9cc24c904de3f20db4310b5d606b8f19fb1ff4048974287d"


def _services():
    for row in baseline.accepts.roster.load_report()["entries"]:
        if row["status"] == "service_stop":
            require(row["stop"] == "_CHAR_getUseName" and row["selected"] is None, "name lookup")
            yield row, "name_lookup"
    for row in baseline.flags.report()["entries"]:
        if row["case"] == "base" and row["stop"] == "_rand":
            require(row["selected"] == [-1,-1], "unexpected match before random call")
            yield row, "random_fallback"
    for row in baseline.ordinary.report()["entries"]:
        if row["status"] == "service_stop":
            require(row["stop"] == "_NPC_EventAddPet" and row["selected"] != list(baseline._identity(row)[1:]),
                    "earlier service")
            yield row, "earlier_pet_service"
    _, table = baseline.messages.collect()
    for row in table:
        for j, tag, outcome, i, g in row["debit_evidence"]:
            if tag == "primary" and outcome == "service":
                require((i,g) == (row["ordinal"],j) and baseline.messages.debits.STOP == "_NPC_EventAddPet",
                        "wrong service owner")
                yield dict(row, group=j), "pet_service"


def _evidence():
    ordinary = accepts.report()
    for r in [*ordinary["entries"], *messages.report()["entries"]]:
        yield r, "redirected", r["reason"], r["selected"]
    for r in ordinary["stations"]:
        yield r, "masked", r["reason"], [r["same_selected"], r["earlier_selected"]]
    for r, reason in _services():
        yield r, "service_stop", reason, None
    for r in ordinal.report()["entries"]:
        if r["prior"] == "held":
            yield r, "held", "position_" + r["status"], r["selected"]


def _join(gaps, evidence):
    pending = {}
    for r, prior, reason, selected in evidence:
        key = baseline._identity(r)
        require(type(key[1]) is type(key[2]) is int and key not in pending, "duplicate group")
        pending[key] = r["section"], prior, reason, selected
    rows = []
    for source in gaps["entries"]:
        p, i, section = source["script"], source["ordinal"], source["section"]
        findings = []
        for j, status in source["missing"]:
            require((p,i,j) in pending, "unexplained group")
            owner, prior, reason, selected = pending.pop((p,i,j))
            require(prior == status and section == owner, "wrong group or source section")
            decision = prior
            if status == "held":
                require(p == ordinal.old.DUPLICATE and i in (2,3,4) and j == 1, "unknown positional case")
                decision = "selected" if i in (2,4) else "redirected"
                require(reason == "position_" + decision and selected == [2 if i == 3 else i,1],
                        "wrong positional selection")
            findings.append(dict(group=j, prior=prior, outcome=decision, reason=reason, selected=selected))
        require(bool(findings) != bool(source["unresolved"]), "missing condition identity")
        rows.append(dict(script=p, ordinal=i, section=section, kind=source["kind"],
                         unresolved=source["unresolved"], findings=findings))
    require(not pending, "outside baseline")
    return rows


def _remaining(rows):
    for row in rows:
        missing = [f for f in row["findings"] if f["outcome"] != "selected"]
        if missing or row["unresolved"]:
            yield dict(row, findings=missing)


def _report(doc, evidence):
    gaps = baseline.gaps(doc)
    rows = _join(gaps, evidence)
    remaining = list(_remaining(rows))
    active = [f for r in remaining for f in r["findings"]]
    status = Counter(f["outcome"] for f in active)
    reasons = Counter(f["reason"] for f in active)
    add = sum(f["outcome"] == "selected" for r in rows for f in r["findings"])
    original = doc["summary"]
    require(len(rows) == 98 and len(remaining) == 96 and len(active) == 369
            and status == dict(redirected=338, masked=23, service_stop=8)
            and add == 2 and add+len(active) == gaps["groups"]
            and Counter(r["unresolved"] for r in remaining if r["unresolved"]) == gaps["unresolved"],
            "review denominator")
    require(digest(rows) == REVIEW_SHA256, "changed evidence map")
    summary = dict(sections=original["sections"], parsed=original["parsed"], groups=original["groups"],
                   previous_selected=original["selected_groups"], added=add,
                   selected_groups=original["selected_groups"]+add,
                   selected_sections=original["selected_sections"]+add,
                   fully_selected_sections=original["all_groups_selected"]+add,
                   remaining_sections=len(remaining), remaining_groups=len(active), outcomes=dict(status),
                   unparsed=gaps["unresolved"], reasons=dict(reasons))
    return dict(schema="stoneage.quest.request-event-review.r1", carrier=CARRIER,
                coverage_sha256=baseline.ROWS_SHA256, ordinal_blob=ordinal.BLOB,
                review_sha256=REVIEW_SHA256, summary=summary, entries=rows,
                limits=dict(all_inputs=False, service_result=False, natural_reachability=False,
                            universal_priority=False, player_write=False, release=False))


def report():
    return _report(baseline.report(), _evidence())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    detail = parser.add_mutually_exclusive_group()
    detail.add_argument("--details", action="store_true")
    detail.add_argument("--gaps", action="store_true")
    args = parser.parse_args()
    result = report()
    if args.gaps:
        result["entries"] = list(_remaining(result["entries"]))
    elif not args.details:
        result.pop("entries")
    print(serialize(result))
