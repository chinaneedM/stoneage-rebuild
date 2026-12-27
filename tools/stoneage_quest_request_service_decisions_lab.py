"""Disposable pre-call saves for ACCEPT decisions at a service boundary.

The roster is a controlled callback input bound to the profile identity.
Only the five observed actor fields are projected into the existing fixture.
No partial inventory, service output or pet state can become a successor.
"""
from collections import Counter
from functools import cache
import json
from types import MappingProxyType

from tools import stoneage_quest_request_keyword_paths_lab as fixtures
from tools import stoneage_quest_request_service_decisions as audit
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SLOT = fixtures.SLOT
OWNER = ("script", "ordinal", "group", "section")
INPUT = OWNER + ("before", "roster", "header", "service")


def _owner(row):
    return tuple(row[k] for k in OWNER)


@cache
def _inputs():
    inputs = {}
    for case in audit.cases():
        key = _owner(case)
        original = dict(case, before=_post(case["state"]))
        require(key not in inputs and case["physical_selected"] == list(key[1:3]), "unverified group")
        inputs[key] = case["state"], serialize([original[k] for k in INPUT])
    require(len(inputs) == 63, "missing service input")
    return MappingProxyType(inputs)


def _split(row):
    # A page requiring reply 32 can precede the offer. Fork at the actual
    # decline, without inserting it into the affirmative conversation.
    audit.check_observation(row)
    scans = row["scans"]
    choices = [i for i,scan in enumerate(scans) if scan[0] == 8]
    require(len(choices) == 1 and 0 < choices[0] < len(scans)-1, "missing independent cancellation")
    at = choices[0]
    require(scans[at-1][3] == audit.OFFER and scans[at+1][0] == 4, "unverified offer")
    common = {k:row[k] for k in INPUT + ("reads_sha256",)}
    yield dict(common, branch="cancel", scans=scans[:at+1])
    yield dict(common, branch="confirm", status=row["status"], scans=scans[:at]+scans[at+1:])


def _classify(record, state):
    # A branch cannot borrow a selection or an effect from the other
    # conversation, even if both start with the same visible inventory.
    source = audit.verified_row(record)
    expected = next((r for r in _split(source) if r["branch"] == record.get("branch")), None)
    require(_same(record, expected), "different decision branch or invented service result")
    key = _owner(record)
    require(key in _inputs() and _inputs()[key] == (state, serialize([record[k] for k in INPUT]))
            and serialize(_post(state)) == serialize(record["before"]), "unbound roster or player input")
    scans = record["scans"]
    require(scans[0][0] is None and scans[0][3] == record["header"], "not the original offer")
    for phase, following in zip(scans[:-1], scans[1:], strict=True):
        _, checks, returns, header, stop, ops, cleared, retired = phase
        require(stop == "return" and header and not any((ops,cleared,retired)), "mutation before decision")
        expected_reply = 8 if record["branch"] == "cancel" else 4
        if header != audit.OFFER:
            require(header in ([0,32,235], [0,32,430], audit.FINAL), "unknown intermediate page")
            expected_reply = header[1]
        require(type(following[0]) is int and following[0] == expected_reply, "wrong next reply")
        if checks:
            require([checks[-1], returns["ExChangeManEventCheck"][-1]] == list(key[1:3]),
                    "wrong offer or confirmation owner")
    reply, checks, returns, header, stop, ops, cleared, retired = scans[-1]
    if record["branch"] == "cancel":
        require(scans[-2][3] == audit.OFFER and reply == 8 and header is None and stop == "return"
                and not any((checks, returns, ops, cleared, retired)), "changed cancellation")
        return "cancelled"
    require(record["branch"] == "confirm" and scans[-2][3] == audit.FINAL and reply == 1
            and header is None and "AcceptDel" not in returns, "invented completed decision")
    require(checks == scans[0][1] and returns["ExChangeManEventCheck"] == scans[0][2]["ExChangeManEventCheck"]
            and returns["EventFile"] == [record["group"]], "different confirmation group")
    require(set(cleared) <= {slot for slot,_ in record["before"][0]} and len(set(cleared)) == len(cleared)
            and retired == [1000 + slot for slot in cleared] and ops == [["remove"]]*len(cleared)
            and (not cleared or (stop == audit.RANDOM and returns.get("EventDelItem") == [1])),
            "changed physical debit")
    if stop == audit.TEAM:
        require(record["status"] == "team_stop" and record["roster"], "unverified roster stop")
        return "team_refused"
    expected = {"GetPet":audit.PET, "GetRandItem":audit.RANDOM}
    require(record["status"] == "service_stop" and not record["roster"]
            and stop == expected[record["service"]],
            "wrong service or invented return")
    return "service_refused"


def _build(entries):
    plans, owners = {}, set()
    for row in entries:
        key = _owner(row)
        require(type(row["group"]) is type(row["ordinal"]) is int and key in _inputs() and key not in owners,
                "duplicate or missing group")
        owners.add(key)
        state, identity = _inputs()[key]
        for record in _split(row):
            name = digest(identity) + "-" + record["branch"]
            plans[name] = state, ((serialize(record), _classify(record,state)),)
    require(owners == set(_inputs()) and len(plans) == 126, "incomplete profile matrix")
    return MappingProxyType(plans)


@cache
def _plans():
    return _build(audit.report()["entries"])


class _Trial(fixtures._Trial):
    prefix = "service-decision-"
    profiles = staticmethod(_plans)
    classify = staticmethod(_classify)


def _records():
    return {name: json.loads(plan[0][0]) for name, (_, plan) in _plans().items()}


def _peers(row, records):
    found = {}
    for other in records.values():
        if row["branch"] != other["branch"]:
            if _owner(row) == _owner(other):
                found["opposite"] = other
        elif row["script"] != other["script"] and row["header"] == other["header"]:
            found["other_source"] = other
        elif (row["script"] == other["script"] and row["ordinal"] == other["ordinal"]
              and row["group"] != other["group"]):
            found["sibling"] = other
    return found


def report():
    records = _records()
    counts, rejected, debits = Counter(), Counter(), Counter()
    for name, row in records.items():
        with _Trial(name) as trial:
            before = trial.store.load(SLOT)
            trial.reopen()
            for kind, other in _peers(row, records).items():
                require(trial.apply(other) == "unexpected" and trial.index == 0, "foreign callback accepted")
                rejected[kind] += 1
            counts[trial.apply(row)] += 1
            if row["branch"] == "confirm":
                terminal = row["scans"][-1]
                if terminal[6]:
                    debits["slot_cleared"] += 1
                elif "EventDelItem" in terminal[2]:
                    debits["returned_without_clear"] += 1
                else:
                    debits["not_entered"] += 1
            trial.reopen()
            require(before == trial.last == trial.store.load(SLOT) and trial.apply(row) == "closed",
                    "interrupted decision saved or repeated")
    require(counts == dict(cancelled=63, team_refused=12, service_refused=51)
            and debits == dict(slot_cleared=26, returned_without_clear=5, not_entered=32)
            and rejected == dict(opposite=126, sibling=16, other_source=126), "unexpected save coverage")
    return dict(schema="stoneage.quest.request-service-decisions-lab.r1", source=audit.BLOB,
                profiles=len(records), counts=dict(counts), debits_refused=dict(debits),
                substitutions_rejected=dict(rejected), limits=dict(player_write=False, native_rollback=False,
                service_return=False, roster_write=False, partial_debit_saved=False, runtime_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
