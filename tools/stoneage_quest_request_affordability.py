"""Join two independent save routes to the bounded floor and credit checks."""
import json

from tools import stoneage_quest_request_continuation_lab as lab
from tools import stoneage_quest_request_credit as credit
from tools import stoneage_quest_request_funding as funding
from tools import stoneage_quest_request_income as income
from tools import stoneage_quest_request_journey as journey
from tools import stoneage_quest_request_warp_owners as owners
from tools import stoneage_quest_request_materials as materials
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest


def _compare(plans, primary, alternate):
    require(primary["schema"] == "stoneage.quest.request.continuation-lab.r1"
            and alternate["schema"] == "stoneage.quest.request.alternate-lab.r1"
            and alternate["entry"] == [20401, 28, 49] and alternate["placement"] == 1824
            and alternate["distinct_first_receipt"] and alternate["shared_following_segments"] == 4,
            "alternate identity")
    expected = {(r["origin"], r["exit"]): r["steps"] for r in plans}
    require(len(expected) == len(plans) == 4, "journey coverage")
    for exit_id, report in ((1822, primary), (1824, alternate)):
        require(len(report["cases"]) == 8 and report["paid"] == report["insufficient"] == 4,
                "case coverage")
        for row, key in zip(report["cases"], ((n, b) for n in (23, 24) for b in (99, 299, 300, 301)),
                            strict=True):
            n, before = key
            short = before < 300
            slots = [[5, 2414]] if short else [[5, 2414], [6, 1206]]
            steps = {23: 439, 24: 382}[n] if short else expected[n, exit_id]
            case = dict(origin=n, balance=before, steps=steps, insufficient=short,
                        remaining=before if short else before - 300, slots=slots,
                        level=31, field17=20, now=[n], end=[] if short else [7, 8])
            require(digest(row) == digest(case), "unexpected final save or funding")
    return dict(isolated_slots=16, paid=8, held=8, arrival_steps=[[n, e, v] for (n, e), v in sorted(expected.items())],
                primary_sha256=digest(primary), alternate_sha256=digest(alternate))


def _join(scopes, traces):
    require([r["summary"]["floors"] for r in scopes] == [88, 155], "floor scopes")
    for report in scopes:
        control = report["credit"]
        trial = control["control"]
        require(report["inputs"]["after_origin"] == [2414] and report["inputs"]["fee"] == 300
                and report["inputs"]["shortfall"] == 201 and report["inputs"]["level"] == traces["summary"]["level"]
                and control["path"] == credit.probe.SINK and control["point"] == [300, 407, 298]
                and trial["blob"] == traces["source"] and trial["level"] == 1 and trial["delta"] == 1149
                and report["summary"]["getstone"] == 1, "income source mismatch")
    return [r["summary"] for r in scopes]


def report():
    sites = owners.source_scope()
    rules, floors = funding.source_scope()
    expected = {funding.EVENT: [40, 10, 9], "genout/wpm_117_6_5": [117, 6, 5],
                "genout/wpm_40_1_8": [40, 1, 8], "genout/wpm_40_13_1": [40, 13, 1],
                "genout/wpm_40_12_18": [40, 12, 18]}
    require(sites["warp_blob"] == rules["source"] and len(sites["focus"]) == 5
            and {r["path"]: r["source"] for r in sites["focus"]} == expected, "service identity")
    reports = [income.income_report(floors[k]) for k in ("timed", "no_positive_amount")]
    traces = credit.load_report()
    summary = credit.verify(traces)
    assumptions = _join(reports, traces)
    grants = materials.report()
    require(grants["credit_blob"] == credit.BLOB and grants["floor_set_sha256"] == reports[1]["floors_sha256"]
            and grants["initial"] == reports[1]["inputs"]["after_origin"] and not grants["introduced"]
            and grants["grant_sections"] == assumptions[1]["vessel_grant_sections"], "material sources")
    plans = journey.verify(journey.load_report())
    results = _compare(plans, lab.lab_report(), lab.alternate_report())
    return dict(schema="stoneage.quest.request-affordability.r1", saves=results,
                owners=sites["summary"], graph=rules["graph"]["floors"], credit=summary,
                scopes=assumptions, materials=grants, evidence_sha256=digest([sites, rules, reports, traces, grants]),
                limits=dict(natural_funding_verified=False, unrestricted_travel=False, active_gameplay=False,
                            source_npc_presence=False, payment_executed_in_original=False, player_write=False))


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True))
