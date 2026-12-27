"""Cross-check all 28 single-number pairs without promoting any service call.

Preserve the original census. Only a witnessed acceptance and handoff in
one trace can identify a window. Preloaded materials remain a separate
class even when the supplied actor completes both contacts.
"""
import argparse
from collections import Counter
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_carried_stops as carried
from tools import stoneage_quest_request_carried_teams as teams
from tools import stoneage_quest_request_pair_recovery as pairs
from tools import stoneage_quest_request_pair_stops as held
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_relay import serialize


@cache
def _sources():
    return serialize(dict(recovery=pairs.summary(), held=held.report()["entries"],
                          teams=teams.report()["entries"],
                          services=carried._verify(carried._load(carried.NAME, carried.BLOB))["trials"]))


def _owner(row):
    return {k: row[k] for k in ("number", "request", "accept", "blob")}


def _point(owner, key):
    return [owner[key]["ordinal"], owner[key]["group"]]


def _team_trials(owner, rows):
    number = owner["number"]
    _, _, start, members = teams.CASES[number]
    controls = dict(teams.checks._orders(members))
    before = teams._post(replace(start, now=(number,)))
    require(len(rows) == len(controls) and {r["case"] for r in rows} == set(controls),
            "partial team cases")
    for row in rows:
        expected = controls[row["case"]]
        require(_same(teams.checks._origin(row), owner["accept"])
                and _same(row["decision_selected"], _point(owner, "accept"))
                and _same(row["selected"], _point(owner, "accept")), "wrong team owner")
        require(_same(row["number"], number) and _same(row["before"], before)
                and all(_same(row[phase], expected) for phase in ("initial", "decision", "final")),
                "carried roster or actor changed")
        require(row["stop"] == teams.checks.TRANSFER and "post" not in row, "team service returned")
    return dict(stop=teams.checks.TRANSFER, inputs=sorted(controls), receipt=teams.BLOB)


def _service_trials(owner, trials):
    number = owner["number"]
    names = ["44-0", "44-14"] if number == 44 else [str(number)]
    stop = carried.stones.SERVICE if number == 45 else carried.service.PET
    for name in names:
        require(name in trials, "missing service input")
        trial = trials[name]
        contacts, edge = trial["contacts"], trial["boundary"]
        require(_same(contacts[0]["selected"][0], _point(owner, "request"))
                and _same(edge["selected"], [_point(owner, "accept")] * len(edge["headers"])),
                "service owner changed")
        require(number in contacts[0]["post"][1] and _same(contacts[-1]["post"], edge["before"])
                and edge["stop"] == stop and "post" not in edge, "unverified service result")
    return dict(stop=stop, inputs=names, receipt=carried.BLOB)


def _conflict(row):
    require(row["number"] == 38 and _same(row["safe_prefix"], [[[5, 2687]], [37], [], 50, 20])
            and _same(row["rejected"], [[[5, 2697]], [37], [37], 50, 20]),
            "changed conflicting state")
    for trial in (row["confirmation"], row["alternate"]):
        require(trial["before"] != row["rejected"] and trial["stop"] == held.base.RANDOM
                and "post" not in trial, "independent trial cannot continue the conflict")
    return dict(overlap=[37], independent_inputs=2)


def _join(data):
    original = json.loads(pairs._reference())
    recovered = data["recovery"]
    owners = json.loads(held._owners())
    held_rows = {str(row["number"]): row for row in data["held"]}
    require(len(data["held"]) == len(held_rows) == 8 and held_rows.keys() == owners.keys()
            and all(_same(_owner(row), owners[n]) for n, row in held_rows.items()), "changed pair owners")
    supplied = recovered["supplied"]
    require(not supplied["materials_earned"] and recovered["catalogue"] == original["catalogue_blob"],
            "unproven origin")
    groups = dict(same_sequence=[], materials_preloaded=[], service_stops=[], flag_conflict=[])
    entries, counts = [], Counter()
    groups_by_kind = {"same_sequence": recovered["witnesses"], "independent_input": supplied["profiles"]}
    sources = (*groups_by_kind.values(), owners)
    for source in sorted(original["pairs"], key=lambda row: row["number"]):
        n = source["number"]
        key = str(n)
        require(key in groups_by_kind.get(source["kind"], owners)
                and sum(key in group for group in sources) == 1, "missing or repeated pair")
        if source["kind"] == "same_sequence":
            status = "same_sequence"
            evidence = dict(windows=recovered["witnesses"][key])
        elif source["kind"] == "independent_input":
            status = "materials_preloaded"
            evidence = dict(profiles=supplied["profiles"][key])
        else:
            row = held_rows[key]
            require(source["blob"] == row["blob"] and source["kind"] == row["kind"], "census mismatch")
            if source["kind"] == "conflicting_flags":
                status = "flag_conflict"
                evidence = _conflict(row)
            else:
                status = "service_stops"
                if n in teams.CASES:
                    evidence = _team_trials(row, [r for r in data["teams"] if r["number"] == n])
                else:
                    evidence = _service_trials(row, data["services"])
                counts[evidence["stop"]] += len(evidence["inputs"])
        groups[status].append(n)
        entries.append(dict(source, status=status, evidence=evidence))

    require(len({r["number"] for r in entries}) == recovered["denominator"] == 28
            and list(map(len, groups.values())) == [16, 4, 7, 1], "incomplete pair denominator")
    require(counts == {teams.checks.TRANSFER: 19, carried.service.PET: 4, carried.stones.SERVICE: 1}
            and sum(counts.values()) == len(data["teams"]) + len(data["services"]), "trial count drift")
    require(serialize(data) == _sources(), "changed evidence")
    return dict(schema="stoneage.quest.request-pair-status.r1", catalogue=recovered["catalogue"],
                denominator=len(entries), classes=groups, stopped_inputs=dict(counts),
                limits=dict(service_return=False, materials_earned=False, actual_travel=False,
                            player_write=False, gameplay_enabled=False), entries=entries)


def report():
    return _join(json.loads(_sources()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    output = report()
    if not parser.parse_args().details:
        del output["entries"]
    print(serialize(output))
